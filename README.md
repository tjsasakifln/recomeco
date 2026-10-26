# RECOMEÇO

Código e operação do site do livro **RECOMEÇO**, de Kaoru Sasaki. O site público
está em https://www.alphamercurymentory.com.br/ e oferece a lista de espera da
mentoria online, ainda em preparação.

## Estrutura

- `site/`: HTML autossuficiente publicado, ativos de marca e licenças de fontes.
- `backend/`: serviço Python/SQLite da lista de espera, teste e documentação de
  operação privada.
- `deploy/`: modelos Nginx, gerador de CSP e smoke público do servidor.
- `scripts/`: validações estáticas sem acesso à produção.

O HTML é propositalmente autossuficiente: fontes, capa e ícones são incorporados
para servir o conteúdo sem dependências de terceiros. A plantinha é vetor próprio
em `site/logo-plantinha.svg`; o favicon e o ícone para dispositivos móveis usam
fundo transparente.

## Desenvolvimento e validação

Requisitos: Python 3 e Node.js. Para recriar os ícones de marca, instale a
dependência local e execute:

```sh
npm install
npm run brand
python scripts/validate_site.py
```

`npm run brand` recria os arquivos em `site/assets/` e atualiza a plantinha do
cabeçalho e as referências de ícones incorporadas no HTML, mantendo a página
como um único arquivo portátil.

## Dados e segurança

O repositório não deve receber banco SQLite, inscrições, exportações CSV,
credenciais, certificados, logs, arquivos de staging ou o manuscrito do livro.
O consentimento publicado é versionado em `backend/consent-2026-10-25-v1.md`.
Leia a documentação do backend e de publicação antes de uma troca em produção.

## Publicação

Consulte [deploy/README.md](deploy/README.md). Cada lançamento deve criar uma
nova pasta de release, passar por `nginx -t`, readback HTTPS e smoke sintético
com limpeza confirmada. Não rode o smoke em uma máquina local.

## Testes

```sh
python scripts/validate_site.py
cd backend && python -m unittest -v
```

A suíte do backend foi validada em Ubuntu/WSL. No Windows, há um lock do arquivo
SQLite na limpeza dos testes; use Linux para executar essa suíte. O relatório
`docs/validation-2026-10-25.json` registra a revisão do navegador e o smoke
público. O favicon SVG ajusta as cores ao tema escuro mantendo transparência.

O envio ao GitHub não publica automaticamente na Netcup. O deploy permanece
explícito, com validação e possibilidade de retorno ao release anterior.
