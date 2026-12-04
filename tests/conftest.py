import json
from pathlib import Path

import pytest

import lambda_function as lf

FIXTURES = Path(__file__).parent / "fixtures" / "rsi"
WEBHOOK_URL = "https://discord.test/api/webhooks/1/x"
ROLE_ID = "123"


def fixture_bytes(name):
    return (FIXTURES / name).read_bytes()


def fixture_json(name):
    return json.loads(fixture_bytes(name))


class FakeResponse:
    def __init__(self, body=b"", status=200):
        self._body, self.status = body, status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Recorded:
    def __init__(self, request, timeout):
        self.url = request.full_url
        self.method = request.get_method()
        self.headers = {k.lower(): v for k, v in request.header_items()}
        self.body = json.loads(request.data) if request.data else None
        self.timeout = timeout

    @property
    def operation(self):
        return self.body[0]["operationName"] if isinstance(self.body, list) else None


class FakeNetwork:
    """Replaces urllib.request.urlopen. Serves RSI GraphQL by operationName and records every request."""

    def __init__(self):
        self.requests = []
        self.listing = {}  # page number -> body bytes
        self.listing_default = None  # body for pages not in `listing`
        self.buying = {}  # frozenset(slugs) -> body bytes
        self.buying_default = None

    def __call__(self, request, timeout=None):
        rec = Recorded(request, timeout)
        self.requests.append(rec)
        if rec.url == WEBHOOK_URL:
            return FakeResponse(b"", 204)
        assert rec.url == lf.graphql_uri, f"unexpected request to {rec.url}"
        if rec.operation == "GetBrowseSkusStandaloneShipByFilter":
            page = rec.body[0]["variables"]["query"]["page"]
            body = self.listing.get(page, self.listing_default)
        elif rec.operation == "GetSkus":
            slugs = frozenset(rec.body[0]["variables"]["query"]["skus"]["slugs"])
            body = self.buying.get(slugs, self.buying_default)
        else:
            raise AssertionError(f"unexpected operation {rec.operation}")
        assert body is not None, f"no fake response configured for {rec.operation}: {rec.body[0]['variables']}"
        return FakeResponse(body)

    def requests_for(self, operation):
        return [r for r in self.requests if r.operation == operation]

    @property
    def webhook_posts(self):
        return [r for r in self.requests if r.url == WEBHOOK_URL]


def slugs_of(listing_bytes):
    return frozenset(r["slug"] for r in json.loads(listing_bytes)[0]["data"]["store"]["listing"]["resources"])


@pytest.fixture(autouse=True)
def discord_env(monkeypatch):
    # lambda_function reads env vars at import time, so patch the module attributes.
    monkeypatch.setattr(lf, "webhook_uri", WEBHOOK_URL)
    monkeypatch.setattr(lf, "discord_message_mention", ROLE_ID)


@pytest.fixture
def net(monkeypatch):
    fake = FakeNetwork()
    monkeypatch.setattr("urllib.request.urlopen", fake)
    return fake


@pytest.fixture
def rsi(net):
    """Network preloaded with the real two-page fixture set (3 LTI ships on page 2)."""
    for page in (1, 2):
        listing = fixture_bytes(f"listing_page{page}.json")
        net.listing[page] = listing
        net.buying[slugs_of(listing)] = fixture_bytes(f"buying_page{page}.json")
    return net
