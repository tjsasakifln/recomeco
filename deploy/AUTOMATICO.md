# Deploy automático do frontend

O deploy automático publica somente o site estático do RECOMEÇO. O backend da
lista de espera é validado no CI, mas sua instalação, mudanças de código,
migrações e unit do systemd permanecem controladas manualmente.

## Fluxo

Em pull requests, o workflow roda validação estrutural, sintaxe JavaScript,
reconstrução determinística da marca, testes do backend e testes do receptor.
Um push em `main` passa pelas mesmas etapas e, se todas forem aprovadas, entra
no ambiente `production`. `workflow_dispatch` permite repetir uma publicação a
partir de `main`. A concorrência é serializada, portanto dois deploys não trocam
o release ao mesmo tempo.

O pacote enviado por SSH contém somente os arquivos abaixo e um manifesto:

* `index.html`
* `robots.txt`
* `sitemap.xml`
* `logo-plantinha.svg`
* `favicon.svg`
* `favicon.ico`
* `apple-touch-icon.png`
* `guias/index.html`
* `guias/organizar-dividas/index.html`
* `guias/negociar-dividas/index.html`
* `guias/acordo-cabe-no-orcamento/index.html`
* `404.html`
* `guias.css`
* `social-recomeco.jpg`
* páginas extras `guias/<slug>/index.html`, `autor/[<slug>/]index.html` e
  `sobre/[<slug>/]index.html`, descobertas pelo `build_ci_bundle.py`
* `release.json`

As páginas extras são aceitas por padrão, sem mudar o receptor a cada guia
novo: slug só com letras minúsculas, números e hífens simples (até 80
caracteres), no máximo 300 páginas, 128 KiB cada, pacote de até 12 MiB. Os
guias fixos continuam obrigatórios. O readback HTTPS lê cada página extra pela
URL canônica e confere o redirecionamento do alias `index.html`.

O receptor root é instalado fora do checkout em
`/usr/local/sbin/recomeco-ci-receive`, com template Nginx confiável em
`/etc/recomeco-deploy/nginx.template`. A chave de deploy recebe um comando
forçado sem argumentos, sem terminal, SFTP ou encaminhamento. O receptor não
executa scripts, Python, unit systemd ou configuração recebidos no pacote.

## Configuração do ambiente

No GitHub, o ambiente `production` deve permitir somente a branch `main` e
conter:

* segredo `NETCUP_SSH_KEY`, com a chave privada dedicada;
* variável `NETCUP_HOST`;
* variável `NETCUP_PORT`;
* variável `NETCUP_USER`;
* variável `NETCUP_KNOWN_HOSTS`, com a chave de host verificada.

A chave privada não entra no repositório, nos artefatos ou no log. Os dados
de conexão ficam nas variáveis do ambiente. O workflow usa `StrictHostKeyChecking` e o arquivo fixado de hosts. Não busca a chave do
servidor durante a execução.

## Validação, readback e rollback

Antes da troca, o receptor valida a identidade da execução, os hashes, limites
do pacote, o link `current`, Nginx, o serviço da lista e o health check local.
Depois da troca atômica, recarrega Nginx e relê todos os arquivos do manifesto
por HTTPS. Os guias são lidos pelas URLs canônicas, os aliases `index.html`
são conferidos e a página de erro é verificada por uma rota inexistente com
status HTTP 404.
Também verifica os três hashes de script exatos da CSP, HSTS, cabeçalhos, os três
redirecionamentos canônicos, a guarda de método e a rejeição de origem inválida.

Qualquer falha posterior aciona rollback apenas quando o link e a configuração
do RECOMEÇO ainda correspondem a esta execução. O release anterior e a
configuração anterior são relidos depois da restauração. Configuração de outro
site nunca é restaurada. Se houver alteração concorrente, o receptor preserva o
estado para inspeção manual e falha de forma explícita.

