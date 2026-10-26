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
