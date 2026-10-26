# Publicação na Netcup

Esta pasta reúne a configuração Nginx, o gerador de CSP e o smoke público. Ela
não contém certificado, chave privada, banco de inscritos ou arquivos de outros
sites do servidor.

## Preparar uma versão

1. Valide o site localmente com `python scripts/validate_site.py`.
2. Gere a configuração Nginx a partir do HTML publicado:
   `python deploy/build-nginx.py --html site/index.html --output deploy/alphamercurymentory-https.conf`.
3. Em host POSIX, prepare uma pasta de staging ainda inexistente com
   `deploy/prepare-release.sh /caminho/absoluto/staging`. Os ativos são copiados
   para a raiz do release, ao lado de `index.html`, que é a estrutura servida em
   produção.
4. Copie a pasta de staging para o servidor e execute, como root,
   `deploy-release.sh /caminho/absoluto/staging nome-do-release`. O script só
   troca o release `recomeco/current` e o arquivo Nginx desse domínio. Antes de
   qualquer troca, ele valida Nginx, a saúde do serviço e o manifesto SHA-256
   de todos os arquivos públicos. Após ativar, relê por HTTPS o HTML, os quatro
   ativos de marca, `robots.txt` e `sitemap.xml` e compara o mesmo manifesto.

O script registra um checksum imediato dos demais sites Nginx. Se ele detectar
uma divergência depois da troca, retorna falha e tenta reverter apenas o release
e a configuração do RECOMEÇO. Não altera nem restaura configuração de outro
site. O rollback automático só ocorre se o link e a configuração ainda forem
os que esse próprio script aplicou; se houver outra alteração concorrente, ele
para para inspeção manual.

O arquivo `smoke-public.py` cria exclusivamente uma inscrição sintética e a
remove no fim. Atualize o hash esperado e o e-mail sintético antes de cada uso.
Ele deve executar somente no servidor, onde o banco privado e a CLI de remoção
existem.

## Backend

Leia `backend/README.md` antes de instalar ou operar a lista de espera. A lista
de espera aceita dados pessoais voluntários: não copie banco, exportação CSV ou
logs para este repositório.

## Deploy automático

O workflow `.github/workflows/deploy.yml` roda em pull requests, em pushes na
branch `main` e por `workflow_dispatch`. Pull requests apenas validam. Antes de
publicar, a execução instala dependências fixadas, valida HTML e JavaScript,
recria a marca e exige que não haja divergência no checkout, executa os 10
testes do backend e os 15 testes do receptor.

O deploy automático é frontend-only. Ele não instala código Python, unit do
systemd, configuração Nginx enviada pelo repositório, banco ou alteração de
backend. O pacote contém exatamente `index.html`, `robots.txt`, `sitemap.xml`,
os quatro ativos de marca e `release.json` com SHA-256, commit e identidade da
execução. O receptor `ci_receive.py` rejeita caminhos extras, links, tipos
especiais, duplicatas e arquivos acima dos limites, e nunca executa conteúdo do
pacote como root.

No ambiente `production`, configure o segredo `NETCUP_SSH_KEY` e as variáveis
`NETCUP_HOST`, `NETCUP_PORT`, `NETCUP_USER` e `NETCUP_KNOWN_HOSTS`. A chave deve
ser dedicada ao deploy e ter no servidor `restrict` e `command=` para chamar
somente o receptor root instalado. `NETCUP_KNOWN_HOSTS` deve ser uma chave de
host verificada previamente, não uma saída de `ssh-keyscan` do workflow.

O receptor usa lock para impedir concorrência, valida Nginx e `recomeco-waitlist`
antes de alterar o link, testa `/healthz`, troca o release atomicamente e
confere os sete arquivos por HTTPS, CSP, HSTS, redirecionamentos e guarda de
origem do endpoint. Em falha posterior, restaura o release e a configuração do
RECOMEÇO somente se ambos ainda corresponderem à execução; uma alteração
concorrente exige inspeção manual. O rollback não toca os demais sites.

O smoke `smoke-public.py` continua sendo uma operação administrativa manual.
Ele cria uma inscrição sintética, consome deliberadamente o rate limit e remove
a fixture no fim, por isso não faz parte de cada push automático. O workflow
usa testes, health check e rejeições HTTP sem escrever contatos. Nenhuma
campanha, e-mail ou WhatsApp é enviada.

O receptor e o template Nginx são componentes root confiáveis e devem receber
revisão manual antes de qualquer atualização. Alterações na lista de arquivos
públicos, na lógica de rollback ou no template exigem revisão operacional e
instalação manual no servidor. O mecanismo está em `ci_receive.py`; o script
manual `deploy-release.sh` continua reservado ao administrador.
