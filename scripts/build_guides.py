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

import base64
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
MANUAL_URLS = ("/", "/guias/", "/guias/organizar-dividas/", "/guias/negociar-dividas/", "/guias/acordo-cabe-no-orcamento/",
               "/autor/kaoru-sasaki/", "/sobre/")
AUTHOR_URL = "/autor/kaoru-sasaki/"
FOOTER_NAV = ('<a href="/">Início</a><a href="/guias/">Guias gratuitos</a><a href="/#livro">O livro</a>'
              '<a href="/autor/kaoru-sasaki/">O autor</a><a href="/sobre/">Como os guias são feitos</a>'
              '<a href="/#contato">Ajuda e contato</a><a href="/#mentoria">Mentoria</a><a href="/guias/videos/">Vídeos</a>')
# Vídeos: os MP4 ficam na VPS em /var/www/recomeco/media/videos/ (fora dos
# releases do CI) e são servidos em /videos/<chave>.mp4, com capa <chave>.jpg.
# Cada vídeo tem página própria em /guias/<page>/, com o vídeo como conteúdo
# principal e a transcrição de content/transcricoes/<chave>.txt; o guia de
# "guide" mostra o vídeo (o horizontal, se houver) e aponta para essas páginas.
VIDEOS = json.loads((ROOT / "content" / "videos.json").read_text(encoding="utf-8"))
TRANSCRIPTS = ROOT / "content" / "transcricoes"
VIDEO_HUB = "videos"


def video_length(v: dict) -> str:
    return v.get("length") or f'{v["minutes"]} min'


def guide_videos(slug: str) -> list[tuple[str, dict]]:
    """Vídeos de um guia, o horizontal (completo) antes dos curtos."""
    return sorted(((k, v) for k, v in VIDEOS.items() if v["guide"] == slug), key=lambda kv: kv[1]["vertical"])


def video_player(key: str, v: dict, preload: str = "none") -> str:
    name = esc(v["title"])
    size = 'width="1080" height="1920" style="aspect-ratio:9/16;width:min(100%,340px);margin-inline:auto"' if v["vertical"] else 'width="1920" height="1080"'
    return (f'<video controls preload="{preload}" playsinline {size} poster="/videos/{key}.jpg" aria-label="Vídeo: {name}">'
            f'<source src="/videos/{key}.mp4" type="video/mp4"></video>')


def video_meta(key: str, v: dict) -> str:
    """Propriedades de VideoObject que o Google pede: nome, descrição, capa, arquivo, data e duração."""
    expires = f'<meta itemprop="expires" content="{v["expires"]}T23:59:59-03:00">' if v.get("expires") else ""
    return (f'<meta itemprop="name" content="{esc(v["title"])}"><meta itemprop="description" content="{esc(v["description"])}">'
            f'<link itemprop="thumbnailUrl" href="{ORIGIN}/videos/{key}.jpg"><link itemprop="contentUrl" href="{ORIGIN}/videos/{key}.mp4">'
            f'<link itemprop="url" href="{ORIGIN}/guias/{v["page"]}/">'
            f'<meta itemprop="uploadDate" content="{v["uploaded"]}T12:00:00-03:00"><meta itemprop="duration" content="{v["duration"]}">{expires}')


def video_block(slug: str) -> str:
    videos = guide_videos(slug)
    if not videos:
        return ""
    key, v = videos[0]
    kind = "vídeo curto, narrado" if v["vertical"] else "narrado e com legendas"
    links = [f'<a href="/guias/{v["page"]}/">página do vídeo, com transcrição</a>']
    links += [f'<a href="/guias/{o["page"]}/">versão curta, em {video_length(o)}</a>' for _k, o in videos[1:]]
    if v.get("expires"):
        links.append(f'o que o vídeo diz vale até {brazilian_date(v["expires"])}; as regras novas estão no texto')
    return (f'<figure class="guide-video" itemprop="video" itemscope itemtype="https://schema.org/VideoObject">'
            f'{video_player(key, v)}'
            f'<figcaption><strong>Este guia em vídeo</strong> · {video_length(v)}, {kind} · {" · ".join(links)}</figcaption>'
            f'{video_meta(key, v)}</figure>\n      ')


def transcript_html(key: str) -> str:
    text = (TRANSCRIPTS / f"{key}.txt").read_text(encoding="utf-8")
    return "".join(f"<p>{esc(p.strip())}</p>" for p in text.split("\n\n") if p.strip())


def shell(*, slug: str, url: str, title: str, description: str, og_type: str,
          crumbs: list[tuple[str, str | None]], body: str) -> str:
    """Casca das páginas de vídeo: a mesma cabeça, cabeçalho, migalhas e rodapé dos guias."""
    title, description = esc(title), esc(description)
    items = "".join(
        f'<li itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem">'
        + (f'<a itemprop="item" href="{href}"><span itemprop="name">{esc(label)}</span></a>' if href
           else f'<span itemprop="name" aria-current="page">{esc(label)}</span>')
        + f'<meta itemprop="position" content="{n}"></li>'
        for n, (label, href) in enumerate(crumbs, start=1))
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="theme-color" content="#183624">
  <meta name="robots" content="max-image-preview:large">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="{og_type}">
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
  <link rel="stylesheet" href="/guias.css?v=editorial-6">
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
    <nav class="breadcrumb" aria-label="Caminho da página"><ol itemscope itemtype="https://schema.org/BreadcrumbList">{items}</ol></nav>
{body}
  </main>
  <footer class="wrap footer"><div><a class="footer-mark" href="/" aria-label="RECOMEÇO, página inicial"><img src="/logo-plantinha.svg" width="23" height="28" alt=""><strong>RECOMEÇO</strong></a><p class="footer-disclaimer">Kaoru Sasaki · Primeira edição digital · Conteúdo educacional.</p></div><nav aria-label="Rodapé">{FOOTER_NAV}</nav></footer>
