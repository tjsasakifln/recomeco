#!/usr/bin/env python3
"""Static checks for the standalone public site, without contacting production."""
from __future__ import annotations

import base64
import hashlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import json as _json

# Mídia servida pela VPS em /videos/, instalada à mão fora dos releases do CI.
MEDIA = {f"/videos/{slug}.{ext}" for slug in _json.loads(
    (Path(__file__).resolve().parents[1] / "content" / "videos.json").read_text(encoding="utf-8")) for ext in ("mp4", "jpg")}
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "index.html"
ORIGIN = "https://www.alphamercurymentory.com.br"
SOCIAL_IMAGE = f"{ORIGIN}/social-recomeco.jpg"
sys.path.insert(0, str(ROOT / "deploy"))
from build_ci_bundle import FILES


class Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.head_tags: list[tuple[str, dict[str, str]]] = []
        self.head_titles: list[str] = []
        self.scripts: list[str] = []
        self._in_head = False
        self._title: list[str] | None = None
        self._script: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        self.tags.append((tag, values))
        if self._in_head:
            self.head_tags.append((tag, values))
        if tag == "head":
            self._in_head = True
        if tag == "title" and self._in_head:
            self._title = []
        if tag == "script":
            self._script = []

    def handle_data(self, data: str) -> None:
        if self._script is not None:
            self._script.append(data)
        if self._title is not None:
            self._title.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script is not None:
            self.scripts.append("".join(self._script))
            self._script = None
        if tag == "title" and self._title is not None:
            self.head_titles.append("".join(self._title))
            self._title = None
        if tag == "head":
            self._in_head = False


def validate_metadata(route: str, page: Parser) -> tuple[str, str]:
    def meta_value(key: str) -> str:
        def matches(tag: str, attrs: dict[str, str]) -> bool:
            return tag == "meta" and attrs.get("name", attrs.get("property", "")).strip().casefold() == key

        values = [a.get("content", "").strip() for tag, a in page.tags if matches(tag, a)]
        in_head = sum(matches(tag, a) for tag, a in page.head_tags)
        assert len(values) <= 1 and len(values) == in_head, f"{route}: meta {key} repetida ou fora do head"
        return values[0] if values else ""

    def canonicals(tags: list[tuple[str, dict[str, str]]]) -> list[str]:
        return [a.get("href", "") for tag, a in tags if tag == "link" and "canonical" in a.get("rel", "").lower().split()]

    assert [a.get("lang", "").lower() for tag, a in page.tags if tag == "html"] == ["pt-br"], f"{route}: idioma do HTML inválido"
    assert sum(tag == "head" for tag, _ in page.tags) == 1, f"{route}: precisa ter um head"
    assert not any(tag == "base" for tag, _ in page.tags), f"{route}: base altera os endereços dos links"
    assert len(page.head_titles) == sum(tag == "title" for tag, _ in page.tags) == 1, f"{route}: título ausente, repetido ou fora do head"
    title = " ".join(page.head_titles[0].split())
    description = " ".join(meta_value("description").split())
    assert title and description, f"{route}: título ou descrição vazios"
    viewport = {item.strip() for item in meta_value("viewport").casefold().split(",")}
    assert "width=device-width" in viewport, f"{route}: viewport mobile ausente"
    assert all("alt" in a for tag, a in page.tags if tag == "img"), f"{route}: imagem sem atributo alt"

    canonical = ORIGIN + route
    directives = {
        bot: {flag.strip().partition(":")[0] for flag in meta_value(bot).casefold().split(",")}
        for bot in ("robots", "googlebot", "bingbot")
    }
    if route == "/404.html":
        assert "noindex" in directives["robots"] and not canonicals(page.tags), f"{route}: deve ficar fora do índice e sem canonical"
    else:
        assert canonicals(page.tags) == canonicals(page.head_tags) == [canonical], f"{route}: canonical incorreta ou fora do head"
        for bot, flags in directives.items():
            assert not flags.intersection({"noindex", "nofollow", "none", "unavailable_after"}), f"{route}: meta {bot} bloqueia indexação ou links"
        social = {
            "og:locale": "pt_BR", "og:site_name": "RECOMEÇO", "og:url": canonical,
            "og:title": title, "og:description": description, "og:image": SOCIAL_IMAGE,
            "twitter:card": "summary_large_image", "twitter:title": title,
            "twitter:description": description, "twitter:image": SOCIAL_IMAGE,
        }
        for key, expected in social.items():
            assert " ".join(meta_value(key).split()) == expected, f"{route}: meta {key} ausente ou divergente"
    return title, description


def iso_day(value: str) -> date:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Data fora do padrão AAAA-MM-DD: {value!r}")
    return date.fromisoformat(value)


