#!/usr/bin/env python3
"""Static checks for the standalone public site, without contacting production."""
from __future__ import annotations

import base64
import hashlib
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "index.html"


class Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.scripts: list[str] = []
        self._script: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        self.tags.append((tag, values))
        if tag == "script":
            self._script = []

    def handle_data(self, data: str) -> None:
        if self._script is not None:
            self._script.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script is not None:
            self.scripts.append("".join(self._script))
            self._script = None


def main() -> None:
    html = SITE.read_text(encoding="utf-8")
    parser = Parser()
    parser.feed(html)
    ids = [attrs["id"] for _, attrs in parser.tags if "id" in attrs]
    assert len(ids) == len(set(ids)), "IDs duplicados"
    assert len(parser.scripts) == 3, "Quantidade inesperada de scripts"
    for number, script in enumerate(parser.scripts):
        temp = ROOT / "scripts" / f".syntax-{number}.js"
        try:
            temp.write_text(script, encoding="utf-8")
            subprocess.run(["node", "--check", str(temp)], check=True)
        finally:
            temp.unlink(missing_ok=True)
    anchors = {
        attrs["href"][1:]
        for tag, attrs in parser.tags
        if tag == "a" and attrs.get("href", "").startswith("#")
    }
    assert anchors <= set(ids), "Âncora interna sem destino"
    assert 'id="waitlistConsent"' in html and 'id="waitlistConsent" checked' not in html
    assert "https://www.instagram.com/alpha.mercury.mentory/" in html
    icon = re.search(r'<link rel="icon"[^>]+href="data:image/svg\+xml;base64,([^\"]+)', html)
    assert icon, "Favicon SVG incorporado ausente"
    favicon = base64.b64decode(icon.group(1)).decode("utf-8")
    assert "<rect" not in favicon, "Favicon não é transparente"
    print(f"OK: {SITE} ({len(html.encode('utf-8'))} bytes, sha256 {hashlib.sha256(html.encode()).hexdigest()})")


if __name__ == "__main__":
    main()
