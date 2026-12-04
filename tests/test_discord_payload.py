import json
import os
from pathlib import Path

import pytest
from conftest import ROLE_ID, WEBHOOK_URL
from discord_limits import assert_valid_webhook_message

import lambda_function as lf
from lambda_function import ShipSaleNotificationDetails as Ship

SNAPSHOT = Path(__file__).parent / "snapshots" / "discord_payloads_fixture.json"


def ship(i=0, **overrides):
    values = dict(name=f"Ship {i}", subtitle="Standalone Ships", is_warbond=False, price_amount_cents=123400,
                  shop_url_path=f"/pledge/Standalone-Ships/Ship-{i}", thumbnail_url_path=f"/i/{i}/source.webp")
    values.update(overrides)
    return Ship(**values)


def test_no_ships_message():
    assert lf._create_webhook_payloads([]) == [
        {"content": lf.NO_SHIPS_MESSAGE, "embeds": [], "attachments": []}]


def test_ignore_list_filters_ships_and_falls_back_to_no_ships_message():
    assert lf._create_webhook_payloads([ship(name="Ultimate Explorer Pack ")]) == lf._create_webhook_payloads([])


def test_ignore_list_keeps_other_ships():
    [message] = lf._create_webhook_payloads([ship(1), ship(name="Ultimate Explorer Pack")])
    assert [e["title"] for e in message["embeds"]] == ["Ship 1"]


@pytest.mark.parametrize("count, sizes", [(1, [1]), (10, [10]), (11, [10, 1]), (25, [10, 10, 5])])
def test_chunks_into_messages_of_at_most_10_embeds(count, sizes):
    messages = lf._create_webhook_payloads([ship(i) for i in range(count)])
    assert [len(m["embeds"]) for m in messages] == sizes
    assert messages[0]["content"].startswith(f"<@&{ROLE_ID}>")
    assert all("content" not in m for m in messages[1:])  # mention only once
    for message in messages:
        assert_valid_webhook_message(message)


def test_no_role_mention_when_not_configured(monkeypatch):
    monkeypatch.setattr(lf, "discord_message_mention", None)
    [message] = lf._create_webhook_payloads([ship()])
    assert "<@&" not in message["content"]


def test_long_title_is_truncated_to_discord_limit():
    [message] = lf._create_webhook_payloads([ship(name="x" * 1000)])
    assert_valid_webhook_message(message)


def test_formatting():
    [message] = lf._create_webhook_payloads([ship(name="Hyūn", is_warbond=True, price_amount_cents=123400)])
    embed = message["embeds"][0]
    assert embed["title"] == "Warbond Hyūn"
    assert embed["url"] == "https://robertsspaceindustries.com/pledge/Standalone-Ships/Ship-0"
    assert embed["image"]["url"] == "https://robertsspaceindustries.com/i/0/source.webp"
    assert embed["fields"] == [{"name": "Price", "value": "$1,234.00", "inline": True},
                               {"name": "Type", "value": "Ship", "inline": True}]


def test_unknown_fallbacks_are_still_valid_discord_messages():
    blank = Ship(None, None, None, None, None, None)
    [message] = lf._create_webhook_payloads([blank])
    embed = message["embeds"][0]
    assert embed["title"] == "Unknown"
    assert [f["value"] for f in embed["fields"]] == ["Unknown", "Unknown"]
    assert_valid_webhook_message(message)


@pytest.mark.parametrize("subtitle, expected", [
    ("Standalone Ships", "Ship"), ("Package", "Game Package"), ("Something New", "Unknown"), (None, "Unknown")])
def test_ship_type(subtitle, expected):
    assert lf._ship_type(ship(subtitle=subtitle)) == expected


def test_absolute_image_urls_are_kept():
    url = "https://cdn.example.test/x.jpg"
    assert lf._determine_thumbnail_url(ship(thumbnail_url_path=url)) == url


def test_golden_snapshot_of_fixture_run(rsi):
    actual = lf._create_webhook_payloads(lf.get_lti_pledge_ships_page())
    for message in actual:
        assert_valid_webhook_message(message)
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(json.dumps(actual, indent=1, ensure_ascii=False) + "\n")
    assert actual == json.loads(SNAPSHOT.read_text()), "payload changed; if intended run UPDATE_SNAPSHOTS=1 pytest"


def test_send_posts_each_chunk_to_the_webhook(net):
    lf.send_discord_notification([ship(i) for i in range(12)], dryrun=False)
    assert len(net.webhook_posts) == 2
    for post in net.webhook_posts:
        assert post.url == WEBHOOK_URL and post.method == "POST"
        assert post.headers["content-type"] == "application/json"
        assert "user-agent" in post.headers  # Discord/Cloudflare rejects urllib's default agent
        assert post.timeout == lf.HTTP_TIMEOUT_SECONDS


def test_dryrun_prints_and_does_not_post(net, capsys):
    lf.send_discord_notification([ship()], dryrun=True)
    assert net.requests == []
    assert json.loads(capsys.readouterr().out)["embeds"][0]["title"] == "Ship 0"


def test_lambda_handler_end_to_end_dryrun(rsi, capsys):
    lf.lambda_handler({"dryrun": "true"}, None)
    assert rsi.webhook_posts == []
    printed = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert [e["title"] for e in printed["embeds"]] == ["Warbond Hyūn", "Warbond Skylark", "Warbond Marauder"]


def test_lambda_handler_end_to_end_posts_to_discord(rsi):
    lf.lambda_handler({}, None)
    assert len(rsi.webhook_posts) == 1
    assert_valid_webhook_message(rsi.webhook_posts[0].body)
