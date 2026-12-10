# SEO e conversão do RECOMEÇO

O domínio canônico é `https://www.alphamercurymentory.com.br/`. A home responde
à busca pelo livro e pelo autor. Os guias tratam necessidades diferentes:

| URL | Intenção do leitor | Próxima ação |
| --- | --- | --- |
| `/` | Encontrar o livro e avaliar o método | Comprar a edição digital, ler a amostra ou abrir o caderno |
| `/guias/` | Encontrar um primeiro passo gratuito | Escolher um guia para a situação atual |
| `/guias/organizar-dividas/` | Pôr contas atrasadas em ordem | Montar o inventário, depois seguir com o livro |
| `/guias/negociar-dividas/` | Preparar a conversa com o credor | Aplicar o roteiro, depois consultar o método completo |
| `/guias/acordo-cabe-no-orcamento/` | Avaliar uma oferta recebida | Comparar entrada, parcelas e total antes de decidir |
| `/autor/kaoru-sasaki/` | Saber quem escreve (E-E-A-T, `ProfilePage` + `Person`) | Conhecer o método, ler a amostra ou comprar |
| `/sobre/` | Avaliar se o conteúdo é confiável (política editorial) | Seguir para os guias ou o livro |

Desde dezembro de 2026, os guias gerados por `scripts/build_guides.py` a partir
de `content/guias/` respondem às buscas com demanda comprovada no plano
[`seo-pesquisa/2026-12-05-plano.md`](seo-pesquisa/2026-12-05-plano.md): limpar o
nome, quanto tempo o nome fica sujo, golpe do limpa nome, Desenrola 2026, o que
o nome sujo impede, Registrato, score baixo, sair das dívidas ganhando pouco,
dívida de cartão, superendividamento, planilha de dívidas e dívida com agiota.
Cada um é um guia distinto, listado em `/guias/`.

Veja a [matriz de buscas de 10/12](seo-pesquisa/2026-12-10-ubersuggest.md) para
conferir os termos do Ubersuggest e seus destinos. Um mesmo guia pode responder
a várias formas de fazer a mesma pergunta. As métricas são estimativas de procura,
não uma lista exaustiva nem uma confirmação de indexação.

O sitemap contém as URLs canônicas acima e todos os guias gerados. A página de erro retorna
HTTP 404, tem `noindex` e fica fora do sitemap. O quiz, o caderno e a lista de
espera são partes da home, não URLs canônicas separadas. Os guias são HTML
estático com referências às fontes e não pedem cadastro.

## Verificar a publicação e o índice

1. Confirme o resultado do workflow e o readback do manifesto. O
   `scripts/validate_site.py` confere links, CTAs, canonicals e sitemap antes
   da publicação. Em produção, confira HTTP 200, meta robots e cabeçalho
   `X-Robots-Tag` de todas as URLs do sitemap. Rode a categoria SEO do Lighthouse
   sobre o mesmo conjunto de URLs, sem incluir a página de erro. A nota técnica
   não comprova indexação nem posição no Google.
