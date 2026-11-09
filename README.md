# RECOMEÇO

Código e operação do site do livro **RECOMEÇO**, de Kaoru Sasaki. O site público
está em https://www.alphamercurymentory.com.br/, com compra do livro digital,
guias e caderno gratuitos e lista de espera da mentoria ainda em preparação.

## Estrutura

- `site/`: home, guias públicos, página de erro, ativos e licenças.
- `backend/`: serviço Python/SQLite da lista de espera, teste e documentação de
  operação privada.
- `deploy/`: modelos Nginx, gerador de CSP e smoke público do servidor.
- `scripts/`: validações estáticas e testes de navegador em uma origem local.

A capa e os ícones da home estão no HTML. Todas as rotas carregam do próprio
domínio o CSS e as fontes compartilhadas. A plantinha é um vetor próprio em
`site/logo-plantinha.svg`; favicon e ícone para dispositivos móveis têm fundo
transparente. Veja o [guia de design](docs/design/README.md).

## Desenvolvimento e validação

Requisitos: Python 3 e Node.js. Para recriar os ícones de marca, instale a
dependência local e execute:

```sh
npm install
npm run brand
python scripts/validate_site.py
npm run test:design
```

`npm run brand` recria os arquivos em `site/assets/` e atualiza a plantinha do
cabeçalho e as referências de ícones incorporadas no HTML. Para os testes de
design, instale o Chrome ou informe seu caminho em `RECOMECO_CHROME`.

## Dados e segurança

O repositório não deve receber banco SQLite, inscrições, exportações CSV,
credenciais, certificados, logs, arquivos de staging ou o manuscrito do livro.
O consentimento publicado é versionado em `backend/consent-2026-10-25-v1.md`.
Leia a documentação do backend e de publicação antes de uma troca em produção.

## Publicação manual

Consulte [deploy/README.md](deploy/README.md). Os scripts manuais são destinados
ao administrador no servidor. Cada lançamento deve criar uma nova pasta de
release, passar por `nginx -t`, readback HTTPS e smoke sintético com limpeza
confirmada. Não rode o smoke em uma máquina local.

## Testes

```sh
python scripts/validate_site.py
cd backend && python -m unittest -v
```

A suíte do backend foi validada em Ubuntu/WSL. No Windows, há um lock do arquivo
SQLite na limpeza dos testes; use Linux para executar essa suíte. O relatório
`docs/validation-2026-10-25.json` registra a revisão do navegador e o smoke
público. O favicon SVG ajusta as cores ao tema escuro mantendo transparência.

## Deploy automático do site

Pushes na branch `main` e execuções manuais pelo GitHub Actions validam o HTML,
testam design e acessibilidade em Chrome, reconstroem os ativos e testam o backend
e o receptor antes de publicar.
Pull requests executam a validação, mas não fazem
deploy. A publicação automática é somente do frontend; o backend continua sob
revisão e publicação controlada.

O ambiente `production` aceita somente `main`, usa uma execução por vez e recebe
`NETCUP_SSH_KEY` como segredo. `NETCUP_HOST`, `NETCUP_PORT`, `NETCUP_USER` e
`NETCUP_KNOWN_HOSTS` são variáveis do ambiente; a última contém a chave de host
fixada, nunca obtida por `ssh-keyscan` durante o workflow. A chave é restrita a
um único comando no servidor, sem shell, SFTP ou encaminhamento.

O workflow envia apenas os arquivos na lista explícita e `release.json`. O receptor
instalado pelo administrador em `/usr/local/sbin/recomeco-ci-receive` é root,
independente do checkout e não é atualizado automaticamente pelo repositório.
Ele valida manifesto, limites, saúde local, readback HTTPS, cabeçalhos,
redirecionamentos e preservação dos outros sites. Em falha, faz rollback
condicionado à ausência de alteração concorrente. Não há cadastro sintético no
deploy automático, para não consumir o rate limit da lista; o backend é
verificado por testes, health check e guardas HTTP.

Detalhes de instalação e operação estão em [deploy/AUTOMATICO.md](deploy/AUTOMATICO.md).
Consulte também [SEO e conversão](docs/seo.md) para verificar a cobertura no Google.