</body>
</html>
"""


def article_meta(url: str, published: str, modified: str) -> str:
    return (f'<link itemprop="mainEntityOfPage" href="{url}"><meta itemprop="datePublished" content="{published}"><meta itemprop="dateModified" content="{modified}">'
            f'<link itemprop="image" href="{ORIGIN}/social-recomeco.jpg"><meta itemprop="inLanguage" content="pt-BR">'
            f'<span itemprop="publisher" itemscope itemtype="https://schema.org/Organization"><meta itemprop="name" content="RECOMEÇO"><link itemprop="url" href="{ORIGIN}/"><link itemprop="logo" href="{ORIGIN}/logo-plantinha.svg"></span>')


def book_aside(slug: str, thumb: str, text: str) -> str:
    return (f'<aside class="purchase" aria-labelledby="buy-title"><div class="purchase-reading"><img class="offer-thumb cover-mini livro-3d" src="{thumb}" width="126" height="189" alt="Capa do livro RECOMEÇO na tela de um celular" loading="lazy" decoding="async">'
            f'<div><p class="eyebrow">Para continuar no seu ritmo</p><h2 id="buy-title">Quer seguir com o livro?</h2><p>{esc(text)}</p></div></div>'
            f'<div class="purchase-actions"><p class="note">Livro digital · R$ 29,90 no Pix, boleto ou cartão.</p><a class="preview-link" href="/#amostra">Ver uma ideia do capítulo 1</a>'
            f'<a class="button primary" data-checkout="pos_video" href="{CHECKOUT.format(slug=slug, pos="pos_video")}" referrerpolicy="no-referrer" aria-label="Comprar o livro RECOMEÇO na Kiwify">Comprar o livro <span class="extern" aria-hidden="true">↗</span></a></div></aside>')


BOOK_TEXT = ("O livro RECOMEÇO leva o que o vídeo mostra até o fim: 12 capítulos curtos para pôr as dívidas no papel, "
             "decidir a ordem, negociar sem aceitar no impulso e manter o acordo, mesmo com renda que muda.")


def render_watch(key: str, v: dict, titles: dict[str, str], thumb: str) -> str:
    slug, url = v["page"], f"{ORIGIN}/guias/{v['page']}/"
    guide = f"/guias/{v['guide']}/"
    if guide not in titles:
        raise SystemExit(f"vídeo {key}: guia desconhecido {guide}")
    kind = "Vídeo curto" if v["vertical"] else "Vídeo"
    expires = (f'<p class="note">O prazo deste vídeo vale até {brazilian_date(v["expires"])}. Depois disso, confira as regras novas no guia.</p>'
               if v.get("expires") else "")
    others = "".join(f'<li><span class="related-intent">{"Vídeo curto" if o["vertical"] else "Vídeo"} · {video_length(o)}</span>'
                     f'<a href="/guias/{o["page"]}/">{esc(o["title"])}</a></li>'
                     for k, o in VIDEOS.items() if k != key)
    body = f"""    <article itemscope itemtype="https://schema.org/Article">
      {article_meta(url, v["uploaded"], v["uploaded"])}
      <header class="intro"><p class="eyebrow">{kind} · {video_length(v)} · Com transcrição</p><h1 itemprop="headline">{esc(v["title"])}</h1></header>
      <figure class="guide-video" itemprop="video" itemscope itemtype="https://schema.org/VideoObject">{video_player(key, v, "metadata")}<figcaption><strong>{kind}</strong> · {video_length(v)}, narrado · a transcrição completa está logo abaixo</figcaption>{video_meta(key, v)}</figure>
      <div class="copy"><p itemprop="description">{esc(v["description"])}</p><p class="byline">Por <span itemprop="author" itemscope itemtype="https://schema.org/Person"><a itemprop="url" href="{AUTHOR_URL}"><span itemprop="name">Kaoru Sasaki</span></a></span>, autor do <a href="/#livro">livro RECOMEÇO</a>. Publicado em <time datetime="{v["uploaded"]}">{brazilian_date(v["uploaded"])}</time>.</p></div>
      {expires}<aside class="copy tool" aria-labelledby="guide-title"><h2 id="guide-title">Quer ler com calma?</h2><p>O guia gratuito traz o passo a passo completo, com exemplos, prazos e as fontes oficiais.</p><a class="button secondary" href="{guide}">Ler o guia: {esc(titles[guide])}</a></aside>
      <section class="copy" aria-labelledby="transcricao"><h2 id="transcricao">Transcrição do vídeo</h2><div itemprop="articleBody">{transcript_html(key)}</div></section>
      {book_aside(slug, thumb, BOOK_TEXT)}
      <p class="copy share-line"><a href="{whatsapp_share(v["title"], url)}">Mandar este vídeo para alguém pelo WhatsApp <span class="extern" aria-hidden="true">↗</span></a></p>
    </article>
    <section class="copy related" aria-labelledby="related-title"><h2 id="related-title">Outros vídeos</h2><ul>{others}<li><span class="related-intent">Todos os vídeos</span><a href="/guias/{VIDEO_HUB}/">Ver a lista completa de vídeos</a></li></ul></section>"""
    return shell(slug=slug, url=url, title=v["seo_title"], description=v["seo_description"], og_type="video.other",
                 crumbs=[("Início", "/"), ("Guias", "/guias/"), ("Vídeos", f"/guias/{VIDEO_HUB}/"), (v["title"], None)], body=body)


def video_hub_modified() -> str:
    return max(v["uploaded"] for v in VIDEOS.values())


def render_video_hub(titles: dict[str, str], thumb: str) -> str:
    url, modified = f"{ORIGIN}/guias/{VIDEO_HUB}/", video_hub_modified()
    published = min(v["uploaded"] for v in VIDEOS.values())
    cards = []
    for group, vertical in (("Vídeos completos", False), ("Vídeos curtos", True)):
        items = "".join(
            f'<article class="guide-card"><p class="eyebrow">{video_length(v)}</p>'
            f'<h3><a href="/guias/{v["page"]}/">{esc(v["title"])}</a></h3><p>{esc(v["description"])}</p>'
            f'<p><a href="/guias/{v["guide"]}/">Guia: {esc(titles["/guias/" + v["guide"] + "/"])}</a></p></article>'
            for v in VIDEOS.values() if v["vertical"] == vertical)
        gid = "completos" if not vertical else "curtos"
        cards.append(f'<section class="copy" aria-labelledby="{gid}"><h2 id="{gid}">{group}</h2></section><div class="guide-grid">{items}</div>')
    body = f"""    <article itemscope itemtype="https://schema.org/Article">
      {article_meta(url, published, modified)}
      <header class="intro"><p class="eyebrow">Vídeos · Com transcrição</p><h1 itemprop="headline">Vídeos sobre dívidas, nome sujo e direitos</h1><p itemprop="description">Prefere ouvir a ler? Cada vídeo responde uma dúvida, tem a transcrição completa e o guia gratuito ao lado, para consultar depois.</p><p class="byline">Por <span itemprop="author" itemscope itemtype="https://schema.org/Person"><a itemprop="url" href="{AUTHOR_URL}"><span itemprop="name">Kaoru Sasaki</span></a></span>, autor do <a href="/#livro">livro RECOMEÇO</a>. Atualizado em <time datetime="{modified}">{brazilian_date(modified)}</time>.</p></header>
      <div itemprop="articleBody">{"".join(cards)}</div>
      {book_aside(VIDEO_HUB, thumb, BOOK_TEXT)}
    </article>"""
    return shell(slug=VIDEO_HUB, url=url, title="Vídeos do RECOMEÇO: dívidas, score e direitos",
                 description="Vídeos curtos e completos sobre limpar o nome, dívida caducada, score, superendividamento e abono, cada um com transcrição e o guia gratuito.",
                 og_type="website",
                 crumbs=[("Início", "/"), ("Guias", "/guias/"), ("Vídeos", None)], body=body)


def sitemap_video(key: str, v: dict) -> str:
    seconds = sum(int(n) * (60 if unit == "M" else 1) for n, unit in re.findall(r"(\d+)([MS])", v["duration"]))
    expires = f"<video:expiration_date>{v['expires']}T23:59:59-03:00</video:expiration_date>" if v.get("expires") else ""
    return (f"<video:video><video:thumbnail_loc>{ORIGIN}/videos/{key}.jpg</video:thumbnail_loc>"
            f"<video:title>{esc(v['title'])}</video:title><video:description>{esc(v['description'])}</video:description>"
            f"<video:content_loc>{ORIGIN}/videos/{key}.mp4</video:content_loc><video:duration>{seconds}</video:duration>"
            f"{expires}<video:publication_date>{v['uploaded']}T12:00:00-03:00</video:publication_date></video:video>")


REQUIRED = {"title", "description", "h1", "crumb", "eyebrow", "lead", "published", "modified", "intent",
            "tool", "buy", "sources", "related"}


# Índice dos guias: assunto (o eyebrow de cada página) e a ordem dos cartões no hub.
# Guia novo entra aqui; o gerador recusa página sem lugar ou com eyebrow diferente do assunto.
HUB_GROUPS = {
    'Nome sujo e score': (
        'limpar-o-nome',
        'nome-sujo-o-que-impede',
        'abrir-mei-com-nome-sujo',
        'quanto-tempo-o-nome-fica-sujo',
        'divida-caducada',
        'score-baixo',
        'nome-limpo-sem-credito',
        'consultar-cpf-gratis',
        'cadastro-positivo',
        'registrato',
        'conta-atrasada-no-serasa',
        'negativado-sem-aviso',
        'nome-negativado-indevidamente',
        'paguei-a-divida-e-o-nome-continua-sujo',
        'cancelar-protesto-cartorio',
        'cpf-usado-por-outra-pessoa',
        'valores-a-receber',
    ),
    'Negociar e fazer acordo': (
        'serasa-limpa-nome-como-funciona',
        'feirao-limpa-nome',
        'acordo-certo-e-confiavel',
        'parcelar-divida-ou-pagar-a-vista',
        'acordo-atrasado',
        'carta-de-quitacao',
        'desenrola-2026',
        'pagar-divida-com-fgts',
        'divida-vendida-empresa-de-cobranca',
    ),
    'Por tipo de dívida': (
        'divida-cartao-de-credito',
        'cheque-especial',
        'divida-de-emprestimo-no-banco',
        'divida-de-loja-crediario',
        'divida-fies',
        'consorcio-atrasado',
        'divida-com-agiota',
        'dividas-de-bets',
        'nota-promissoria',
    ),
    'Contas da casa': (
        'conta-de-luz-atrasada',
        'corte-de-luz-por-falta-de-pagamento',
        'tarifa-social-de-energia-eletrica',
        'conta-de-agua-atrasada',
        'gas-do-povo',
        'aluguel-atrasado-despejo',
        'condominio-atrasado',
        'iptu-atrasado',
        'mensalidade-escolar-atrasada',
    ),
    'Dívida com o governo': (
        'consultar-divida-ativa',
        'divida-ativa-da-uniao',
        'cpf-pendente-de-regularizacao',
        'ipva-atrasado',
        'multa-de-transito-atrasada',
        'pedagio-free-flow-nao-paguei',
        'mei-atrasado',
    ),
    'Crédito com segurança': (
        'emprestimo-para-negativado',
        'cartao-de-credito-para-negativado',
        'conta-digital-para-negativado',
        'financiar-carro-com-nome-sujo',
        'move-brasil-nome-sujo',
        'consorcio-com-nome-sujo',
        'portabilidade-de-credito',
        'juros-abusivos-emprestimo',
        'seguro-prestamista',
        'credito-do-trabalhador',
        'antecipacao-saque-aniversario',
        'consignado-inss',
        'bloqueio-consignado-inss',
        'consignado-indevido-inss',
    ),
    'Golpes e cobrança abusiva': (
        'golpe-limpa-nome',
        'cartao-clonado',
        'pix-errado',
        'boleto-falso',
        'cobranca-abusiva-ligacoes',
        'cobranca-indevida-devolucao-em-dobro',
        'reclamar-procon-consumidor-gov',
        'superendividamento',
        'superendividamento-para-idosos',
        'como-pedir-superendividamento',
    ),
    'Cobrança na Justiça': (
        'notificacao-extrajudicial',
        'fui-processado-por-divida',
        'pequenas-causas',
        'declaracao-de-hipossuficiencia',
        'prescricao-intercorrente',
        'penhora-de-salario',
        'divida-de-cartao-pode-penhorar-bens',
        'bloqueio-judicial-de-conta',
        'bolsa-familia-penhorado',
        'divida-pode-tomar-a-casa',
        'busca-e-apreensao-de-veiculo',
    ),
    'Família e dívidas': (
        'divida-do-marido',
        'divida-de-falecido-quem-paga',
        'pensao-alimenticia-atrasada',
        'emprestei-meu-nome-e-nao-pagaram',
        'emprestei-dinheiro-e-nao-pagaram',
        'fiador',
        'financas-do-casal',
        'ansiedade-por-dividas',
    ),
    'Organizar o dinheiro': (
        'recomecar-a-vida-do-zero',
        'sair-das-dividas-ganhando-pouco',
        'planilha-de-dividas',
        'orcamento-domestico',
        'como-organizar-o-salario',
        'reserva-de-emergencia',
        'como-juntar-dinheiro-ganhando-pouco',
        'como-nao-se-endividar',
    ),
    'Salário e benefícios': (
        'bolsa-familia-bloqueado',
        'seguro-desemprego',
        'rescisao',
        'fgts-bloqueado',
        'decimo-terceiro',
        'abono-salarial',
        'salario-maternidade',
    ),
}


# Clusters de tema: cada guia aponta para o guia principal do tema e para a página do livro;
# o guia principal lista todos os guias do tema. Guia sem tema explícito cai em "dívidas",
# exceto os de benefício e de programa social, que não tratam de dívida.
BOOK_ROUTE = "/#livro"
CLUSTERS = {
    'score': ('score e nome sujo', '/guias/score-baixo/', (
        'limpar-o-nome', 'nome-sujo-o-que-impede', 'quanto-tempo-o-nome-fica-sujo', 'divida-caducada',
        'nome-limpo-sem-credito', 'consultar-cpf-gratis', 'cadastro-positivo', 'conta-atrasada-no-serasa', 'negativado-sem-aviso',
        'nome-negativado-indevidamente', 'paguei-a-divida-e-o-nome-continua-sujo', 'cancelar-protesto-cartorio',
        'abrir-mei-com-nome-sujo', 'emprestimo-para-negativado', 'cartao-de-credito-para-negativado',
        'conta-digital-para-negativado', 'financiar-carro-com-nome-sujo', 'move-brasil-nome-sujo',
        'consorcio-com-nome-sujo',
    )),
    'registrato': ('Registrato e Banco Central', '/guias/registrato/', (
        'valores-a-receber', 'cpf-usado-por-outra-pessoa', 'portabilidade-de-credito',
        'consignado-indevido-inss', 'bloqueio-consignado-inss',
    )),
    'desenrola': ('Desenrola e acordos de dívida', '/guias/desenrola-2026/', (
        'serasa-limpa-nome-como-funciona', 'feirao-limpa-nome', 'acordo-certo-e-confiavel', 'golpe-limpa-nome',
        'parcelar-divida-ou-pagar-a-vista', 'acordo-atrasado', 'carta-de-quitacao', 'pagar-divida-com-fgts',
        'divida-vendida-empresa-de-cobranca', 'divida-fies',
    )),
    'divida': ('dívidas', '/guias/organizar-dividas/', ()),  # membros: os demais guias, menos NO_CLUSTER
}
NO_CLUSTER = set(HUB_GROUPS['Salário e benefícios']) | {'gas-do-povo', 'tarifa-social-de-energia-eletrica'}


def cluster_of(slug: str) -> str | None:
    if slug in NO_CLUSTER:
        return None
    for key, (_label, hub, members) in CLUSTERS.items():
        if slug in members or hub == f"/guias/{slug}/":
            return key
    return 'divida'


def cluster_links(slug: str, titles: dict[str, str], pages: list[dict], taken: set[str]) -> tuple[list[str], list[str], str]:
    """Itens de "Continue pelos guias" que ligam o guia ao tema (no início) e ao livro (no fim) e, no guia
    principal, a lista do tema. Não repete o guia principal se ele já está entre os relacionados."""
    key = cluster_of(slug)
    book = ('<li><span class="related-intent">O caminho inteiro, do inventário ao acordo cumprido</span>'
            f'<a href="{BOOK_ROUTE}">Conhecer o livro RECOMEÇO</a></li>')
    if key is None:
        return [], [book], ""
    label, hub, members = CLUSTERS[key]
    route = f"/guias/{slug}/"
    if route != hub:
        if hub in taken:
            return [], [book], ""
        return [f'<li><span class="related-intent">Guia principal sobre {esc(label)}</span><a href="{hub}">{esc(titles[hub])}</a></li>'], [book], ""
    if not members:
        members = tuple(p["slug"] for p in pages if cluster_of(p["slug"]) == key and f"/guias/{p['slug']}/" != hub)
    items = "".join(f'<li><a href="/guias/{m}/">{esc(titles[f"/guias/{m}/"])}</a></li>' for m in members)
    block = (f'<section class="copy related" aria-labelledby="tema-title"><h2 id="tema-title">Todos os guias sobre {esc(label)}</h2>'
             f'<p>Este é o guia principal do tema. Escolha abaixo a sua situação.</p><ul>{items}</ul></section>')
    return [], [book], block


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def with_budget_downloads(body: str) -> str:
    # Os links funcionam sem JavaScript e não exigem mais tipos de arquivo no
    # receptor de publicação. Nenhum download leva dados preenchidos pelo leitor.
    formats = {
        "csv": "text/csv;charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
    }
    for extension, mime in formats.items():
        filename = f"planilha-financeira-pessoal.{extension}"
        marker = f'href="/{filename}"'
        if marker not in body:
            continue
        source = CONTENT.parent / filename
        if extension == "csv":
            csv = source.with_suffix(".csv.template").read_text(encoding="utf-8")
            payload = csv.replace("\n", "\r\n").encode("utf-8-sig")
        else:
            payload = source.read_bytes()
        data = base64.b64encode(payload).decode("ascii")
        body = body.replace(marker, f'href="data:{mime};base64,{data}" download="{filename}"')
    return body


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
        problems = design_problems(meta["body"], meta["sections"])
        if problems:
            raise SystemExit(f"{path}: fora do padrão editorial (docs/design/README.md):\n  - " + "\n  - ".join(problems))
        pages.append(meta)
    placed = {slug: label for label, slugs in HUB_GROUPS.items() for slug in slugs}
    for meta in pages:
        if placed.get(meta["slug"]) != meta["eyebrow"]:
            raise SystemExit(f"content/guias/{meta['slug']}.html: eyebrow precisa ser um assunto de HUB_GROUPS e bater com o lugar do guia")
    extra = set(placed) - {meta["slug"] for meta in pages}
    if extra:
        raise SystemExit(f"HUB_GROUPS cita guias sem arquivo: {sorted(extra)}")
    return pages


# Vocabulário do texto corrido dos guias, o mesmo dos guias escritos à mão.
ALLOWED_TAGS = {"section", "h2", "h3", "p", "ul", "ol", "li", "strong", "em", "a", "div",
                "table", "caption", "thead", "tbody", "tr", "th", "td"}
ALLOWED_DIVS = {"guide-example", "guide-table-scroll"}


def design_problems(body: str, sections: list[tuple[str, str]]) -> list[str]:
    problems = []
    for tag, attrs in re.findall(r"<([a-zA-Z0-9]+)([^>]*)>", body):
        tag = tag.lower()
        if tag not in ALLOWED_TAGS:
            problems.append(f"tag <{tag}> não faz parte do vocabulário dos guias")
        if re.search(r"\s(style|on[a-z]+)=", attrs):
            problems.append(f"<{tag}> com atributo de estilo ou evento")
        if tag == "div":
            classes = set(re.findall(r'class="([^"]+)"', attrs)[0].split()) if 'class="' in attrs else set()
            if not classes & ALLOWED_DIVS:
                problems.append("<div> sem classe guide-example ou guide-table-scroll")
    # Caixa de destaque: rótulo em <h3>, depois o texto, como "Roteiro para falar ou escrever".
    for box in re.findall(r'<div class="guide-example">\s*(<[a-z0-9]+)', body):
        if box != "<h3":
            problems.append("caixa guide-example precisa começar com um <h3> de rótulo")
    numbered = [bool(re.match(r"\d+\. ", h2)) for _sid, h2 in sections]
    if any(numbered) and not all(numbered):
        problems.append("numere todas as seções (passo a passo) ou nenhuma (perguntas)")
    if re.search(r"<p>\s*<strong>[^<]{1,40}:</strong>", body):
        problems.append("rótulo em negrito no início do parágrafo: use uma caixa guide-example com <h3>")
    return sorted(set(problems))


def cover_thumb() -> str:
    source = (SITE / "guias" / "negociar-dividas" / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<img src="(data:image/webp;base64,[^"]+)"[^>]*data-3d="livro"', source)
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


def render(page: dict, titles: dict[str, str], thumb: str, pages: list[dict]) -> str:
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
    # Liga o guia aos vizinhos do mesmo assunto, para nenhum ficar dependente só do índice.
    group = HUB_GROUPS[page["eyebrow"]]
    taken = {route for _, route in page["related"]} | {f"/guias/{slug}/"}
    start = group.index(slug)
    siblings = [f"/guias/{s}/" for s in group[start + 1:] + group[:start]]
    for route in [r for r in siblings if r not in taken][:3]:
        related.append(f'<li><span class="related-intent">Também em {esc(page["eyebrow"])}</span><a href="{route}">{esc(titles[route])}</a></li>')
    lead, tail, cluster_block = cluster_links(slug, titles, pages, {route for _, route in page["related"]})
    related = lead + related + tail
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="theme-color" content="#183624">
  <meta name="robots" content="max-image-preview:large">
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
  <link rel="stylesheet" href="/guias.css?v=editorial-6">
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
      <link itemprop="mainEntityOfPage" href="{url}"><meta itemprop="datePublished" content="{page["published"]}"><meta itemprop="dateModified" content="{page["modified"]}"><link itemprop="image" href="{ORIGIN}/social-recomeco.jpg"><meta itemprop="inLanguage" content="pt-BR"><span itemprop="publisher" itemscope itemtype="https://schema.org/Organization"><meta itemprop="name" content="RECOMEÇO"><link itemprop="url" href="{ORIGIN}/"><link itemprop="logo" href="{ORIGIN}/logo-plantinha.svg"></span>
      <header class="intro"><p class="eyebrow">{esc(page["eyebrow"])} · Guia gratuito</p><h1 itemprop="headline">{esc(page["h1"])}</h1><p itemprop="description">{esc(page["lead"])}</p><p class="byline">Por <span itemprop="author" itemscope itemtype="https://schema.org/Person"><a itemprop="url" href="{AUTHOR_URL}"><span itemprop="name">Kaoru Sasaki</span></a></span>, autor do <a href="/#livro">livro RECOMEÇO</a>. Revisado em <time datetime="{page["modified"]}">{brazilian_date(page["modified"])}</time>.</p></header>
      {video_block(slug)}<nav class="reading-links" aria-label="Neste guia"><strong>Neste guia</strong><ul>{reading}</ul></nav>
      <div class="copy" itemprop="articleBody">
{with_mid_offer(page)}
      </div>
      <aside class="copy tool" aria-labelledby="tool-title"><h2 id="tool-title">Aplique o que acabou de ler</h2><p>{esc(tool["text"])}</p><a class="button secondary" href="{esc(tool["href"])}">{esc(tool["label"])}</a></aside>
      <aside class="purchase" aria-labelledby="buy-title"><div class="purchase-reading"><img class="offer-thumb cover-mini livro-3d" src="{thumb}" width="126" height="189" alt="Capa do livro RECOMEÇO na tela de um celular" loading="lazy" decoding="async"><div><p class="eyebrow">Para continuar no seu ritmo</p><h2 id="buy-title">Quer seguir com o livro?</h2><p>{esc(BOOK_END if page.get("oferta_meio", True) else buy["text"])}</p></div></div><div class="purchase-actions"><p class="note">Livro digital · R$ 29,90 no Pix, boleto ou cartão.</p><a class="preview-link" href="/#amostra">Ver uma ideia do capítulo 1</a><a class="button primary" data-checkout="pos_leitura" href="{CHECKOUT.format(slug=slug, pos='pos_leitura')}" referrerpolicy="no-referrer" aria-label="{esc(buy["label"])} na Kiwify">{esc(buy["label"])} <span class="extern" aria-hidden="true">↗</span></a></div></aside>
      <p class="copy share-line"><a href="{whatsapp_share(page["h1"], url)}">Mandar este guia para alguém pelo WhatsApp <span class="extern" aria-hidden="true">↗</span></a></p>
      <section class="copy sources" aria-labelledby="sources-title"><h2 id="sources-title">Fontes para consulta</h2><ul>{sources}</ul><p>Conteúdo educacional, revisado na data acima. Regras e programas mudam: confirme nos canais oficiais. Se houver fraude, processo ou risco a um bem essencial, procure orientação adequada à sua situação.</p></section>
    </article>
    <section class="copy related" aria-labelledby="related-title"><h2 id="related-title">Continue pelos guias gratuitos</h2><ul>{"".join(related)}</ul></section>{cluster_block}
  </main>
  <footer class="wrap footer"><div><a class="footer-mark" href="/" aria-label="RECOMEÇO, página inicial"><img src="/logo-plantinha.svg" width="23" height="28" alt=""><strong>RECOMEÇO</strong></a><p class="footer-disclaimer">Kaoru Sasaki · Primeira edição digital · Conteúdo educacional.</p></div><nav aria-label="Rodapé">{FOOTER_NAV}</nav></footer>
</body>
</html>
"""


