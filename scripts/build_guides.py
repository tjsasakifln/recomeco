#!/usr/bin/env python3
"""Gera os guias de content/guias/*.html, o índice de /guias/ e o sitemap.

Cada arquivo de conteúdo começa com um comentário HTML contendo JSON com os
metadados da página e segue com as seções do corpo (<section id="..."><h2>).
O gerador monta a casca do site (cabeçalho, migalhas, compra, fontes, guias
relacionados, rodapé) igual à dos guias escritos à mão, para que a validação e o
design continuem valendo. Rode depois de editar um conteúdo:

    python scripts/build_guides.py

e confira com ``python scripts/validate_site.py``. Na CI, o mesmo comando seguido
de ``git diff --exit-code -- site`` garante que o HTML publicado está em dia.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
CONTENT = ROOT / "content" / "guias"
ORIGIN = "https://www.alphamercurymentory.com.br"
CHECKOUT = "https://pay.kiwify.com.br/74LIJVA?region=br&amp;src=site_recomeco&amp;s1={slug}&amp;s2={pos}&amp;s3=conversao_v2"
HUB_START, HUB_END = "<!-- guias-gerados:inicio -->", "<!-- guias-gerados:fim -->"
# URLs escritas à mão, mantidas no sitemap antes das geradas.
MANUAL_URLS = ("/", "/guias/", "/guias/organizar-dividas/", "/guias/negociar-dividas/", "/guias/acordo-cabe-no-orcamento/")
REQUIRED = {"title", "description", "h1", "crumb", "eyebrow", "lead", "published", "modified", "intent",
            "tool", "buy", "sources", "related"}


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def load_pages() -> list[dict]:
    pages = []
    for path in sorted(CONTENT.glob("*.html")):
        raw = path.read_text(encoding="utf-8")
        match = re.match(r"\s*<!--(.*?)-->\s*(.*)\Z", raw, re.S)
        if not match:
            raise SystemExit(f"{path}: falta o comentário JSON inicial")
        meta = json.loads(match.group(1))
        missing = REQUIRED - set(meta)
        if missing:
            raise SystemExit(f"{path}: faltam campos {sorted(missing)}")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.stem):
            raise SystemExit(f"{path}: nome de arquivo inválido para URL")
        meta["slug"] = path.stem
        # Tabelas com rolagem lateral precisam receber foco pelo teclado e ter nome.
        meta["body"] = re.sub(
            r'<div class="guide-table-scroll"><table class="guide-table"><caption>(.*?)</caption>',
            lambda m: f'<div class="guide-table-scroll" role="region" aria-label="{esc(m.group(1))}" tabindex="0"><table class="guide-table"><caption>{m.group(1)}</caption>',
            match.group(2).strip(),
        )
        meta["sections"] = re.findall(r'<section id="([a-z0-9-]+)">\s*<h2>(.*?)</h2>', meta["body"], re.S)
        if len(meta["sections"]) < 3:
            raise SystemExit(f"{path}: use ao menos três seções com id e h2")
        pages.append(meta)
    return pages


def cover_thumb() -> str:
    source = (SITE / "guias" / "negociar-dividas" / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<img class="offer-thumb cover-mini" src="(data:image/webp;base64,[^"]+)"', source)
    if not match:
        raise SystemExit("Miniatura da capa não encontrada no guia de referência")
    return match.group(1)


def titles_by_route(pages: list[dict]) -> dict[str, str]:
    titles = {
        "/guias/organizar-dividas/": "Como organizar dívidas com pouco dinheiro",
        "/guias/negociar-dividas/": "Como negociar dívidas com o credor: roteiro e cuidados",
        "/guias/acordo-cabe-no-orcamento/": "Como saber se um acordo de dívida cabe no orçamento",
    }
    titles.update({f"/guias/{p['slug']}/": p["h1"] for p in pages})
    return titles


def render(page: dict, titles: dict[str, str], thumb: str) -> str:
    slug, url = page["slug"], f"{ORIGIN}/guias/{page['slug']}/"
    title, description = esc(page["title"]), esc(page["description"])
    reading = "".join(f'<li><a href="#{sid}">{re.sub(r"^[0-9]+[.] ", "", h2)}</a></li>' for sid, h2 in page["sections"])
    tool = page["tool"]
    buy = page["buy"]
    sources = "".join(
        f'<li><a href="{esc(href)}">{esc(label)} <span class="extern" aria-hidden="true">↗</span></a></li>'
        for label, href in page["sources"]
    )
    related = []
    for intent, route in page["related"]:
        if route not in titles:
            raise SystemExit(f"{slug}: guia relacionado desconhecido {route}")
        related.append(f'<li><span class="related-intent">{esc(intent)}</span><a href="{route}">{esc(titles[route])}</a></li>')
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="theme-color" content="#183624">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="article">
  <meta property="og:locale" content="pt_BR">
  <meta property="og:site_name" content="RECOMEÇO">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{ORIGIN}/social-recomeco.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="RECOMEÇO, de Kaoru Sasaki. Um broto verde cresce no solo seco.">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="{ORIGIN}/social-recomeco.jpg">
  <meta name="twitter:image:alt" content="RECOMEÇO, de Kaoru Sasaki. Um broto verde cresce no solo seco.">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml" sizes="any">
  <link rel="stylesheet" href="/guias.css?v=editorial-1">
</head>
<body>
  <a class="skip-link" href="#conteudo">Ir para o conteúdo</a>
  <header class="site-head site-chrome">
    <div class="wrap masthead masthead-inner">
      <a class="brand" href="/" aria-label="RECOMEÇO, página inicial"><span class="brand-mark" aria-hidden="true"><img src="/logo-plantinha.svg" width="34" height="41" alt=""></span><span><strong>RECOMEÇO</strong><small>livro digital</small></span></a>
      <nav aria-label="Navegação principal"><a href="/guias/">Guias</a><a href="/#livro">O livro</a><a class="guide-nav-buy" data-checkout="menu" href="{CHECKOUT.format(slug=slug, pos='menu')}" referrerpolicy="no-referrer" aria-label="Comprar livro na Kiwify">Comprar livro <span class="extern" aria-hidden="true">↗</span></a></nav>
    </div>
  </header>
  <main id="conteudo" class="wrap editorial" tabindex="-1">
    <nav class="breadcrumb" aria-label="Caminho da página"><ol itemscope itemtype="https://schema.org/BreadcrumbList"><li itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><a itemprop="item" href="/"><span itemprop="name">Início</span></a><meta itemprop="position" content="1"></li><li itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><a itemprop="item" href="/guias/"><span itemprop="name">Guias</span></a><meta itemprop="position" content="2"></li><li itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><span itemprop="name" aria-current="page">{esc(page["crumb"])}</span><meta itemprop="position" content="3"></li></ol></nav>
    <article itemscope itemtype="https://schema.org/Article">
      <link itemprop="mainEntityOfPage" href="{url}"><meta itemprop="datePublished" content="{page["published"]}"><meta itemprop="dateModified" content="{page["modified"]}"><link itemprop="image" href="{ORIGIN}/social-recomeco.jpg"><meta itemprop="inLanguage" content="pt-BR">
      <header class="intro"><p class="eyebrow">{esc(page["eyebrow"])} · Guia gratuito</p><h1 itemprop="headline">{esc(page["h1"])}</h1><p itemprop="description">{esc(page["lead"])}</p><p class="byline">Guia do <span itemprop="author" itemscope itemtype="https://schema.org/Organization"><a itemprop="url" href="/"><span itemprop="name">projeto RECOMEÇO</span></a></span>, com base no <a href="/#livro">livro de Kaoru Sasaki</a>. Revisado em <time datetime="{page["modified"]}">{brazilian_date(page["modified"])}</time>.</p></header>
      <nav class="reading-links" aria-label="Neste guia"><strong>Neste guia</strong><ul>{reading}</ul></nav>
      <div class="copy" itemprop="articleBody">
{page["body"]}
      </div>
      <aside class="copy tool" aria-labelledby="tool-title"><h2 id="tool-title">Aplique o que acabou de ler</h2><p>{esc(tool["text"])}</p><a class="button secondary" href="{esc(tool["href"])}">{esc(tool["label"])}</a></aside>
      <aside class="purchase" aria-labelledby="buy-title"><div class="purchase-reading"><img class="offer-thumb cover-mini" src="{thumb}" width="96" height="144" alt="Capa do livro RECOMEÇO" loading="lazy" decoding="async"><div><p class="eyebrow">Para continuar no seu ritmo</p><h2 id="buy-title">Quer seguir com o livro?</h2><p>{esc(buy["text"])}</p></div></div><div class="purchase-actions"><p class="note">Livro digital · R$ 29,90 no Pix, boleto ou cartão.</p><a class="preview-link" href="/#amostra">Ler o trecho do capítulo 1</a><a class="button primary" data-checkout="pos_leitura" href="{CHECKOUT.format(slug=slug, pos='pos_leitura')}" referrerpolicy="no-referrer" aria-label="{esc(buy["label"])} na Kiwify">{esc(buy["label"])} <span class="extern" aria-hidden="true">↗</span></a></div></aside>
      <section class="copy sources" aria-labelledby="sources-title"><h2 id="sources-title">Fontes para consulta</h2><ul>{sources}</ul><p>Conteúdo educacional, revisado na data acima. Regras e programas mudam: confirme nos canais oficiais. Se houver fraude, processo ou risco a um bem essencial, procure orientação adequada à sua situação.</p></section>
    </article>
    <section class="copy related" aria-labelledby="related-title"><h2 id="related-title">Continue pelos guias gratuitos</h2><ul>{"".join(related)}</ul></section>
  </main>
  <footer class="wrap footer"><div><a class="footer-mark" href="/" aria-label="RECOMEÇO, página inicial"><img src="/logo-plantinha.svg" width="23" height="28" alt=""><strong>RECOMEÇO</strong></a><p class="footer-disclaimer">Kaoru Sasaki · Primeira edição digital · Conteúdo educacional.</p></div><nav aria-label="Rodapé"><a href="/">Início</a><a href="/guias/">Guias gratuitos</a><a href="/#livro">O livro</a><a href="/#contato">Ajuda e contato</a><a href="/#mentoria">Mentoria</a></nav></footer>
</body>
</html>
"""


MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def brazilian_date(value: str) -> str:
    year, month, day = (int(part) for part in value.split("-"))
    return f"{day} de {MONTHS[month - 1]} de {year}"


def render_hub(pages: list[dict]) -> str:
    cards = "".join(
        f'<article class="guide-card"><p class="eyebrow">{esc(p["eyebrow"])}</p>'
        f'<h3><a href="/guias/{p["slug"]}/">{esc(p["h1"])}</a></h3><p>{esc(p["intent"])}</p></article>'
        for p in pages
    )
    return (f'{HUB_START}<section class="copy" aria-labelledby="mais-guias"><h2 id="mais-guias">Mais guias por assunto</h2>'
            f'<p>Respostas diretas para as dúvidas mais buscadas sobre nome sujo, dívidas e acordos.</p></section>'
            f'<div class="guide-grid">{cards}</div>{HUB_END}')


def render_sitemap(pages: list[dict]) -> str:
    current = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    lastmods = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", current))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for route in MANUAL_URLS:
        loc = ORIGIN + route
        lines.append(f"  <url><loc>{loc}</loc><lastmod>{lastmods[loc]}</lastmod></url>")
    for p in pages:
        lines.append(f"  <url><loc>{ORIGIN}/guias/{p['slug']}/</loc><lastmod>{p['modified']}</lastmod></url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")
        print(f"atualizado: {path.relative_to(ROOT)}")


def main() -> None:
    pages = load_pages()
    titles = titles_by_route(pages)
    thumb = cover_thumb()
    for page in pages:
        write(SITE / "guias" / page["slug"] / "index.html", render(page, titles, thumb))
    hub_path = SITE / "guias" / "index.html"
    hub = hub_path.read_text(encoding="utf-8")
    block = render_hub(pages)
    if HUB_START in hub:
        hub = re.sub(re.escape(HUB_START) + r".*?" + re.escape(HUB_END), lambda _m: block, hub, flags=re.S)
    else:
        anchor = '<aside class="guide-companion">'
        if hub.count(anchor) != 1:
            raise SystemExit("Ponto de inserção do índice de guias não encontrado")
        hub = hub.replace(anchor, block + "\n    " + anchor)
    write(hub_path, hub)
    write(SITE / "sitemap.xml", render_sitemap(pages))
    print(f"OK: {len(pages)} guias gerados")


if __name__ == "__main__":
    main()
