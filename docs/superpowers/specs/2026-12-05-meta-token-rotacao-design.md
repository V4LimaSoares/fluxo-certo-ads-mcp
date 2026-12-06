# Rotação automática do token do system user Meta — design (05/12/2026)

## Por quê

O token do system user `v4-ads-mcp-integracao` hoje **não expira** (F129) e carrega permissão
três níveis acima do uso. Um vazamento vale para sempre e alcança tudo que o system user alcança.
A Meta recomenda, para integração servidor-a-servidor, **token de system user com validade de 60
dias e rotação** ("Todas as integrações devem adotar tokens com validade" —
[system users: gerar, renovar e revogar](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens)).

Avaliado e descartado em 05/12 (pesquisa desta sessão): voltar ao OAuth por usuário como o MCP
oficial. O MCP oficial também aceita token de system user (papel Employee); o OAuth pessoal foi
removido em 03/11 (`98558ac5`) e não cobre o resync, que roda sem ninguém presente.

**Padrão:** rotação automática de credencial com fonte única (Secret Manager) e leitura a quente
— o mesmo desenho de "secret rotation" que o Google documenta para Cloud Run com volume
`:latest` ([Configure secrets](https://docs.cloud.google.com/run/docs/configuring/secrets)).

## Objetivos

1. Token de 60 dias com **só** `ads_read`, `business_management`, `pages_show_list`,
   `pages_read_engagement`.
2. Renovação **sem pessoa**: um job a cada 6 horas mede o token, renova antes do vencimento, grava
   versão nova do secret e revoga o token anterior numa rodada posterior.
3. Serviço e jobs passam a usar o token novo **sem deploy**.
4. Toda falha vira alerta por e-mail; o job parar de rodar também vira alerta.
5. Cada rotação fica no `audit_log` (quem: o job; o quê: renovou/revogou; nunca o valor).

## Não-objetivos

- OAuth por usuário; trocar de app; mudar o modelo de acesso por conta (gate continua igual).
- Trocar o papel do system user nas contas (F129, papel) — é ação humana no BM, fora do código.
  O job não confere papel.
- Rotacionar `meta-app-secret` ou `meta-app-id`.
- Painel novo. O `/admin/accounts/meta` continua mostrando só "token configurado".

## Anti-objetivos (falha mesmo que "funcione")

- Token, app secret ou `appsecret_proof` em query string que chegue a log (F82/F190).
- Revogar o token que alguma instância ainda usa (derruba as tools no meio do dia).
- Token em dois lugares (Secret Manager e banco, ou env var e arquivo divergindo em produção).
- Job que "dá certo" sem ter medido nada: rodada que não conseguiu ler o vencimento é **falha**,
  não "sem ação".

## Abordagens

| | Como | Trade-off | Decisão |
|---|---|---|---|
| **1. Secret como arquivo + job de rotação** | Volume `:latest`; código relê com cache curto | Sem dependência nova; só o job ganha permissão de escrita no secret | **Escolhida** (Wellington, 05/12) |
| 2. API do Secret Manager com cache | `google-cloud-secret-manager` no runtime | Dependência e código de cliente a mais para o mesmo efeito | Descartada |
| 3. Env var + deploy a cada rotação | Job publica revisão nova | Job precisaria de `run.admin` — permissão de deploy para trocar um token | Descartada |
| — Token no Postgres | Cifrado com `AES_MASTER_KEY` | Duplica estado com o secret | Descartada |

## Desenho

### Leitura do token (serviço e jobs)

- Montagem: `meta-system-user-token:latest` como **volume** em
  `/secrets/meta-token/token` no serviço e no job de resync. Sai a env var
  `META_SYSTEM_USER_TOKEN` desses dois (deploy.yml: `--set-secrets` do serviço e
  `--update-secrets` + `--remove-secrets` do resync).
- `Settings` ganha `meta_system_user_token_file: str = ""`. Uma função única,
  `token_do_system_user() -> str` (módulo novo `src/meta_ads/token.py`), resolve:
  1. se `meta_system_user_token_file` estiver definido: lê o arquivo, `strip()`, cache em memória
     com **TTL de 60 s**; arquivo ausente ou ilegível → `""` (mesmo contrato de "não configurado"
     de hoje) e log WARNING;
  2. senão: `settings.meta_system_user_token` (desenvolvimento local e testes).
- Os três leitores passam a chamar a função: `src/meta_ads/reports.py` (`run_meta_graph_get`),
  `src/jobs/meta_resync.py`, `src/web/routes/admin_accounts.py`. Guard estrutural: nenhum
  `settings.meta_system_user_token` fora de `src/meta_ads/token.py`.

### Job de rotação (`src/jobs/meta_token_rotacao.py`)

Cloud Run Job `v4-ads-mcp-meta-token`, Scheduler `v4-ads-mcp-meta-token-6h`
(`0 */6 * * *`, America/Sao_Paulo), processo novo no `Procfile`. Usa `executar_job` (que só precisa
de `database_url`), mas **não** `get_settings()`: `Settings` exige 8 secrets que esta SA não lê.
O job tem configuração própria, mínima (`database_url`, `meta_app_id`, `meta_app_secret`,
`meta_habilitada`, `gcp_project_id`), validada na entrada. Lê e grava o token **pela API REST do
Secret Manager** (`secretmanager.googleapis.com/v1`) com `httpx` e credencial ADC de `google-auth`
(2.61, já instalado via `google-ads`) — o job precisa listar versões e gravar, o que o volume não dá.
Dependência nova não entra.

**Cadência de 6 h (não semanal):** a condição de ausência do Cloud Monitoring aceita no máximo
23,5 h ([doc](https://docs.cloud.google.com/monitoring/alerts/metric-absence)); com 6 h, três
rodadas seguidas podem falhar antes do alerta de ausência. O custo é ~4 chamadas Graph por rodada.

Cada rodada, em ordem:

1. **Ler** a versão mais recente habilitada do secret (`latest`) e o ID/secret do app
   (`meta-app-id`, `meta-app-secret`, como env do job).
2. **Medir** o token com `GET /debug_token` (token do app no header): `is_valid`, `expires_at`,
   `scopes`, `app_id`.
   - inválido, app diferente do `meta-app-id`, `expires_at == 0` (não expira) ou escopo fora dos 4
     → **falha** (exit ≠ 0) com o motivo no log e no audit. Escopo a menos não é falha: as tools
     que precisarem falham sozinhas e a mensagem diz qual escopo falta.
3. **Aposentar o anterior**, só se a `latest` foi **criada há mais de 1 hora** (a folga conta da
   criação da `latest`, não da antiga: um retry logo após a renovação não pode revogar o token que
   instâncias ainda têm em cache). Para cada versão habilitada mais antiga que a `latest`:
   - se o `debug_token` dela diz **válido, do mesmo app e com vencimento** (um token que o job ou o
     Wellington gravaram no formato novo) → `oauth/revoke`, depois **desabilitar** a versão;
   - qualquer outra coisa (`" "`, inválido, outro app, token que não expira) → **só desabilitar**,
     sem revogar, com log WARNING. Revogar é irreversível e um token fora do formato pode ter outro
     consumidor; essa decisão fica com a pessoa.
   Desabilitar, nunca destruir: fica a trilha. Revogação recusada porque o token já expirou conta
   como sucesso; outra recusa é falha.
4. **Renovar** se faltarem **≤ 30 dias**: `oauth/access_token` com `grant_type=fb_exchange_token`,
   `set_token_expires_in_60_days=true`; **testar** o novo com `GET /me` e `debug_token` (mesmas
   regras do passo 2); só então **gravar** versão nova do secret. Se o teste falhar, nada é gravado.
5. **Registrar**: linha `meta_token_rodada` (INFO) com `resultado` ∈ {`verificado`, `renovado`,
   `desligada`}, `dias_restantes` (null quando não medido) e `versoes_aposentadas`. Audit
   `operation="meta_token_rotacao"`, `platform="meta"`, `action_type='system'` **só** quando renova,
   aposenta versão ou falha (a rodada que só verifica não enche o audit: 4 por dia). Sem migration:
   `audit_log` já aceita esses valores.

O evento `meta_token_rodada` é **batimento do job**, não "token verificado": o alerta de ausência
diz "o job de rotação não roda", e o `resultado` diz o que foi medido.

**Segredo fora da query:** o token vai no header `Authorization`. `client_secret` vai no **corpo**
de POST onde a Meta aceitar; onde só aceitar GET (`debug_token` aceita só GET — catálogo, F190), o
que vai na query é o `input_token` inspecionado, e o logger do httpx segue em WARNING (F82). Antes
de codar, uma **sonda** mede se `oauth/access_token` e `oauth/revoke` aceitam POST com corpo.

### Permissões (least privilege)

SA nova `v4-ads-mcp-meta-token`, usada só pelo job:
- `roles/secretmanager.secretAccessor` em `meta-app-id`, `meta-app-secret`, `meta-system-user-token`;
- `roles/secretmanager.secretVersionAdder` e `roles/secretmanager.secretVersionManager` **só** em
  `meta-system-user-token` (binding no recurso, não no projeto);
- acesso ao banco via `database-url` (accessor nesse secret também).
A SA de runtime não ganha nada. O Scheduler usa a SA `v4-ads-mcp-scheduler` existente.

Tudo isso entra em `scripts/infra/bootstrap_projeto.py` (idempotente, como o resto; `JOBS` passa a
aceitar SA por job) e em `deploy.yml` (`gcloud run jobs update` a cada deploy, como os outros três).
O bootstrap **cria** o job (imagem placeholder) e o Scheduler **pausado**, como cria os outros: dois
projetos rodando a rotação ao mesmo tempo revogariam o token um do outro (migração, DR).

### Alertas (`scripts/infra/monitoramento_defs/`)

- Falha do job: já coberta pela policy "Cloud Run Job: execucao FALHOU (qualquer job do projeto)".
- **Job parado:** métrica log-based nova sobre `meta_token_rodada` + policy de **ausência** de
  23,5 h. Pega Scheduler pausado, job apagado e SA sem permissão de invocar. Rodada com a Meta
  desligada também emite o batimento (`resultado=desligada`), então o alerta não dispara enquanto
  a Meta estiver desligada de propósito.

### Sonda antes de codar (no plano, tarefa 1; "meça X; se Y, pare")

Com o token real de 60 dias, num script descartável fora do deploy:
1. `oauth/access_token` e `oauth/revoke` aceitam POST com corpo? (Se não, GET com o logger do httpx
   em WARNING, como o `debug_token`.)
2. **Depois de `fb_exchange_token`, o token anterior continua válido?** Se a troca o invalidar na
   hora, **pare**: o passo 4 deste desenho derruba as instâncias por até 60 s e volta para desenho.
3. Que `scopes` o `debug_token` lista para o token do system user? A regra "escopo fora dos 4 →
   falha" usa a lista medida; escopo implícito que a Meta acrescente (ex.: `public_profile`) entra
   numa lista de tolerados, escrita no código com a data da medição.
A sonda gasta uma renovação: o token resultante passa a ser o vigente (sobe como versão nova).

### Ativação (ordem, com aval nominal em cada passo de produção)

1. Wellington: no BM, refazer o pedido de token do `v4-ads-mcp-integracao` com validade de 60
   dias e os 4 escopos; trocar o papel nas contas para análise (F129).
2. Wellington: subir `meta-app-id`, `meta-app-secret` e `meta-system-user-token` por arquivo.
3. Sonda (acima).
4. `bootstrap_projeto --apply` **antes do merge**: SA, bindings, job placeholder, Scheduler pausado.
   Senão o `jobs update` do deploy falha em job inexistente.
5. Merge + deploy (serviço e resync passam ao volume; job recebe a imagem).
6. `monitoramento` (métrica + policy de ausência).
7. Primeira execução manual do job: deve medir, não renovar (~60 dias de token), desabilitar a
   versão `" "` sem revogar, e emitir `meta_token_rodada`.
8. Retomar o Scheduler (`gcloud scheduler jobs resume v4-ads-mcp-meta-token-6h`), com aval.
9. Fora do código: o token antigo que não expira (no projeto `v4-ads-mcp`, da V4) continua vivo até
   alguém revogá-lo no BM — recomendação: revogar depois do passo 7.

## Restrições

- Python 3.13, `httpx`, sem dependência nova; mypy strict; testes com `respx`/`freezegun`.
- Fuso: datas de vencimento comparadas em UTC (`expires_at` é epoch).
- `META_HABILITADA=false` **não** desliga a rotação quando há token: o token vence igual. Com os
  secrets em `" "`: com `META_HABILITADA=true` o job **falha**; com a Meta desligada, sai 0 com
  `resultado=desligada` e log WARNING (senão a policy de falha dispara 4 vezes por dia até o token
  subir).
- Mudanças que acompanham a leitura por arquivo: env `META_SYSTEM_USER_TOKEN_FILE` no serviço e no
  resync; `META_SYSTEM_USER_TOKEN` em `JOB_SECRETS_RETIRADOS`; comentário de `config.py` ("Token NÃO
  expira") atualizado.

## O que fica com o construtor

- Forma exata da chamada REST ao Secret Manager (listar versões, acessar, adicionar, desabilitar).
- Nomes internos, layout dos testes, mensagens PT-BR.
- Resultado da sonda POST vs GET e o ajuste que ela pedir, dentro do anti-objetivo da query.