# O texto da oferta do meio é o "buy.text" de cada guia. O bloco do fim usa BOOK_END, para a frase não se repetir na página.
MID_OFFER = (
    '<aside class="guide-example mid-offer" aria-label="Sobre o livro RECOMEÇO"><h3>Quer ir além desta dúvida?</h3>'
    '<p>{text}</p>'
    '<p>São 12 capítulos curtos para ler no celular. Custa <strong>R$ 29,90</strong> no Pix, boleto ou cartão, e o livro chega no seu e-mail.</p>'
    '<p><a class="button primary" data-checkout="meio_guia" href="{href}" referrerpolicy="no-referrer" aria-label="Comprar o livro por R$ 29,90 na Kiwify">Comprar o livro por R$ 29,90 <span class="extern" aria-hidden="true">↗</span></a></p>'
    '<p><a href="/#amostra">Ver uma ideia do capítulo 1</a> · <a href="{whatsapp}">Mandar este guia para o meu WhatsApp <span class="extern" aria-hidden="true">↗</span></a></p></aside>'
)
BOOK_END = ("O livro RECOMEÇO junta tudo num caminho só: pôr as dívidas no papel, decidir a ordem, "
            "negociar sem aceitar no impulso e manter o acordo, mesmo com renda que muda.")
MID_START, MID_END = "<!-- oferta-meio:inicio -->", "<!-- oferta-meio:fim -->"


