# Auditoria de conversão, retenção e SEO · 30/11/2026

Público-alvo considerado: mulher com pouca escolaridade e renda baixa, muitas
vezes 100% variável (diarista, vendedora, autônoma), que acessa pelo celular
com plano de dados pré-pago, não costuma ter cartão de crédito e desconfia de golpe
de "limpa nome".

Legenda: ✅ corrigido nesta publicação · ⚠️ precisa de ação fora do repositório
(Kiwify, servidor, backend ou conteúdo que só o autor pode fornecer).

## 1. Tempo de carregamento (afeta a permanência e o SEO)

| # | Fator | Situação |
| --- | --- | --- |
| 1.1 | A home tinha 524 KB (262 KB comprimidos). Quase 200 KB eram a capa em base64 com 800×1200 px, exibida no máximo com 390 px de largura. Em 3G pré-pago, isso custava vários segundos e consumia o pacote de dados da visitante. | ✅ Capa recomprimida para 640×960 (53 KB). Home caiu para ~396 KB e a transferência comprimida caiu cerca de 130 KB. |
| 1.2 | `guias.css` (63 KB, carregado por todas as páginas e com bloqueio de renderização) é servido **sem gzip**. O Nginx só comprime `text/html`. | ✅ `gzip_types` no bloco do site, no template confiável e na config ativa. `guias.css` caiu de 63 KB para 41 KB transferidos. |
| 1.3 | Nenhum ativo tem `Cache-Control`/`expires`: CSS, fontes e imagens são revalidados a cada visita. | ✅ `expires 7d` para CSS, SVG, ICO, PNG e JPG. O `expires` não usa `add_header`, então os cabeçalhos de segurança continuam valendo. |
| 1.4 | Home com 84 KB de CSS e 150 KB de JS inline, quase tudo do caderno, que fica fechado. | ⚠️ Separar o caderno em página própria exige mudar a lista de arquivos do receptor. Fica para uma rodada com revisão operacional. |

## 2. Linguagem e mensagem (afeta a conversão)

| # | Fator | Situação |
| --- | --- | --- |
| 2.1 | O site não usava as palavras da cliente. A capa diz "sair do Serasa", "tirar o seu nome" e "mesmo ganhando pouco", mas o site falava em "organizar antes de aceitar um acordo". | ✅ Novo H1: "Organize as dívidas e limpe o nome, mesmo ganhando pouco." Lead em frases curtas e com "para ler no celular". |
| 2.2 | Logo depois da abertura, a faixa repetia "não prometem desconto, prazo de quitação ou retirada de cadastro". Um muro de "não" justamente sobre o que ela procura. | ✅ "Sem fórmula mágica": o livro ensina o passo a passo, e desconto, prazo e saída do nome dependem do credor. A honestidade continua, sem afastar a cliente. |
| 2.3 | O FAQ "O projeto promete limpar meu nome?" respondia só "Não." | ✅ Virou "O livro ajuda a limpar meu nome?", com resposta útil e verdadeira: Súmula 548 do STJ (5 dias úteis após a quitação) e o que perguntar em acordo parcelado. |
| 2.4 | Jargão: "renda líquida mensal recorrente", "despesas essenciais e ajustáveis após cortes possíveis", "checkout da Kiwify", "edição digital", "à vista". | ✅ Rótulos do diagnóstico e botões reescritos em linguagem do dia a dia. O caderno (provisão, reconciliação etc.) já tinha glossário e ficou como está. |
| 2.5 | Renda variável quase não aparecia. Para quem ganha por diária ou comissão, "renda recorrente" exclui a leitora. | ✅ Na lista de dores, no rótulo do diagnóstico ("se muda todo mês, use um mês fraco") e no FAQ 3. |
| 2.6 | "Nome sujo" não aparecia na lista de situações. | ✅ Incluído. |

## 3. Medo do pagamento e da compra (afeta a conversão)

| # | Fator | Situação |
| --- | --- | --- |
| 3.1 | A abertura dizia "à vista · Edição digital · Kiwify". Quem não tem cartão não sabia que podia pagar no Pix. | ✅ "R$ 29,90 no Pix, boleto ou cartão". O FAQ 1 agora pergunta "Precisa de cartão?". |
| 3.2 | O bloco de compra dos guias não mostrava o preço. | ✅ "Livro digital · R$ 29,90 no Pix, boleto ou cartão" nos 4 guias. |
| 3.3 | O texto não explicava quando chega o acesso. | ✅ "No Pix, a aprovação costuma ser na hora; no boleto, pode levar até 3 dias úteis." |
| 3.4 | **O checkout Kiwify abre com Cartão selecionado e mostra "6x de R$ 5,61"**, não R$ 29,90 no Pix. A cliente vê um número diferente do anunciado e um meio de pagamento que talvez não tenha. | ⚠️ Na Kiwify, deixar o Pix como meio padrão e, se possível, desativar o parcelamento (o produto custa R$ 29,90). |
| 3.5 | O checkout pede nome, e-mail, confirmação de e-mail, CPF e telefone: muitos campos no celular. | ⚠️ Na Kiwify, remover telefone e confirmação de e-mail se a plataforma permitir. |
| 3.6 | Nenhuma garantia ou reembolso aparece no site nem no checkout. Para quem já caiu em golpe, isso pesa muito. | ⚠️ Confirmar o prazo de garantia configurado na Kiwify (o mínimo da plataforma e o art. 49 do CDC preveem 7 dias). Depois de confirmado, anunciar ao lado do preço. Não foi publicado sem confirmação. |
| 3.7 | Não há depoimento, número de leitoras nem foto do autor. Também não há canal de dúvida por WhatsApp, só Instagram. | ⚠️ Precisa de material real do autor. Não invente depoimentos. Um link de WhatsApp para dúvidas tende a converter melhor que o Instagram para este público. |
| 3.8 | O domínio `alphamercurymentory.com.br`, em inglês, é difícil de ler, digitar e confiar, e não tem relação com o livro. | ⚠️ Avaliar domínio em português (ex.: `livrorecomeco.com.br`) com redirecionamento 301. |
| 3.9 | O autor é homem, engenheiro e veio da indústria aeronáutica. A identificação com a leitora vem pelas histórias, não pela biografia. | ⚠️ Conteúdo: incluir no livro e no site exemplos de mulheres com renda variável (fictícios e declarados como tal). |