def validate_article(route: str, tags: list[tuple[str, dict[str, str]]]) -> None:
    if not (route.startswith("/guias/") and route != "/guias/"):
        return
    article = [(tag, a) for tag, a in tags if a.get("itemtype") == "https://schema.org/Article"]

    def property_attrs(name: str, tag: str) -> list[dict[str, str]]:
        return [a for t, a in tags if t == tag and name in a.get("itemprop", "").split()]

    assert len(article) == 1 and article[0][0] == "article" and "itemscope" in article[0][1], f"{route}: falta Article em dados estruturados"
    assert len(property_attrs("headline", "h1")) == 1 and len(property_attrs("articleBody", "div")) == 1, f"{route}: falta título ou corpo em Article"
    for prop, href in (("mainEntityOfPage", ORIGIN + route), ("image", SOCIAL_IMAGE)):
        assert [a.get("href") for a in property_attrs(prop, "link")] == [href], f"{route}: Article tem {prop} incorreto"
    days = [[a.get("content", "") for a in property_attrs(field, "meta")] for field in ("datePublished", "dateModified")]
    assert all(len(values) == 1 for values in days), f"{route}: datas de Article ausentes ou repetidas"
    assert iso_day(days[0][0]) <= iso_day(days[1][0]), f"{route}: Article foi modificado antes de ser publicado"


def internal_link(origin: str, route: str, href: str) -> tuple[str, str] | None:
    link = urlsplit(urljoin(origin + route, href))
    if f"{link.scheme}://{link.netloc}" != origin:
        return None
    return unquote(link.path or "/"), unquote(link.fragment)


def validate_robots(robots: str) -> None:
    directives: dict[str, list[str]] = {}
    for line in robots.splitlines():
        key, separator, value = line.split("#", 1)[0].partition(":")
        if separator:
            directives.setdefault(key.strip().casefold(), []).append(value.strip())
    assert "*" in directives.get("user-agent", []) and "/" in directives.get("allow", []), "robots.txt: acesso público não declarado"
    assert not any(directives.get("disallow", [])), "robots.txt: contém bloqueio de rastreamento"
    assert directives.get("sitemap") == [f"{ORIGIN}/sitemap.xml"], "robots.txt: sitemap ausente ou divergente"


def validate_public_pages() -> None:
    page_paths = {
        "/" + name.removesuffix("index.html") if name.endswith("index.html") else "/" + name: source
        for name, source in FILES.items() if name.endswith(".html")
    }
    pages = {}
    titles, descriptions, placements = set(), set(), set()
    unpublished = set((ROOT / "site").rglob("*.html")) - set(page_paths.values())
    assert not unpublished, f"Arquivos HTML fora do pacote público: {sorted(unpublished)}"
    for route, source in page_paths.items():
        html = source.read_text(encoding="utf-8")
        parser = Parser()
        parser.feed(html)
        pages[route] = parser.tags
        ids = [attrs["id"] for _, attrs in parser.tags if "id" in attrs]
        assert len(ids) == len(set(ids)), f"{route}: IDs duplicados"
        assert sum(tag == "h1" for tag, _ in parser.tags) == 1, f"{route}: precisa ter um H1"
        title, description = validate_metadata(route, parser)
        assert title.casefold() not in titles, f"{route}: título repetido"
        assert description.casefold() not in descriptions, f"{route}: descrição repetida"
        titles.add(title.casefold())
        descriptions.add(description.casefold())
        validate_article(route, parser.tags)
        # Limites editoriais para reduzir truncamento, não limites do Google.
        if route != "/404.html":
            assert len(title) <= 60, f"{route}: título com {len(title)} caracteres (máximo 60)"
            assert len(description) <= 160, f"{route}: descrição com {len(description)} caracteres (máximo 160)"
        if route == "/":
            assert (
                'itemtype="https://schema.org/WebSite"' in html and 'itemprop="name" content="RECOMEÇO"' in html
            ), "/: falta o WebSite com o nome do site para o Google"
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
            if not href:
                continue
            target = internal_link(ORIGIN, route, href)
            if target is None:
                continue
            path, fragment = target
            if path in MEDIA:  # vídeos e capas ficam na VPS, fora do release (content/videos.json)
                continue
            assert path in pages or path.lstrip("/") in FILES, f"{route}: link sem arquivo publicado: {href}"
            if fragment and path in pages:
                assert any(a.get("id") == fragment for _, a in pages[path]), f"{route}: âncora inválida: {href}"
            if tag == "a" and path in pages:
                assert path != "/404.html" or route == path, f"{route}: link para a página de erro: {href}"
                if "nofollow" not in attrs.get("rel", "").casefold().split():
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
    assert sitemap.tag == f"{ns}urlset" and all(node.tag == f"{ns}url" for node in sitemap), "Estrutura de sitemap inválida"
    entries = []
    for node in sitemap:
        locations, days = node.findall(f"{ns}loc"), node.findall(f"{ns}lastmod")
        assert len(locations) == len(days) == 1 and locations[0].text and days[0].text, "Sitemap: URL ou lastmod ausente ou repetido"
        entries.append(locations[0].text)
    assert len(entries) == len(set(entries)) and set(entries) == {ORIGIN + route for route in visited}, "Sitemap divergente"
    for node in sitemap:
        route = node.findtext(f"{ns}loc").removeprefix(ORIGIN)
        lastmod = node.findtext(f"{ns}lastmod")
        iso_day(lastmod)
        modified = [a["content"] for tag, a in pages[route] if tag == "meta" and a.get("itemprop") == "dateModified"]
        if modified:
            assert modified == [lastmod], f"{route}: lastmod {lastmod} difere de dateModified {modified}"
    validate_robots(FILES["robots.txt"].read_text(encoding="utf-8"))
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