def mid_offer(slug: str, h1: str, text: str) -> str:
    url = f"{ORIGIN}/guias/{slug}/"
    return MID_OFFER.format(text=esc(text), href=CHECKOUT.format(slug=slug, pos="meio_guia"),
                            whatsapp=whatsapp_share(h1, url, "Guia gratuito do RECOMEÇO, para ler depois"))


def with_mid_offer(page: dict) -> str:
    """Põe a ponte e a oferta depois da segunda seção, onde a leitora já recebeu ajuda e ainda está lendo.

    "ponte" (opcional) leva a outro guia. "oferta_meio": false tira a oferta de páginas sobre ameaça,
    vício, moradia ou falta do básico; a compra continua no menu e no fim.
    """
    slug, body = page["slug"], with_budget_downloads(page["body"])
    parts = body.split("</section>")
    if len(parts) < 4:
        raise SystemExit(f"{slug}: poucas seções para a oferta do meio")
    extra = ""
    if page.get("ponte"):
        p = page["ponte"]
        extra += f'<p class="ponte"><strong>{esc(p["pergunta"])}</strong> <a href="{esc(p["href"])}">{esc(p["link"])}</a>.</p>'
    if page.get("oferta_meio", True):
        extra += mid_offer(slug, page["h1"], page["buy"]["text"])
    return "</section>".join(parts[:2]) + "</section>\n        " + extra + "</section>".join(parts[2:])


