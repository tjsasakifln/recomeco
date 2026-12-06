#!/usr/bin/env python3
"""Notify IndexNow (Bing, Yandex and others) about changed URLs of the site.

Usage:
  python scripts/indexnow_submit.py URL [URL ...]
  python scripts/indexnow_submit.py --since 2026-12-06   # sitemap URLs with lastmod >= date

Send only URLs added, materially updated or removed in a release, never the
whole sitemap again without changes. The key file must already be live at
https://www.alphamercurymentory.com.br/<key>.txt.
"""
import argparse
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
from ci_receive import INDEXNOW_FILE, INDEXNOW_KEY  # noqa: E402

HOST = "www.alphamercurymentory.com.br"
SITEMAP = Path(__file__).resolve().parents[1] / "site" / "sitemap.xml"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def sitemap_since(date: str) -> list[str]:
    root = ET.parse(SITEMAP).getroot()
    return [
        u.findtext("s:loc", namespaces=NS)
        for u in root.findall("s:url", NS)
        if (u.findtext("s:lastmod", default="", namespaces=NS) or "")[:10] >= date
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("urls", nargs="*")
    parser.add_argument("--since", help="AAAA-MM-DD: URLs do sitemap com lastmod a partir dessa data")
    args = parser.parse_args()
    urls = list(args.urls) + (sitemap_since(args.since) if args.since else [])
    urls = list(dict.fromkeys(urls))
    if not urls:
        parser.error("nenhuma URL")
    bad = [u for u in urls if not u.startswith(f"https://{HOST}/")]
    if bad:
        parser.error(f"URLs fora de https://{HOST}/: {bad}")
    body = json.dumps({
        "host": HOST,
        "key": INDEXNOW_KEY,
        "keyLocation": f"https://{HOST}/{INDEXNOW_FILE}",
        "urlList": urls,
    }).encode()
    request = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        print(f"IndexNow HTTP {response.status}: {len(urls)} URLs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
