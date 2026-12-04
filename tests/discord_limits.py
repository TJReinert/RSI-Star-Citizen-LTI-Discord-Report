"""Discord webhook message limits, from https://docs.discord.com/developers/resources/message (checked 2026-12-04)."""
MAX_CONTENT = 2000
MAX_EMBEDS = 10
MAX_TITLE = 256
MAX_DESCRIPTION = 4096
MAX_FIELDS = 25
MAX_FIELD_NAME = 256
MAX_FIELD_VALUE = 1024
MAX_FOOTER = 2048
MAX_AUTHOR = 256
MAX_TOTAL_EMBED_CHARS = 6000


def assert_valid_webhook_message(payload):
    content = payload.get("content")
    embeds = payload.get("embeds") or []
    assert content or embeds, "message needs content or embeds"
    if content is not None:
        assert len(content) <= MAX_CONTENT
    assert len(embeds) <= MAX_EMBEDS, f"{len(embeds)} embeds > {MAX_EMBEDS}"

    total = 0
    urls = []
    for embed in embeds:
        title = embed.get("title", "")
        description = embed.get("description", "")
        assert len(title.strip()) <= MAX_TITLE
        assert len(description.strip()) <= MAX_DESCRIPTION
        total += len(title.strip()) + len(description.strip())
        fields = embed.get("fields", [])
        assert len(fields) <= MAX_FIELDS
        for field in fields:
            assert field["name"].strip() and field["value"].strip(), "empty field name/value is rejected"
            assert len(field["name"].strip()) <= MAX_FIELD_NAME
            assert len(field["value"].strip()) <= MAX_FIELD_VALUE
            total += len(field["name"].strip()) + len(field["value"].strip())
        footer = embed.get("footer", {}).get("text", "")
        author = embed.get("author", {}).get("name", "")
        assert len(footer) <= MAX_FOOTER and len(author) <= MAX_AUTHOR
        total += len(footer) + len(author)
        for url in (embed.get("url"), embed.get("image", {}).get("url")):
            if url is not None:
                assert url.startswith("https://"), f"not an absolute https url: {url}"
        urls.append(embed.get("url"))
    assert total <= MAX_TOTAL_EMBED_CHARS, f"{total} embed chars > {MAX_TOTAL_EMBED_CHARS}"
    # Discord merges embeds sharing a URL, so they must be unique within a message.
    assert len(set(urls)) == len(urls), "duplicate embed urls would be merged by Discord"