def check_guide_links(page: dict, titles: dict[str, str]) -> None:
    """Todo guia leva, no próprio texto, a outro guia. "sem_ponte" registra o motivo de uma exceção."""
    own = f"/guias/{page['slug']}/"
    links = {href.split("#")[0] for href in re.findall(r'href="(/guias/[^"]+)"', page["body"])} & set(titles) - {own}
    if not links and not page.get("sem_ponte"):
        raise SystemExit(f"{page['slug']}: falta no texto um link para outro guia (ou o campo \"sem_ponte\" com o motivo)")
    ponte = page.get("ponte")
    if ponte and (ponte["href"] not in titles or ponte["href"] == own):
        raise SystemExit(f"{page['slug']}: ponte para guia desconhecido ou para a própria página: {ponte['href']}")


# Guias escritos à mão recebem a mesma oferta do meio e os mesmos links de tema, entre marcadores.
MANUAL_GUIDES = {
    "organizar-dividas": "O livro mostra como manter esta lista viva: revisar o mês, negociar uma dívida por vez e não voltar ao começo.",
    "negociar-dividas": "O livro ajuda a chegar à conversa com o limite já definido e a conferir a proposta antes do primeiro pagamento.",
    "acordo-cabe-no-orcamento": "O livro ajuda a calcular o limite do mês fraco e a levar o acordo até a última parcela.",
}
THEME_START, THEME_END = "<!-- tema:inicio -->", "<!-- tema:fim -->"


