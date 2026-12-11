# Caderno editorial · RECOMEÇO

Esta direção usa a capa original, a plantinha, Newsreader e Manrope como elementos de identidade. A composição se apoia em uma régua editorial, em superfícies de papel e na distinção entre leitura, ferramenta e compra. O conteúdo público continua no site estático; estas notas não fazem parte do pacote servido pela Netcup.

## Sistema de composição

| Papel | Contrato |
| --- | --- |
| Grade externa | Largura máxima de 1.180 px. `--gutter` vai de 16 a 52 px. Cabeçalhos, abertura, notas e rodapés partem desses eixos. |
| Grade editorial dividida | `--split` e `--editorial-gap` dividem abertura, nota, visão do livro e outros pares. Empilha quando as duas colunas deixam de ter espaço útil. O arquivo de capítulos tem sua própria coluna de marcador, que passa para cima em telas intermediárias. |
| Coluna de leitura | `--measure`: 66 caracteres de referência. O artigo usa um único eixo para abertura, corpo, ferramenta, compra, fontes e relacionados. |
| Ritmo | `--space-1` a `--space-6`: 8, 12, 16, 24, 40 e 68 px na base de 16 px. Abertura usa espaço fluido entre composições; leitura usa `--space-5`; transições e rodapés usam `--space-3`/`--space-4`; os marcos de descoberta e suporte usam `--space-6`. Densidade da aplicação é independente da prosa. |
| Coleções | **Cards separados**: guias (home e índice) e etapas, com espaço visível entre itens. **Placa contínua**: método e FAQ, com divisão por régua dentro da mesma superfície. |
| Tipos | Newsreader 500 em displays: `--title-page`, `--title-section`, `--title-card`. Manrope 400 para ler, 650 para orientação e 700 para ações e ênfase. Capítulo usa serif 500; dúvida de suporte usa sans 700. Byline, preço, legenda e nota têm papel distinto do lead. |
| Superfícies | `--paper-bright` para leitura e controles, `--paper` como base, `--surface-tint` para decisão e prática, `--paper-deep` para destacar exemplos e o método. `--hero-wash` é a transição compartilhada da abertura. Floresta é ação e encerramento; dourado é régua e acento textual. |
| Réguas | `--line-subtle` em agrupamentos de leitura; `--line` em separadores, células e molduras; `--line-emphasis` em citações e exemplos. `--line-control` tem contraste de interface, reservado a limites acionáveis e foco assistido. |
| Geometria | `--radius` para cartões, papel e diálogos; `--radius-control` para botões e campos; `--radius-pill` para badges. Círculos indicam forma funcional (rádio, estado pendente e progresso). A oferta tem uma borda externa e uma régua interna. |
| Marca e edição | Um único SVG para a plantinha, tamanho principal 34×41 e redução proporcional; a versão embutida no cabeçalho usa a mesma arte gerada. Capa e miniatura são recortes proporcionais da arte oficial. O colofão identifica o autor e a primeira edição digital. |
| Destinos | Compra: `<a>` Kiwify, nome contextual e alvo de pelo menos 44 px. Ação local: link para uma seção ou botão para abrir uma interface. Passo gratuito: guia, trecho ou ferramenta. Os links de compra conservam a atribuição e o `referrerpolicy`. |
| Controles | Disclosure usa `<details>` e `<summary>`, texto de estado e +/− decorativo. Menu móvel usa `aria-expanded` e chevron; filtros usam `aria-pressed`; ferramentas usam tabs de desktop e select nativo em tela estreita. O foco usa `--focus` e `--focus-inverse`, com cores do sistema em alto contraste. |
| Diálogos | `<dialog>` nativo com cabeçalho persistente, fechar com texto e alvo de 44 px, conteúdo rolável e ações no fim. Leitura foca o título; edição foca o primeiro campo. No Escape, fechar devolve foco ao controle de origem; destino interno recebe foco quando a ação navega. O exercício só abre por solicitação. |
| Estado | Seleção, concluído e pendente têm texto ou forma além da cor. Callouts são neutros, aviso, sucesso e roteiro. A faixa de salvamento do caderno fica visível, e erros de envio conservam os valores já digitados. A abertura e a troca de etapas são instantâneas; o aviso breve transita apenas opacidade e posição. `prefers-reduced-motion` desativa rolagem suave e transições. |

## Abertura da home

A abertura apresenta o problema, a compra e o trecho antes da imagem na ordem de leitura. Usa papel liso e a capa oficial frontal, com a legenda da edição digital. A capa é otimizada a partir de `design/3d/capa.webp` e embutida por `scripts/embed-brand.cjs`, sem moldura de aparelho, objetos decorativos ou movimento na abertura. O preço e a amostra devem estar legíveis já na primeira tela de 320×568 px.

## Objetos 3D (2026-12-10)

O three.js roda só na nossa máquina: `design/3d/scenes.js`, renderizado por `LIB_3D=<pasta com three> npm run 3d`. O visitante recebe imagens prontas, embutidas no HTML por `scripts/embed-3d.cjs` (dentro de `npm run brand`). Nenhum JavaScript novo, nenhuma mudança na CSP nem no receptor do deploy.