O cadastro sintético não faz parte do deploy automático. O smoke administrativo
continua disponível para uma janela de manutenção, pois cria uma fixture e
preenche o rate limit de propósito antes de removê-la. O CI não grava contatos,
não envia campanhas e não copia o banco privado.

## Manutenção

`ci_receive.py`, o template Nginx, a chave de host e a regra sudo são partes
confiáveis da instalação do servidor. Mudanças nesses componentes exigem revisão
manual e reinstalação controlada. Mudanças no backend não entram no deploy
automático. Mudanças na lista de arquivos públicos ou no rollback também exigem
revisão operacional.

Ao ampliar a lista, instale primeiro o receptor e o template revisados no VPS
com cópia da versão anterior, sob o mesmo lock de publicação. Só depois envie
o commit do site. Para transição ou rollback, o receptor reconhece o conjunto
completo anterior de sete arquivos. Um pacote parcial, sem um guia fixo, ou com
caminho fora do padrão das páginas extras é rejeitado.

### Instalação das páginas por padrão (dezembro de 2026)

O receptor e o template desta versão precisam estar no servidor **antes** do
primeiro push em `main` com guias novos. Com o receptor antigo, o pacote é
recusado e o site atual continua no ar. Sob o lock de publicação, guarde cópias
de `/usr/local/sbin/recomeco-ci-receive` e de
`/etc/recomeco-deploy/nginx.template`, instale `deploy/ci_receive.py` e
`deploy/alphamercurymentory-https.template` revisados com o mesmo dono e as
mesmas permissões, rode `nginx -t` e só então faça o push. Para voltar, restaure
as duas cópias.

Instalado em 5 de dezembro de 2026, às 17:49 (horário do servidor), sob o lock de
publicação. Antes da troca, o receptor e o template instalados eram idênticos aos
de `a23c3a2`, e os 25 testes do receptor passaram no Python 3.13.5 do servidor.
SHA-256 instalados: receptor `04964cb1…a71bc` e template `f0566dd6…a094`.
Cópias anteriores: `/usr/local/sbin/recomeco-ci-receive.bak-20261205-174953` e
`/etc/recomeco-deploy/nginx.template.bak-20261205-174953`. Depois da instalação,
`nginx -t` passou e Nginx e a lista de espera continuaram ativos.

### Chave IndexNow (dezembro de 2026)

O receptor aceita, de forma opcional, o arquivo `site/<INDEXNOW_KEY>.txt` na
raiz do release, com conteúdo exatamente igual à chave definida em
`ci_receive.py`. Qualquer outro `.txt`, ou a chave com outro conteúdo, é
rejeitado. Como o arquivo é opcional, o receptor novo aceita os pacotes antigos
e o rollback continua possível. Instale o receptor desta versão pelo mesmo
procedimento acima antes do primeiro push em `main` que contenha o arquivo.
Com o receptor antigo, esse pacote é recusado e o site atual continua no ar.
O template Nginx não muda.

Instalado em 6 de dezembro de 2026, às 13:44 (horário do servidor), sob o lock de
publicação. Antes da troca, o receptor instalado era idêntico ao de `1e96f0d`
(`04964cb1…a71bc`), e os 28 testes do receptor passaram no Python 3.13.5 do
servidor. SHA-256 instalado: `14121b07…fe457`. Cópia anterior:
`/usr/local/sbin/recomeco-ci-receive.bak-20261206-134443`. Depois da instalação,
`nginx -t` passou e Nginx e a lista de espera continuaram ativos.

## Guias gerados

Os guias novos ficam em `content/guias/<slug>.html`: um comentário JSON com
título, descrição, datas, fontes e guias relacionados, seguido das seções.
`python scripts/build_guides.py` gera `site/guias/<slug>/index.html`, o bloco
“Mais guias por assunto” de `/guias/` e o `sitemap.xml`, com `lastmod` igual ao
`dateModified` da página. A CI roda o gerador e falha se o HTML publicado
estiver desatualizado. O `validate_site.py` exige que toda página seja
alcançável por links a partir da home, e o `design_qa.cjs` revisa cada URL do
sitemap.