def refresh_manual(slug: str, titles: dict[str, str], pages: list[dict]) -> None:
    path = SITE / "guias" / slug / "index.html"
    source = path.read_text(encoding="utf-8")
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', source, re.S).group(1)
    offer = MID_START + mid_offer(slug, html.unescape(re.sub(r"<[^>]+>", "", h1)), MANUAL_GUIDES[slug]) + MID_END
    if MID_START in source:
        source = re.sub(re.escape(MID_START) + r".*?" + re.escape(MID_END), lambda _m: offer, source, flags=re.S)
    else:
        body = source.index('itemprop="articleBody"')
        first = source.index("</section>", body)
        second = source.index("</section>", first + 1) + len("</section>")
        source = source[:second] + "\n        " + offer + source[second:]
    source = re.sub(re.escape(THEME_START) + r".*?" + re.escape(THEME_END), "", source, flags=re.S)
    related = re.search(r'<h2 id="related-title">Continue pelos guias gratuitos</h2><ul>(.*?)</ul>', source, re.S)
    if not related:
        raise SystemExit(f"{slug}: seção de guias relacionados não encontrada")
    lead, tail, _block = cluster_links(slug, titles, pages, set(re.findall(r'href="([^"]+)"', related.group(1))))
    wrap = lambda items: THEME_START + "".join(items) + THEME_END if items else ""
    source = source[:related.start(1)] + wrap(lead) + related.group(1) + wrap(tail) + source[related.end(1):]
    write(path, source)


