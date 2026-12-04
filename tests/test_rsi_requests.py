from conftest import slugs_of

import lambda_function as lf


def test_listing_request_shape(rsi):
    lf.get_lti_pledge_ships_page()
    req = rsi.requests_for("GetBrowseSkusStandaloneShipByFilter")[0]
    assert req.method == "POST" and req.url == "https://robertsspaceindustries.com/graphql"
    assert req.headers["content-type"] == "application/json"
    assert isinstance(req.body, list) and len(req.body) == 1
    query = req.body[0]["variables"]["query"]
    assert query["page"] == 1 and query["limit"] == 10
    assert query["skus"]["products"] == [72, 9, 45, 46]
    assert query["skus"]["filtersFromTags"]["facetIdentifiers"] == ["extras-standalone-ships"]
    # fields the parser depends on must stay in the query text
    text = req.body[0]["query"]
    for needle in ("listing: search", "slug", "count", "totalCount"):
        assert needle in text


def test_buying_request_uses_slugs_from_listing(rsi):
    lf.get_lti_pledge_ships_page()
    reqs = rsi.requests_for("GetSkus")
    from conftest import fixture_bytes
    for page, req in enumerate(reqs, start=1):
        sent = req.body[0]["variables"]["query"]["skus"]["slugs"]
        assert frozenset(sent) == slugs_of(fixture_bytes(f"listing_page{page}.json"))
        text = req.body[0]["query"]
        for needle in ("gameItems", "isWarbond", "subtitle", "imageComposer", "price", "amount", "url", "name"):
            assert needle in text


def test_every_request_has_a_timeout(rsi):
    lf.execute({"dryrun": False})
    assert rsi.requests and all(r.timeout == lf.HTTP_TIMEOUT_SECONDS for r in rsi.requests)