## 4. Lista de espera da mentoria

| # | Fator | Situação |
| --- | --- | --- |
| 4.1 | Título abstrato ("Da leitura para a prática.") e texto vago ("detalhes ainda serão definidos"). | ✅ "Quer ajuda de perto para sair das dívidas?" Agora diz o que é (encontros online com acompanhamento) e que entrar não custa nada. |
| 4.2 | O campo WhatsApp não tinha exemplo. Sem DDD, o erro só aparecia depois do envio. | ✅ Placeholder e dica "Com DDD. Exemplo: (11) 91234-5678." |
| 4.3 | **E-mail obrigatório.** Boa parte do público usa só WhatsApp e não lembra do e-mail. | ⚠️ Exige mudar o backend (coluna `email_normalized NOT NULL`) e a versão do consentimento. Deploy manual. |
| 4.4 | O texto de consentimento é longo e jurídico. | ⚠️ Está versionado (`consent-2026-10-25-v1`) e o backend confere a versão. Simplificar exige nova versão e deploy do backend. |
| 4.5 | A lista fica no fim de uma página muito longa, depois dos guias. | Mantido: mudar a ordem das seções seria mudar a composição do design. O menu já leva direto à lista. |

## 5. Usabilidade do caderno

| # | Fator | Situação |
| --- | --- | --- |
| 5.1 | **Bug:** digitar "1.850" (separador de milhar brasileiro) num campo de valor gravava R$ 1,85. Diagnóstico e ferramentas davam resultado absurdo e a visitante desistia. | ✅ Os valores com ponto de milhar são normalizados ao sair do campo e no envio, e a dica do formulário pede "só números, sem ponto". Teste: "1.850" passa a ser 1850 e "1850,50" segue como 1850,50. |
| 5.2 | Página com muitas escolhas concorrentes (comprar, trecho, exercício, guias, caderno, mentoria). Isso aumenta a carga para quem lê com dificuldade. | Mantido por ora: a hierarquia faz parte do design system. Recomenda-se testar uma versão com menos links secundários na abertura. |

## 6. SEO

| # | Fator | Situação |
| --- | --- | --- |
| 6.1 | A home estava "Detectada, mas não indexada" e o título "RECOMEÇO: livro para organizar e negociar dívidas \| Kaoru Sasaki" usava o nome do autor, que ninguém busca. | ✅ "Como sair das dívidas e limpar o nome ganhando pouco \| Livro RECOMEÇO", com descrição que traz o preço e "renda que muda". Página mais leve (1.1). |
| 6.2 | O microdado `Book` não tinha `Offer`, então o preço não aparecia como dado estruturado. | ✅ `Offer` com price 29.90 BRL e disponibilidade. Não se usou JSON-LD, porque o receptor exige exatamente 3 scripts e a CSP proíbe scripts nos guias. |
| 6.3 | Os artigos não tinham `datePublished`, `dateModified` nem `image`. | ✅ Adicionados nos 3 guias. |
| 6.4 | O sitemap não tinha `lastmod`. | ✅ Adicionado. |
| 6.5 | Os títulos dos guias não usavam "nome sujo", "limpar o nome" nem "renda variável". | ✅ Guia de organização: "ganhando pouco ou com renda variável". Guia de negociação: "e limpar o nome", com a nova seção "4. Quando o nome sai do cadastro" (Súmula 548, onde consultar, Procon e Consumidor.gov.br). |
| 6.6 | Só 5 URLs e pouca autoridade de domínio. | ⚠️ Novos guias para buscas reais do público: "como limpar o nome ganhando pouco", "dívida caduca em 5 anos?", "Desenrola", "acordo pelo Serasa Limpa Nome é seguro?", "como organizar contas com renda de diária". Cada guia novo exige ampliar a lista de arquivos do receptor. |
| 6.7 | Não há medição: nenhum analytics, e a CSP limita `connect-src` a `'self'`. Sem isso não dá para medir o tempo no site nem a conversão. | ⚠️ Search Console (já verificado) e as vendas por `s2` na Kiwify são as únicas fontes. Avaliar um analytics próprio e sem cookies no mesmo domínio. |

## Depois da publicação

1. No Search Console, reenviar o sitemap e pedir inspeção da home e de `/guias/negociar-dividas/`.
2. Na Kiwify, ajustar os itens 3.4 a 3.6.
3. Itens 1.2 e 1.3 aplicados em 29/11/2026. Os backups com sufixo `.bak-20261129-231442` estão em `/etc/recomeco-deploy/` (template) e em `/root/` (config ativa).