def whatsapp_share(h1: str, url: str, prefix: str = "") -> str:
    from urllib.parse import quote
    text = f"{prefix}: {h1}: {url}" if prefix else f"{h1}: {url}"
    return esc("https://wa.me/?text=" + quote(text, safe=""))


MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def brazilian_date(value: str) -> str:
    year, month, day = (int(part) for part in value.split("-"))
    return f"{day} de {MONTHS[month - 1]} de {year}"


def render_hub(pages: list[dict]) -> str:
    """Agrupa os guias por assunto, na ordem de HUB_GROUPS, com um sumário de âncoras no topo."""
    by_slug = {p["slug"]: p for p in pages}
    parts, toc = [], []
    index = 3  # os três guias escritos à mão ocupam 01 a 03 no topo do índice
    for number, (label, slugs) in enumerate(HUB_GROUPS.items(), start=1):
        cards = []
        for slug in slugs:
            p = by_slug[slug]
            index += 1
            # Mesma anatomia dos cartões originais: índice e rótulo, título, frase da leitora.
            cards.append(
                f'<article class="guide-card"><p class="eyebrow"><span class="guide-index" aria-hidden="true">{index:02d} /</span> {esc(p["crumb"])}</p>'
                f'<h3><a href="/guias/{p["slug"]}/">{esc(p["h1"])}</a></h3><p>{esc(p["intent"])}</p></article>'
            )
        toc.append(f'<li><a href="#assunto-{number}">{esc(label)}</a> ({len(slugs)})</li>')
        parts.append(f'<section class="copy" aria-labelledby="assunto-{number}"><h2 id="assunto-{number}">{esc(label)}</h2></section>'
                     f'<div class="guide-grid">{"".join(cards)}</div>')
    return (f'{HUB_START}<section class="copy" aria-labelledby="mais-guias"><h2 id="mais-guias">Mais guias por assunto</h2>'
            f'<p>Respostas diretas para as dúvidas mais buscadas sobre nome sujo, dívidas, contas atrasadas, acordos e direitos. Escolha o assunto:</p>'
            f'<p>Prefere assistir? <a href="/guias/{VIDEO_HUB}/">Veja os vídeos, com transcrição</a>.</p>'
            f'<ul>{"".join(toc)}</ul></section>'
            f'{"".join(parts)}{HUB_END}')


