"""Hits the real RSI API. Run with `pytest -m live`; set RSI_CAPTURE_DIR to save raw responses."""
import json
import os
import re
import urllib.request
from pathlib import Path

import pytest
from discord_limits import assert_valid_webhook_message

import lambda_function as lf

pytestmark = pytest.mark.live
SCHEMAS = Path(__file__).parents[1] / "schemas"


@pytest.fixture(scope="module")
def run():
    """Runs the real code path once, recording every raw RSI response body."""
    jsonschema_ok = pytest.importorskip("jsonschema")  # noqa: F841
    recorded = []
    real_urlopen = urllib.request.urlopen

    class Tee:
        def __init__(self, request, response):
            self.request, self.response = request, response
            self.body = response.read()

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def recording_urlopen(request, timeout=None):
        response = Tee(request, real_urlopen(request, timeout=timeout))
        recorded.append((json.loads(request.data), response.body))
        return response

    urllib.request.urlopen = recording_urlopen
    try:
        ships = lf.get_lti_pledge_ships_page()
    finally:
        urllib.request.urlopen = real_urlopen

    capture_dir = os.environ.get("RSI_CAPTURE_DIR")
    if capture_dir:
        Path(capture_dir).mkdir(parents=True, exist_ok=True)
        counters = {"GetBrowseSkusStandaloneShipByFilter": "listing", "GetSkus": "buying"}
        seen = {"listing": 0, "buying": 0}
        for request_body, raw in recorded:
            kind = counters[request_body[0]["operationName"]]
            seen[kind] += 1
            (Path(capture_dir) / f"{kind}_p{seen[kind]}.json").write_bytes(raw)
    return ships, recorded


def bodies(recorded, operation):
    return [(req, json.loads(raw)) for req, raw in recorded if req[0]["operationName"] == operation]


def test_responses_match_schema(run):
    import jsonschema
    _, recorded = run
    for operation, kind in (("GetBrowseSkusStandaloneShipByFilter", "listing"), ("GetSkus", "buying")):
        schema = json.loads((SCHEMAS / f"rsi_{kind}.schema.json").read_text())
        pages = bodies(recorded, operation)
        assert pages, f"no {operation} requests were made"
        for _, body in pages:
            jsonschema.validate(body, schema)


def test_listing_is_complete_and_consistent(run):
    _, recorded = run
    listings = [b[0]["data"]["store"]["listing"] for _, b in bodies(recorded, "GetBrowseSkusStandaloneShipByFilter")]
    total = listings[0]["totalCount"]
    assert total > 0
    assert sum(entry["count"] for entry in listings) == total
    buying = bodies(recorded, "GetSkus")
    assert len(buying) == len(listings)
    for (request, body), listing in zip(buying, listings, strict=True):
        assert body[0]["data"]["store"]["search"]["count"] == len(request[0]["variables"]["query"]["skus"]["slugs"])
        assert len(listing["resources"]) == listing["count"]


def test_insurance_item_naming_has_not_changed(run):
    """Zero LTI ships can be legitimate, but no insurance-like gameItems at all means the naming changed."""
    _, recorded = run
    names = {g["name"] for _, b in bodies(recorded, "GetSkus")
             for r in b[0]["data"]["store"]["search"]["resources"] for g in r["gameItems"] or [] if g}
    assert any(re.search("insurance", n, re.I) for n in names), f"no insurance items among {sorted(names)[:20]}"


def test_resulting_discord_messages_are_valid(run):
    ships, _ = run
    for message in lf._create_webhook_payloads(ships):
        assert_valid_webhook_message(message)
