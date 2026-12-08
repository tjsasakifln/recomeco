# Rodada Ubersuggest · 08/12/2026

Fonte: Ubersuggest (MCP), Brasil (`locId` 2076), português. Volume é a média
mensal estimada de buscas no Google. SD (dificuldade de SEO) vai de 0 a 100. O
domínio ainda não aparece na base do Ubersuggest (`domain_overview` vazio): não
há posições nem tráfego orgânico medidos. Por isso, damos prioridade às palavras
com SD até cerca de 35, ao alcance de um domínio novo.

Esta rodada completa o plano de [05/12](2026-12-05-plano.md), que foi feito sem
volume nem dificuldade (`pesquisa_parcial: true`).

## O que os números mudaram no plano

| Achado | Dado | Decisão |
| --- | --- | --- |
| "quanto tempo o nome fica sujo" tem pouca busca | 320/mês | A página fica como está. O interesse está em **dívida caducada** (página nova) |
| Caducar e prescrever é um cluster grande e fácil | "dívidas com mais de 5 anos podem ser cobradas" 2.400 (SD 23), "caducar dívida" 1.600 (SD 30), "vale a pena pagar dívida caducada" 1.600 (SD 27), "dívidas caducam" 1.600 (SD 22), "dívida cartão de crédito caduca" 1.300 (SD 20), "dívida prescrita" e variações cerca de 2.000 (SD 21 a 27) | Novo guia `/guias/divida-caducada/` |
| Superendividamento é o maior volume fácil do nicho | "superendividamento" 49.500 (SD 24), "lei do superendividamento" 18.100 e 14.800 (SD 26 a 33), "ação de superendividamento" 1.300 (SD 20), "lei superendividamento idoso" 1.300 (SD 18) | Reescrever o guia de 600 palavras como página pilar. Atualizar com a decisão do STF de abril de 2026 |
| Score tem muita busca com SD baixo | "como aumentar o score" 22.200 (SD 31), "aumentar score" 6.600 (SD 14), "o que é score" 5.400 (SD 26), "como aumentar score do serasa" 5.400 (SD 40) | Reescrever `score-baixo` com foco em "como aumentar o score" |
| "Move Brasil nome sujo" é uma dúvida nova, do público-alvo | 5.400 (SD 29), "fui aprovado no move brasil mas tenho nome sujo" 880, "move brasil para negativados" 480 | Novo guia `/guias/move-brasil-nome-sujo/` (motoristas e entregadores de app, renda variável) |
| Comprar ou financiar veículo com nome sujo | "comprar carro com nome sujo" 1.300 (SD 20), "financiar carro com nome sujo" 1.300 (SD 21), "financiar carro sem entrada com nome sujo" 1.000, "comprar moto com nome sujo" 590 e outras, mais de 8 mil no total, SD 17 a 26 | Novo guia `/guias/financiar-carro-com-nome-sujo/` |
| Consórcio com nome sujo | "quem tem nome sujo pode fazer consórcio" 880 (SD 16), "pode fazer consórcio com nome sujo" 590, "fui contemplado no consórcio mas tenho nome sujo" 390 (SD 17) | Novo guia `/guias/consorcio-com-nome-sujo/` |
| MEI e CNPJ com nome sujo | "quem tem nome sujo pode abrir mei" 880 (SD 23), "posso abrir mei com nome sujo" 880, "pode abrir cnpj com nome sujo" 390 e outras, cerca de 3.500 no total | Novo guia `/guias/abrir-mei-com-nome-sujo/`. A seção do hub "o que o nome sujo impede" passa a resumir e a apontar para ele |
| Limpar o nome: o volume está em "no Serasa" | "serasa como limpar nome" 673.000 (SD 36), "limpar nome" 40.500 (SD 29), "limpar nome serasa" 18.100 (SD 34), "como limpar nome sem pagar a dívida" 590 (SD 23), "como limpar nome no banco central" 720 (SD 24) | Reescrever título, H1 e seções de `limpar-o-nome` para "como limpar o nome no Serasa", com seções "sem pagar" e "no Banco Central" |
| Desenrola: volume alto, cronograma mudou | "desenrola" 49.500 (SD 21), "desenrola 3.0" 27.100 (SD 44), "como funciona o desenrola brasil" 22.200 (SD 47), "como usar o desenrola brasil" 6.600 (SD 20) | Atualizar `desenrola-2026` com o estado de dezembro e os H2 na língua dessas buscas |
| Nome sujo impede passaporte | "quem tem nome sujo pode tirar passaporte" 880, "pode tirar passaporte com nome sujo" 480 (SD 5), mais 3 variações | Fica no hub `nome-sujo-o-que-impede`, com H2 próprio. A resposta é curta e não justifica uma página |

## Fora desta rodada

- Termos de navegação de marca ("serasa limpa nome" 673.000, "score serasa"
  1.000.000, "desenrola gov.br"): quem busca quer o site oficial, e não vamos
  disputar.
- "Empréstimo para nome sujo" (8.100, SD 52 a 62) e "cartão para nome sujo"
  (SD 40 a 53): concorrência alta e intenção comercial. Já existem guias.
- "Desenrola Fies" (22.200, SD 54) e "Desenrola MEI" (9.900, SD 40): candidatos
  à próxima rodada, quando houver regras do Desenrola 3.0 para estudantes e MEI.
- Orações e salmos para pagar dívidas (2.900): fora da voz do autor (plano de
  05/12).

## SERP de referência

"superendividamento" (coleta do Ubersuggest em 10/11/2026): AI Overview,
epd.edu.br (DA 45), bcb.gov.br, Facebook, spcbrasil.com.br. Um blog de escola de
direito com DA 45 está em 1º lugar, o que indica espaço para uma página prática
e atualizada.

## Medir

Daqui a 30 e 60 dias, compare no Search Console as impressões das consultas
acima por página. Registre em `analise-AAAA-MM-DD.md`.