# Data da última mudança real no texto da home. Atualize junto com site/index.html.
HOME_MODIFIED = "2026-12-28"


def render_sitemap(pages: list[dict]) -> str:
    current = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    lastmods = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", current))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">']
    for route in MANUAL_URLS:
        loc = ORIGIN + route
        lastmod = {"/": HOME_MODIFIED, "/guias/": max(p["modified"] for p in pages)}.get(route) or manual_lastmod(route) or lastmods[loc]
        lines.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>")
    for p in pages:
        lines.append(f"  <url><loc>{ORIGIN}/guias/{p['slug']}/</loc><lastmod>{p['modified']}</lastmod></url>")
    lines.append(f"  <url><loc>{ORIGIN}/guias/{VIDEO_HUB}/</loc><lastmod>{video_hub_modified()}</lastmod></url>")
    for key, v in VIDEOS.items():
        lines.append(f"  <url><loc>{ORIGIN}/guias/{v['page']}/</loc><lastmod>{v['uploaded']}</lastmod>{sitemap_video(key, v)}</url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def manual_lastmod(route: str) -> str | None:
    """Data de revisão de uma página escrita à mão, lida do dateModified dela, se houver."""
    source = (SITE / route.strip("/") / "index.html").read_text(encoding="utf-8")
    match = re.search(r'itemprop="dateModified" content="(\d{4}-\d{2}-\d{2})"', source)
    return match.group(1) if match else None


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")
        print(f"atualizado: {path.relative_to(ROOT)}")


def main() -> None:
    pages = load_pages()
    titles = titles_by_route(pages)
    slugs = {p["slug"] for p in pages}
    seen: set[str] = set()
    for key, (_label, hub, members) in CLUSTERS.items():
        if hub not in titles:
            raise SystemExit(f"CLUSTERS[{key}]: guia principal desconhecido {hub}")
        unknown, repeated = set(members) - slugs, set(members) & seen
        if unknown or repeated or set(members) & NO_CLUSTER:
            raise SystemExit(f"CLUSTERS[{key}]: guias inexistentes {sorted(unknown)}, repetidos {sorted(repeated)} ou sem tema")
        seen |= set(members)
    for page in pages:
        check_guide_links(page, titles)
    thumb = cover_thumb()
    for page in pages:
        write(SITE / "guias" / page["slug"] / "index.html", render(page, titles, thumb, pages))
    pages_taken = slugs | {r.strip("/").split("/")[-1] for r in titles}
    for key, v in VIDEOS.items():
        if v["page"] in pages_taken or not (TRANSCRIPTS / f"{key}.txt").is_file():
            raise SystemExit(f"vídeo {key}: página {v['page']} já usada ou transcrição ausente")
        write(SITE / "guias" / v["page"] / "index.html", render_watch(key, v, titles, thumb))
    write(SITE / "guias" / VIDEO_HUB / "index.html", render_video_hub(titles, thumb))
    for slug in MANUAL_GUIDES:
        refresh_manual(slug, titles, pages)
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
