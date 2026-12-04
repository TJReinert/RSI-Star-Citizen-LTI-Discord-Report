"""Trim raw RSI captures (from `pytest -m live` with RSI_CAPTURE_DIR) down to the fields the parser reads.

Usage: python tests/tools/trim_fixtures.py CAPTURE_DIR OUT_DIR
Writes listing_page1/2 (captures p1, p3, with totalCount forced to 20 so the slice is a 2-page listing)
and buying_page1/2 (captures p1, p3).
"""
import json
import sys
from pathlib import Path


def trim_listing(raw, total_count=None):
    listing = raw[0]['data']['store']['listing']
    return [{"data": {"store": {"listing": {
        "count": listing['count'],
        "totalCount": total_count if total_count is not None else listing['totalCount'],
        "resources": [{"slug": r['slug']} for r in listing['resources']],
    }}}}]


def trim_buying(raw):
    search = raw[0]['data']['store']['search']
    resources = []
    for r in search['resources']:
        resources.append({
            "slug": r['slug'],
            "name": r['name'],
            "subtitle": r['subtitle'],
            "isWarbond": r['isWarbond'],
            "url": r['url'],
            "price": {"amount": r['price']['amount']} if r.get('price') else None,
            "imageComposer": [{"url": i['url']} for i in (r.get('imageComposer') or [])[:1]],
            "gameItems": [{"name": g['name']} for g in (r.get('gameItems') or []) if g],
        })
    return [{"data": {"store": {"search": {"count": search['count'], "resources": resources}}}}]


def main(capture_dir, out_dir):
    cap, out = Path(capture_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    def load(name):
        return json.loads((cap / name).read_text())

    files = {
        "listing_page1.json": trim_listing(load("listing_p1.json"), total_count=20),
        "listing_page2.json": trim_listing(load("listing_p3.json"), total_count=20),
        "buying_page1.json": trim_buying(load("buying_p1.json")),
        "buying_page2.json": trim_buying(load("buying_p3.json")),
    }
    for name, data in files.items():
        (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