2. No [Search Console](https://search.google.com/search-console), use a
   propriedade do prefixo HTTPS com `www` ou a propriedade verificada do
   domínio. Envie `sitemap.xml` e confirme a leitura. A meta tag de verificação
   da home é pública e deve permanecer para manter a verificação.
3. Na Inspeção de URL, registre para cada canonical o estado no índice, a
   canonical escolhida pelo Google e o último rastreamento, se disponíveis.
   O teste ao vivo confirma elegibilidade naquele momento. Um pedido de
   indexação coloca a URL na fila. Nenhum dos dois comprova que entrou no índice.
   Use também o relatório de páginas filtrado pelo sitemap. Para exclusões,
   registre o motivo e confronte a publicação antes de pedir novo rastreamento.
4. Avise o [IndexNow](https://www.indexnow.org/documentation) (Bing, Yandex e
   outros; o Google não usa) só das URLs criadas, alteradas de forma relevante
   ou removidas na versão: `python scripts/indexnow_submit.py URL...` ou
   `--since AAAA-MM-DD` para as URLs do sitemap com `lastmod` a partir da data.
   A chave é pública por definição, fica em `deploy/ci_receive.py`
   (`INDEXNOW_KEY`) e é servida na raiz em `/<chave>.txt`. Não reenvie o
   sitemap inteiro sem mudança.

Referências: [requisitos do Google](https://developers.google.com/search/docs/essentials/technical),
[sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)
e [Inspeção de URL](https://support.google.com/webmasters/answer/9012289).

Em 9 de novembro de 2026, o sitemap estava processado, com cinco páginas
encontradas. A Inspeção de URL confirmou duas no índice:

| URL canônica | Estado observado no Search Console |
| --- | --- |
| `/` | Detectada, mas não indexada no momento |
| `/guias/` | Detectada, mas não indexada no momento |
| `/guias/organizar-dividas/` | Indexada |
| `/guias/negociar-dividas/` | Detectada, mas não indexada no momento |
| `/guias/acordo-cabe-no-orcamento/` | Indexada |

Em 7 de dezembro de 2026, depois da publicação da página do autor e da política
editorial, a Inspeção de URL mostrou:

| URL canônica | Estado observado no Search Console |
| --- | --- |
| `/` | Indexada |
| `/autor/kaoru-sasaki/` | O Google não reconhece o URL (ainda não descoberta) |
| `/sobre/` | O Google não reconhece o URL (ainda não descoberta) |

O pedido de indexação das três foi recusado com "A cota foi excedida": a cota
diária da propriedade já estava gasta. Repita no dia seguinte.

Esta é uma leitura do índice das URLs. Ela não confirma que o Google já
rastreou a versão mais recente nem mede tráfego ou vendas.

## Medir e melhorar

Compare impressões, cliques e CTR por página e consulta no Search Console
quando houver dados. Priorize primeiro guias descobertos mas excluídos e, depois,
páginas com impressões suficientes e poucos cliques para a intenção observada.
Atualize exemplos e fontes com base nas dúvidas reais; não publique variações
redundantes do mesmo artigo para aumentar o número de páginas.

Desde 7 de dezembro de 2026, a home liga direto os oito guias de maior demanda
("Dúvidas mais buscadas"), o `author` dos guias aponta para a página do autor e
cada guia gerado tem uma oferta curta depois da segunda seção (`s2=meio_guia`) e
um link para enviar o guia pelo WhatsApp. Compare `meio_guia` com `pos_leitura`
e `menu` por guia para decidir se a oferta do meio fica.

Na Kiwify, filtre vendas por `src=site_recomeco`, `s1` (página), `s2`
(posição do CTA) e `s3=conversao_v2` (versão da oferta). Os links usam parâmetros estáticos e não encaminham
informações do visitante, respostas do quiz ou valores das ferramentas.
O checkout confirma o valor final e os meios de pagamento. As vendas atribuídas por esses campos
não medem sozinhas CTR nem taxa de conversão do site. Antes de testar versões,
defina o denominador e a janela de observação.

Antes de mudar preço ou meios de pagamento, confira o [checkout](https://pay.kiwify.com.br/74LIJVA?region=br)
no navegador. Atualize o valor à vista na abertura, no bloco `#oferta` e no FAQ da home
na mesma publicação. Parcelamento com acréscimo não deve ser anunciado como preço à vista.
No exercício, todas as rotas comerciais usam o mesmo código `quiz_resultado`.
As escolhas são locais e a rota de apoio urgente não apresenta compra.

## Pedido de indexação em 8 de dezembro de 2026

Inspeção feita na propriedade `https://www.alphamercurymentory.com.br/` do Search Console
(não há propriedade de domínio para este site na conta).

| URL | Estado | Pedido |
| --- | --- | --- |
| `/autor/kaoru-sasaki/` | Não está no Google; o Google não reconhece o URL (sem sitemap nem página de referência detectados) | Recusado: "A cota foi excedida" |
| `/sobre/` | Não está no Google; o Google não reconhece o URL | Não pedido, por causa da cota |
| `/` | Está no Google (indexada) | Não pedido, por causa da cota |

Repita o pedido das duas primeiras URLs quando a cota diária voltar. A inspeção
dizer que nenhum sitemap faz referência a elas pode indicar que o sitemap ainda
não foi relido ou que elas não estão nele; vale conferir.

## Rodada Ubersuggest em 8 de dezembro de 2026

Volume e dificuldade das palavras, pelo Ubersuggest (Brasil, português), em
[`seo-pesquisa/2026-12-08-ubersuggest.md`](seo-pesquisa/2026-12-08-ubersuggest.md).
Guias novos: `/guias/divida-caducada/`, `/guias/financiar-carro-com-nome-sujo/`,
`/guias/consorcio-com-nome-sujo/`, `/guias/abrir-mei-com-nome-sujo/` e
`/guias/move-brasil-nome-sujo/`. Guias reescritos: `superendividamento` (decisão
do STF de abril de 2026) e `score-baixo` (foco em "como aumentar o score").
Guias retocados: `limpar-o-nome`, `desenrola-2026`, `nome-sujo-o-que-impede` e
`quanto-tempo-o-nome-fica-sujo`. Este último ficou só com os prazos, e a dúvida
"pode ser cobrada / vale a pena pagar" foi para `divida-caducada`, para as duas
páginas não disputarem a mesma consulta. A home lista os novos temas em
"Dúvidas mais buscadas".

### Indexação da rodada em 9 de dezembro de 2026

Publicação em produção em 8/12 (CI `48074895162`). As 13 URLs alteradas
respondem 200, com canonical próprio e sem `noindex`. IndexNow aceitou 12 URLs
(HTTP 200). No Search Console (propriedade de prefixo), o sitemap foi reenviado
em 9/12 e processado com 91 páginas (a leitura anterior, de 6/12, tinha 84).

| URL | Estado na Inspeção de URL |
| --- | --- |
| `/guias/consorcio-com-nome-sujo/` | Indexada. Rastreada em 8/12 às 16:15, descoberta por link interno |
| `/guias/move-brasil-nome-sujo/` | Indexada |
| `/guias/financiar-carro-com-nome-sujo/` | Indexada |
| `/guias/divida-caducada/` | Não está no Google; o Google não reconhece o URL |
| `/guias/abrir-mei-com-nome-sujo/` | Não está no Google; o Google não reconhece o URL |
| `/guias/superendividamento/` | Indexada, mas na versão antiga (último rastreamento em 5/12) |
| `/guias/score-baixo/` | Indexada (versão a confirmar) |
| `/guias/limpar-o-nome/` | Indexada (versão a confirmar) |
| `/guias/desenrola-2026/` | Indexada (versão a confirmar) |

O pedido de indexação foi recusado com "A cota foi excedida". Quando a cota
voltar, peça nesta ordem: `divida-caducada`, `abrir-mei-com-nome-sujo`,
`superendividamento`, `score-baixo`, `limpar-o-nome` e `desenrola-2026`.
