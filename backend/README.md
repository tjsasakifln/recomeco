# Backend da lista de espera RECOMEÇO

Serviço Python sem dependências externas. Recebe somente `POST /api/waitlist`,
grava consentimentos em SQLite privado e não envia mensagens. Não existe rota de
listagem, exportação ou exclusão pela web.

## Contrato HTTP

O navegador envia JSON de até 8 KiB, com `Origin` HTTPS do domínio principal ou
do domínio sem `www`:

```json
{
  "name": "Nome da pessoa",
  "email": "pessoa@example.com",
  "whatsapp": "(48) 99999-9999",
  "consent": true,
  "website": "",
  "consent_version": "2026-10-25-v1"
}
```

Sucesso e duplicata retornam a mesma resposta 200 e nunca revelam cadastro
anterior. Erros de campos retornam 400; excesso, 429; indisponibilidade, 503.
O campo `website` é um honeypot e deve permanecer vazio e invisível.
O texto imutável ligado à versão do consentimento está preservado em
`consent-2026-10-25-v1.md`; mantenha esse arquivo enquanto houver registros dessa
versão.

## Instalação no VPS (administrador)

1. Crie o usuário de sistema sem login: `useradd --system --home /nonexistent --shell /usr/sbin/nologin recomeco`.
2. Copie `waitlist.py`, `export_waitlist.py` e `delete_interest.py` para
   `/opt/recomeco-waitlist`, propriedade `root:root`, diretório 0755 e arquivos
   0755. O usuário do serviço não deve poder alterar o código.
3. Copie a unit para `/etc/systemd/system/recomeco-waitlist.service`, execute
   `systemctl daemon-reload` e `systemctl enable --now recomeco-waitlist`.
   `StateDirectory` cria `/var/lib/recomeco-waitlist` com modo 0700 e propriedade
   do usuário. O serviço força o banco principal a 0600.
4. Incorpore as locations do arquivo `nginx-location.conf` nos servidores HTTPS,
   valide com `nginx -t` e recarregue o Nginx.
5. Verifique localmente `curl -fsS http://127.0.0.1:18769/healthz` e depois faça
   um cadastro sintético pelo site HTTPS. Apague o teste com a CLI.

## Operação privada

Exportar por SSH (o CSV contém dados pessoais; redirecione somente para destino
privado):

```sh
sudo -u recomeco /usr/bin/python3 /opt/recomeco-waitlist/export_waitlist.py
```

Excluir após pedido do titular:

```sh
sudo -u recomeco /usr/bin/python3 /opt/recomeco-waitlist/delete_interest.py \
  --email pessoa@example.com --confirm DELETE
```

Backup consistente: pare brevemente o serviço, copie o banco com modo 0600 para
armazenamento privado e reinicie o serviço. Alternativamente, use a API de backup
do SQLite em um script administrativo; não copie apenas o arquivo principal com
WAL ativo. Teste restaurações periodicamente. Retenção definida no site: enquanto
a lista estiver ativa ou até o titular pedir exclusão pelo Instagram.

## Limites intencionais

- O rate limit é em memória por processo (5/min e 20/h por IP) e reinicia com o serviço.
  A tabela tem tamanho fixo; depois do limite de clientes, novos endereços dividem
  um bucket restrito para impedir crescimento de memória e rotação trivial de IPs.
- Não há painel administrativo, disparo de e-mail/WhatsApp ou automação de campanha.
- A unicidade por e-mail ou telefone evita duplicação sem sobrescrever dados já consentidos.
- O proxy deve permanecer no mesmo host; o serviço só confia em `X-Real-IP` recebido pelo loopback.
