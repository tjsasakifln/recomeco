#!/usr/bin/env python3
"""Static checks for the standalone public site, without contacting production."""
from __future__ import annotations

import base64
import hashlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "index.html"
ORIGIN = "https://www.alphamercurymentory.com.br"
sys.path.insert(0, str(ROOT / "deploy"))
from build_ci_bundle import FILES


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


def validate_public_pages() -> None:
    page_paths = {
        "/" + name.removesuffix("index.html") if name.endswith("index.html") else "/" + name: source
        for name, source in FILES.items() if name.endswith(".html")
    }
    pages = {}
    titles, descriptions, placements = set(), set(), set()
    for route, source in page_paths.items():
        html = source.read_text(encoding="utf-8")
        parser = Parser()
        parser.feed(html)
        pages[route] = parser.tags
        ids = [attrs["id"] for _, attrs in parser.tags if "id" in attrs]
        assert len(ids) == len(set(ids)), f"{route}: IDs duplicados"
        assert sum(tag == "h1" for tag, _ in parser.tags) == 1, f"{route}: precisa ter um H1"
        title = re.findall(r"<title>([^<]+)</title>", html)
        assert len(title) == 1 and title[0] not in titles, f"{route}: título ausente ou repetido"
        titles.add(title[0])
        meta = {a.get("name", a.get("property")): a["content"] for tag, a in parser.tags if tag == "meta" and "content" in a}
        description = meta.get("description", "")
        assert description and description not in descriptions, f"{route}: descrição ausente ou repetida"
        descriptions.add(description)
        # O Google corta o título perto de 60 caracteres e a descrição perto de 160; o nome do
        # site aparece na linha de cima do resultado, então o título não precisa repetir a marca.
        if route not in ("/", "/404.html"):
            assert len(title[0]) <= 60, f"{route}: título com {len(title[0])} caracteres (máximo 60)"
            assert len(description) <= 160, f"{route}: descrição com {len(description)} caracteres (máximo 160)"
        else:
            assert route != "/" or re.search(
                r'<div itemscope itemtype="https://schema.org/WebSite"><meta itemprop="name" content="RECOMEÇO">', html
            ), "/: falta o WebSite com o nome do site para o Google"
        canonicals = [a["href"] for tag, a in parser.tags if tag == "link" and a.get("rel") == "canonical"]
        if route == "/404.html":
            assert "noindex" in meta.get("robots", "") and not canonicals
        else:
            assert canonicals == [ORIGIN + route] and "noindex" not in meta.get("robots", ""), route
            assert meta.get("og:url") == canonicals[0], route
            assert meta.get("og:image") == meta.get("twitter:image") == f"{ORIGIN}/social-recomeco.jpg", route
        if route != "/":
            assert not parser.scripts, f"{route}: a CSP permite apenas os scripts da home"
        purchase = [a for tag, a in parser.tags if tag == "a" and ("data-checkout" in a or "pay.kiwify.com.br" in a.get("href", ""))]
        assert purchase, f"{route}: link de compra ausente"
        for a in purchase:
            link = urlsplit(a["href"])
            assert (link.scheme, link.netloc, link.path, link.fragment) == ("https", "pay.kiwify.com.br", "/74LIJVA", ""), route
            query = parse_qs(link.query, strict_parsing=True)
            assert set(query) == {"region", "src", "s1", "s2", "s3"} and all(len(value) == 1 for value in query.values()), route
            assert query["region"] == ["br"] and query["src"] == ["site_recomeco"], route
            assert query["s3"] == ["conversao_v2"], route
            assert query["s2"] == [a["data-checkout"]] and a.get("referrerpolicy") == "no-referrer", route
            key = (query["s1"][0], query["s2"][0])
            assert key not in placements and all(re.fullmatch(r"[a-z0-9_-]+", value) for value in key), route
            placements.add(key)

    edges: dict[str, set[str]] = {route: set() for route in pages}
    for route, tags in pages.items():
        for tag, attrs in tags:
            href = attrs.get("href") if tag in ("a", "link") else attrs.get("src") if tag == "img" else None
            if not href or href.startswith("//"):
                continue
            link = urlsplit(href)
            if not (href.startswith(("/", "#")) or link.scheme + "://" + link.netloc == ORIGIN):
                continue
            path = link.path or route
            assert path in pages or path.lstrip("/") in FILES, f"{route}: link sem arquivo publicado: {href}"
            if link.fragment and path in pages:
                assert any(a.get("id") == link.fragment for _, a in pages[path]), f"{route}: âncora inválida: {href}"
            if tag == "a" and path in pages:
                edges[route].add(path)
    # Every canonical page must be reachable by links starting from the home.
    visited, queue = {"/"}, ["/"]
    while queue:
        for target in edges[queue.pop()] - visited:
            visited.add(target)
            queue.append(target)
    visited.discard("/404.html")
    assert visited == set(pages) - {"/404.html"}, f"Páginas sem link a partir da home: {sorted(set(pages) - visited - {'/404.html'})}"

    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    sitemap = ET.parse(FILES["sitemap.xml"]).getroot()
    entries = [node.text for node in sitemap.findall(f"{ns}url/{ns}loc")]
    assert len(entries) == len(set(entries)) and set(entries) == {ORIGIN + route for route in visited}, "Sitemap divergente"
    for node in sitemap.findall(f"{ns}url"):
        route = node.findtext(f"{ns}loc").removeprefix(ORIGIN)
        lastmod = node.findtext(f"{ns}lastmod") or ""
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", lastmod), f"{route}: lastmod ausente"
        modified = [a["content"] for tag, a in pages[route] if tag == "meta" and a.get("itemprop") == "dateModified"]
        if modified:
            assert lastmod == modified[0], f"{route}: lastmod {lastmod} difere do dateModified {modified[0]}"
    robots = FILES["robots.txt"].read_text(encoding="utf-8").splitlines()
    assert "Allow: /" in robots and f"Sitemap: {ORIGIN}/sitemap.xml" in robots and not any(line.startswith("Disallow:") for line in robots)
    assert all(source.is_file() for source in FILES.values()), "Arquivo público ausente"
    print(f"OK: {len(visited)} URLs canônicas, {len(pages)} páginas com CTA e {len(placements)} posições de compra")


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
    validate_public_pages()
    print(f"OK: {SITE} ({len(html.encode('utf-8'))} bytes, sha256 {hashlib.sha256(html.encode()).hexdigest()})")


if __name__ == "__main__":
    main()