- **Onde:** cartão das ferramentas, as três partes do livro (broto, muda e planta) e a miniatura do livro na oferta da home e dos guias.
- **Orçamento: perda zero (decisão do dono).** Nenhuma página pode pesar mais, comprimida, do que pesava antes. Para caber, o ícone `apple-touch-icon` saiu do HTML da home e virou arquivo, e as imagens decorativas são AVIF (em navegador antigo elas somem sem marca). Capa e miniatura são WebP.
- **Movimento:** as imagens 3D em uso são estáticas. A sombra do chão é um gradiente em CSS.
- **Armadilha medida:** encolher demais a imagem da abertura atrasa o primeiro texto, porque o navegador deixa de pintar enquanto espera por ela. Meça FCP e LCP contra a versão publicada antes de trocar.
- **Cena nova na home:** `.o3d` fica acima do link que cobre o cartão das ferramentas, por isso `.tools-promo-art` tem `pointer-events: none`.

## Verificação em diferentes larguras

| Largura | O que deve permanecer utilizável |
| --- | --- |
| 320 px | Marca, compra e menu lado a lado. Preço e ação de compra na primeira tela. Cards e oferta em uma coluna. Select do caderno, opções de exercício com descrição, fechamento persistente e comparação com rolagem local. |
| 768 px | Cabeçalho compacto e duas colunas de guias com largura útil mínima de 280 px. Marcador de parte em cima dos capítulos. A oferta divide as colunas só se o CTA tiver espaço útil. |
| 1.440 px | Navegação completa, capa em coluna independente e colunas editoriais alinhadas pela régua de 1.180 px. Texto corrido no eixo de 66ch. |

Pontos de mudança: até 380 px, redução do wordmark; até 680 px, empilhamento, seletor de ferramentas e linhas de tabela rotuladas; a partir de 720 px, divisão da oferta da home; a partir de 980 px, navegação completa e grade editorial dividida. Os cards ajustam colunas por largura mínima, não por dispositivo. O orçamento ganha coluna única abaixo de 1.200 px para acomodar a tabela. As âncoras da home usam `--header-h` e `--anchor-gap`, com 24 px de respiro.

## Checklist privado de revisão

| Estado | Onde conferir e resultado esperado |
| --- | --- |
| Normal | Botões de compra e de ação, capa, nota de preço, navegação e próxima leitura. Verificar os destinos sem completar compras. |
| Foco | Skip link, menu, cards, capítulos, diálogos, checkbox, importação e tabelas com rolagem. O foco deve ser visível e ficar fora do cabeçalho. |
| Hover | Links e botões mostram mudança perceptível e não se deslocam. Em touch, a ação permanece clara sem hover. |
| Ativo | Menu, filtro, tabs, select e navegação do caderno têm estado textual/semântico coerente. |
| Desabilitado | Desfazer importação sem backup e envio em andamento não aceitam nova ação. |
| Carregando | Envio da lista mostra texto, evita duplicata e restaura os controles. Usar somente fixture local. |
| Erro | Cadastro preserva os dados; erro de edição permanece junto ao formulário; falha de armazenamento fica visível no caderno. |
| Sucesso | Cadastro confirma o envio; edição, backup e remoção dão retorno identificável; nenhuma compra é exigida. |
| Preferências | Medir layout em 320–1.440 px, testar teclado, modo com movimento reduzido, contraste forçado e sem JavaScript. Rodar axe como complemento a esses testes. |

Execute `npm run test:design` (Chrome instalado; `RECOMECO_CHROME` pode indicar o executável) e `python scripts/validate_site.py`. A suíte usa uma origem de loopback e fixtures da lista. O resultado automatizado não equivale a certificação WCAG nem a teste com todos os leitores de tela.

## Referências avaliadas no GitHub

| Referência | Aplicação nesta rodada |
| --- | --- |
| [Vercel Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/AGENTS.md) | Hierarquia de ações, foco, alvos, navegação por âncora e retornos de formulário. |
| [Impeccable: typeset](https://github.com/pbakaus/impeccable/blob/613fbf88e0ef08709eaf238653285f430250c0ea/.cursor/skills/impeccable/reference/typeset.md) | Escala por papel, medida de leitura, entrelinha e hierarquia responsiva. Referência editorial; o executável não integra o build. |
| [W3C ARIA APG](https://github.com/w3c/aria-practices/tree/0f765e4dc33e966026114ac12a8380db1de3b787) e [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Semântica de diálogo, tabs, estados de disclosure, teclado, contraste e reflow. |
| [Deque axe-core](https://github.com/dequelabs/axe-core/tree/c50bf8e8933eba8cdb7a0d8e744a6c0ec691cdd6) | Ferramenta local e de CI, versão exata no lockfile. Não carrega código no site. |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/4f2dbb67e64969a9a30ab00742f2d55d66ddec2b), [Anthropic Frontend Design](https://github.com/anthropics/skills/tree/2c5958ecac7cee2b583967a2c4981d0f4a75c579/skills/frontend-design) | Avaliadas para repertório e risco de padronização. Nenhum catálogo, biblioteca visual ou template foi incorporado. |

A [lista inicial](banca-inicial.json) foi congelada antes das edições. Cada cadeira da banca é uma perspectiva de análise inspirada em trabalho público. Nenhum dos profissionais participou, aprovou ou endossou o site.
