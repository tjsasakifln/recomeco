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
* `release.json`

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
completo anterior de sete arquivos. Um pacote parcial ou com caminhos a mais
é rejeitado, inclusive sob `guias/`.
