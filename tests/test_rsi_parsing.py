import json

import pytest
from conftest import FIXTURES, fixture_bytes, fixture_json, slugs_of

import lambda_function as lf
from lambda_function import ShipSaleNotificationDetails as Ship

LISTING = "GetBrowseSkusStandaloneShipByFilter"
BUYING = "GetSkus"


def single_page_listing(slugs):
    return json.dumps([{"data": {"store": {"listing": {
        "count": len(slugs), "totalCount": len(slugs), "resources": [{"slug": s} for s in slugs]}}}}]).encode()


def test_parses_lti_ships_from_two_page_fixture(rsi):
    ships = lf.get_lti_pledge_ships_page()
    assert [(s.name, s.is_warbond, s.price_amount_cents) for s in ships] == [
        ("Hyūn", True, 20000), ("Skylark", True, 4000), ("Marauder", True, 13500)]
    for ship in ships:
        assert ship.subtitle == "Standalone Ships"
        assert ship.shop_url_path.startswith("/pledge/Standalone-Ships/")
        assert ship.thumbnail_url_path.startswith("/i/")


def test_non_lti_insurance_is_ignored(rsi):
    names = [s.name for s in lf.get_lti_pledge_ships_page()]
    assert names.count("Hyūn") == 1  # the 6 Month Insurance Hyūn SKU shares the name
    assert "Liberator - 2 Year" not in names


def test_paginates_until_total_count(rsi):
    lf.get_lti_pledge_ships_page()
    assert [r.body[0]["variables"]["query"]["page"] for r in rsi.requests_for(LISTING)] == [1, 2]
    assert len(rsi.requests_for(BUYING)) == 2


def test_empty_listing_skips_buying_call(net):
    net.listing_default = (FIXTURES / "synthetic" / "listing_empty.json").read_bytes()
    assert lf.get_lti_pledge_ships_page() == []
    assert net.requests_for(BUYING) == []


def test_zero_count_page_stops_instead_of_looping(net):
    net.listing_default = json.dumps([{"data": {"store": {"listing": {
        "count": 0, "totalCount": 50, "resources": []}}}}]).encode()
    assert lf.get_lti_pledge_ships_page() == []
    assert len(net.requests_for(LISTING)) == 1


def test_page_cap_raises(net, monkeypatch):
    monkeypatch.setattr(lf, "MAX_PAGES", 3)
    net.listing_default = json.dumps([{"data": {"store": {"listing": {
        "count": 10, "totalCount": 10 ** 6, "resources": []}}}}]).encode()
    with pytest.raises(RuntimeError, match="Pagination"):
        lf.get_lti_pledge_ships_page()
    assert len(net.requests_for(LISTING)) == 3


def test_graphql_errors_raise_instead_of_reporting_no_ships(net):
    net.listing_default = (FIXTURES / "synthetic" / "listing_errors.json").read_bytes()
    with pytest.raises(RuntimeError, match="GraphQL errors"):
        lf.get_lti_pledge_ships_page()


def test_missing_listing_on_first_page_raises(net):
    net.listing_default = b'[{"data": {"store": null}}]'
    with pytest.raises(RuntimeError, match="store.listing"):
        lf.get_lti_pledge_ships_page()


def test_non_list_response_raises(net):
    net.listing_default = b'{"data": {}}'
    with pytest.raises(RuntimeError, match="Unexpected"):
        lf.get_lti_pledge_ships_page()


def test_null_fields_are_tolerated(net):
    slugs = list("abcdefg")
    listing = single_page_listing(slugs)
    net.listing_default = listing
    net.buying[slugs_of(listing)] = (FIXTURES / "synthetic" / "buying_nulls.json").read_bytes()
    assert lf.get_lti_pledge_ships_page() == [
        Ship("NoPrice", "Package", False, None, "/pledge/Packages/NoPrice", None),
        Ship("AbsImage", "Standalone Ships", False, 100, "/pledge/Standalone-Ships/AbsImage",
             "https://cdn.example.test/x.jpg"),
        Ship("Dupe", "Standalone Ships", False, 250, "/pledge/Standalone-Ships/Dupe", None),  # counted once
        Ship(None, None, None, None, None, None),
    ]


def test_fixtures_follow_the_same_schema_as_the_live_check():
    jsonschema = pytest.importorskip("jsonschema")
    schemas = FIXTURES.parent.parent / "schemas"
    for kind in ("listing", "buying"):
        schema = json.loads((schemas / f"rsi_{kind}.schema.json").read_text())
        for page in (1, 2):
            jsonschema.validate(fixture_json(f"{kind}_page{page}.json"), schema)


def test_fixture_listing_and_buying_pages_pair_up():
    for page in (1, 2):
        buying = fixture_json(f"buying_page{page}.json")[0]["data"]["store"]["search"]
        assert buying["count"] == len(slugs_of(fixture_bytes(f"listing_page{page}.json")))
