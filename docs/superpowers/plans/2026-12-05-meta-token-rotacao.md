# Rotação automática do token do system user Meta — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o token do system user Meta passa a ter 60 dias e é renovado, testado, gravado e aposentado sozinho por um job a cada 6 h; serviço e resync leem o token por arquivo, sem deploy.

**Architecture:** `meta-system-user-token:latest` montado como volume e lido por uma função única com cache de 60 s. Um Cloud Run Job novo (`v4-ads-mcp-meta-token`, SA própria) fala com o Secret Manager por REST e com a Graph por `httpx`. Batimento em log alimenta uma policy de ausência; falha do job já tem policy.

**Tech Stack:** Python 3.13, `httpx`, `respx`, `freezegun`, `google-auth` 2.61 (já instalado), `pydantic-settings`, gcloud/Cloud Run/Cloud Scheduler/Cloud Monitoring.

**Spec:** `docs/superpowers/specs/2026-12-05-meta-token-rotacao-design.md`

## Global Constraints

- Sem dependência nova (`pyproject.toml` não muda).
- Token, `client_secret` e `app_id|app_secret` **nunca em query string**; token no header `Authorization: Bearer`. Exceção medida: `debug_token` só aceita GET e o `input_token` vai na query (F190); o logger `httpx` segue em WARNING (`src/logging.py:69`).
- Escopos esperados, exatamente: `ads_read`, `business_management`, `pages_show_list`, `pages_read_engagement`.
- Limiar de renovação: faltam **≤ 30 dias**. Folga para aposentar: `latest` criada há **> 1 hora**. TTL do cache de leitura: **60 s**.
- Caminho do volume: `/secrets/meta-token/token`; env `META_SYSTEM_USER_TOKEN_FILE=/secrets/meta-token/token`.
- Nomes: job `v4-ads-mcp-meta-token`, processo `meta-token`, Scheduler `v4-ads-mcp-meta-token-6h` (`0 */6 * * *`, America/Sao_Paulo), SA `v4-ads-mcp-meta-token`, evento de log `meta_token_rodada`, audit `operation="meta_token_rotacao"`, `platform="meta"`.
- Datas de vencimento em UTC (`expires_at` é epoch). Versão de secret: desabilitar, **nunca destruir**.
- Gate antes de commit: `D:/v4-ads-mcp/.venv/Scripts/python.exe scripts/check_pre_push.py` rodado mudo, `$?` lido.
- Nenhum passo de produção (secret, bootstrap `--apply`, monitoramento `--apply`, merge, resume do Scheduler) sem aval nominal do Wellington nesta sessão.

## Review Focus

1. Retry do job logo depois de uma renovação (Cloud Run reexecuta a task): a `latest` tem segundos de vida e **nada** pode ser revogado — teste na Task 5.
2. Secret com a versão `" "` (placeholder) ou um token que não expira atrás da `latest`: só desabilitar, nunca revogar — teste na Task 5.
3. Renovação que devolve token que falha no `/me` ou no `debug_token`: nada é gravado e o job sai 1 — teste na Task 5.
4. Arquivo do volume ausente/ilegível (instância subindo, permissão errada): leitura devolve `""` e as tools dão o erro amigável de "não configurado", sem exceção crua — teste na Task 2.
5. `META_HABILITADA=false` com secrets em `" "`: sai 0 com `resultado=desligada` e emite o batimento; com `true`, sai 1 — teste na Task 5.

---

### Task 1: Sonda descartável (roda depois, com o token real)

O token real ainda não existe (pedido pendente no BM). **Ruling registrado no plano:** a sonda é escrita agora e **executada antes do merge** (passo 3 da ativação); as Tasks 2–7 usam mocks e não dependem do resultado, exceto `ESCOPOS_TOLERADOS` e o método HTTP de `renovar`/`revogar`, que a Task 8 ajusta. Se a sonda medir que o token antigo morre na troca, **pare** antes do merge e volte ao desenho.

**Files:**
- Create: `scripts/sondas/meta_token_sonda.py`
- Test: `tests/unit/test_meta_token_sonda.py`

- [ ] **Step 1:** Teste `test_sonda_nunca_poe_segredo_na_query`: com `respx`, roda `main(["--token-file", <tmp>, "--app-id", "1", "--app-secret-file", <tmp>])` contra mocks das quatro chamadas e afirma que, em toda request exceto `GET /debug_token`, nem o token nem o segredo aparecem em `request.url`; e que em `/debug_token` só o `input_token` aparece.
- [ ] **Step 2:** Rodar e ver FAIL (módulo ausente).
- [ ] **Step 3:** Implementar `main(argv: list[str] | None = None) -> int`. Lê token e segredo **de arquivo** (nunca argumento), e imprime só fatos, nunca valores:
  1. POST `oauth/access_token` (corpo form: `grant_type=fb_exchange_token`, `client_id`, `client_secret`, `fb_exchange_token`, `set_token_expires_in_60_days=true`) → status; se 4xx, tenta GET e imprime qual aceitou;
  2. `debug_token` do token **antigo** depois da troca → `is_valid`;
  3. `scopes` do `debug_token` do token novo;
  4. POST `oauth/revoke` aceita? (sem revogar de verdade: chamar com `revoke_token` = um token já inválido; imprimir status e corpo do erro sem segredo).
  Grava o token novo num arquivo de saída indicado por `--saida` (o operador sobe como versão nova). Cabeçalho do arquivo explica que gasta uma renovação.
- [ ] **Step 4:** Rodar o teste: PASS.
- [ ] **Step 5:** Commit `chore(meta_ads): sonda descartavel da renovacao do token do system user`.

### Task 2: Leitura do token por arquivo com cache

**Files:**
- Create: `src/meta_ads/token.py`
- Modify: `src/config.py:49-53` (campo novo + comentário "Token NÃO expira" reescrito), `src/meta_ads/reports.py:331`, `src/jobs/meta_resync.py:87,100,108`, `src/web/routes/admin_accounts.py:138`
- Test: `tests/unit/test_meta_token_leitura.py`

**Interfaces:**
- Produces: `TTL_SEGUNDOS: int = 60`; `def token_do_system_user() -> str`; `def _limpar_cache() -> None` (só testes); `Settings.meta_system_user_token_file: str = ""`.

- [ ] **Step 1:** Testes:
  - `test_sem_arquivo_configurado_usa_a_env`: `meta_system_user_token="abc"`, `_file=""` → `"abc"`.
  - `test_le_o_arquivo_e_tira_espaco`: arquivo com `"tok\n"` → `"tok"`.
  - `test_cache_de_60s_e_releitura_depois` (freezegun): lê `"a"`, reescreve `"b"`; em +59 s → `"a"`; em +61 s → `"b"`.
  - `test_arquivo_ausente_vira_vazio_sem_excecao`: caminho inexistente → `""` e log WARNING `meta_token_arquivo_ilegivel` (capturar com `structlog.testing.capture_logs`).
  - `test_placeholder_espaco_vira_vazio`: arquivo `" "` → `""`.
  - `test_ninguem_le_o_campo_cru_fora_do_modulo` (guard estrutural): varre `src/**/*.py` e falha se `meta_system_user_token` (sem `_file`) aparecer fora de `src/config.py` e `src/meta_ads/token.py`; usa `tests/unit/_guard_harness.py` (escopo vazio levanta).
- [ ] **Step 2:** Rodar: FAIL (módulo ausente; guard aponta os 3 leitores).
- [ ] **Step 3:** Implementar. Cache: módulo guarda `(valor, lido_em_monotonic)`; `time.monotonic()` para o TTL (freezegun cobre `monotonic` com `tick`; se não cobrir, injetar relógio por parâmetro default). Trocar os 3 leitores pela função; `run_meta_graph_get` e `reconcile_meta` leem uma vez por chamada.
- [ ] **Step 4:** `pytest tests/unit/test_meta_token_leitura.py tests/unit/test_meta_reconcile_job.py -q` → PASS; a suíte Meta existente segue verde (`pytest tests/unit -q -k meta`).
- [ ] **Step 5:** Commit `feat(meta_ads): token do system user lido por arquivo com cache de 60s`.

### Task 3: Cliente REST do Secret Manager

**Files:**
- Create: `src/jobs/_secret_manager.py`
- Test: `tests/unit/test_secret_manager_rest.py`

**Interfaces:**
- Produces:
  ```python
  @dataclass(frozen=True)
  class VersaoDoSecret:
      nome: str            # "projects/<p>/secrets/<s>/versions/<n>"
      numero: int
      criada_em: datetime  # UTC
      estado: Literal["ENABLED", "DISABLED", "DESTROYED"]

  class SecretManagerRest:
      def __init__(self, http: httpx.AsyncClient, *, projeto: str,
                   token_gcp: Callable[[], Awaitable[str]]) -> None: ...
      async def listar_versoes(self, secret: str) -> list[VersaoDoSecret]  # numero DESC, segue nextPageToken
      async def acessar(self, secret: str, versao: str = "latest") -> str   # base64 → str, strip()
      async def adicionar_versao(self, secret: str, valor: str) -> VersaoDoSecret
      async def desabilitar(self, versao: VersaoDoSecret) -> None

  async def token_gcp_adc() -> str  # google.auth.default(scopes=cloud-platform), refresh em asyncio.to_thread
  ```
- [ ] **Step 1:** Testes com `respx` em `https://secretmanager.googleapis.com/v1/...`: paginação (2 páginas → lista única ordenada DESC); `acessar` decodifica base64 e tira espaço; `adicionar_versao` manda `{"payload": {"data": <b64>}}` no corpo e devolve a versão parseada; `desabilitar` faz POST em `<nome>:disable`; erro HTTP vira `SecretManagerErro` com status e **sem** o valor do payload na mensagem; token GCP vai no header.
- [ ] **Step 2:** FAIL. **Step 3:** implementar. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(jobs): cliente REST minimo do Secret Manager`.

### Task 4: Chamadas Graph do token

**Files:**
- Create: `src/meta_ads/token_sistema.py`
- Test: `tests/unit/test_meta_token_sistema.py`

**Interfaces:**
- Produces:
  ```python
  ESCOPOS_ESPERADOS: frozenset[str]   # os 4 da Global Constraints
  ESCOPOS_TOLERADOS: frozenset[str] = frozenset()  # a sonda preenche (Task 8), com data no comentário

  @dataclass(frozen=True)
  class InfoDoToken:
      valido: bool
      app_id: str | None
      expira_em: datetime | None   # None = expires_at 0 (não expira)
      escopos: frozenset[str]

  async def inspecionar(http, *, token: str, app_id: str, app_secret: str) -> InfoDoToken
  async def conferir_me(http, *, token: str) -> None          # GET /me; erro → MetaTokenErro
  async def renovar(http, *, token: str, app_id: str, app_secret: str) -> str
  async def revogar(http, *, token: str, app_id: str, app_secret: str) -> Literal["revogado", "ja_invalido"]
  def violacoes(info: InfoDoToken, *, app_id: str) -> list[str]  # vazio = conforme
  class MetaTokenErro(Exception)  # mensagem PT-BR, sem segredo (reusar a máscara de src/meta_ads/errors.py)
  ```
- [ ] **Step 1:** Testes:
  - `violacoes`: inválido; app diferente; `expira_em is None` ("não expira"); escopo fora de esperados∪tolerados; escopo **a menos** não é violação.
  - `inspecionar`: `expires_at=0` → `expira_em None`; epoch → datetime UTC; app token `app_id|app_secret` no header, `input_token` na query.
  - `renovar`/`revogar`: POST com corpo form, **nada** de segredo/token em `request.url`; `set_token_expires_in_60_days=true` presente; `revogar` mapeia erro Graph de token expirado/inválido (code 190) para `"ja_invalido"` e outro erro para `MetaTokenErro`.
  - mensagem de `MetaTokenErro` não contém o token nem o segredo usados no teste.
- [ ] **Step 2:** FAIL. **Step 3:** implementar sobre `META_GRAPH_BASE_URL` de `src/meta_ads/reports.py`, timeout 30 s. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(meta_ads): inspecao, renovacao e revogacao do token do system user`.

### Task 5: Job de rotação

**Files:**
- Create: `src/jobs/meta_token_rotacao.py`
- Modify: `Procfile` (linha `meta-token: python -m src.jobs.meta_token_rotacao`)
- Test: `tests/unit/test_meta_token_rotacao.py`

**Interfaces:**
- Consumes: Tasks 3 e 4; `executar_job` (`src/jobs/_runner.py`); `record_job_run` (`src/jobs/_audit.py:91`).
- Produces:
  ```python
  SECRET = "meta-system-user-token"
  LIMIAR_RENOVACAO = timedelta(days=30)
  FOLGA_APOSENTAR = timedelta(hours=1)

  class ConfigRotacao(BaseSettings):   # só estes campos; extra="ignore"; str_strip_whitespace
      database_url: str
      meta_app_id: str = ""
      meta_app_secret: str = ""
      meta_habilitada: bool = True
      gcp_project_id: str

  def deve_renovar(expira_em: datetime, agora: datetime) -> bool
  def latest_madura(latest: VersaoDoSecret, agora: datetime) -> bool
  async def rodada(*, cfg: ConfigRotacao, sm: SecretManagerRest, http: httpx.AsyncClient,
                   conn: asyncpg.Connection, agora: datetime) -> int   # exit code
  async def run() -> int
  def main() -> int
  ```
  A Graph é chamada pelas funções da Task 4 via nomes do módulo (os testes as substituem com `patch.object`).
- Algoritmo de `rodada` (a ordem é a do spec, passos 1–5):
  1. `meta_app_id`/`meta_app_secret` vazios ou `acessar(SECRET)` vazio → se `meta_habilitada`: log ERROR + audit `error` + return 1; senão log WARNING, batimento `resultado="desligada"`, return 0.
  2. `inspecionar(latest)`; `violacoes` não vazia → log ERROR com a lista, audit `error`, return 1 (sem batimento de "verificado"; o batimento sai com `resultado="falhou"`).
  3. Se `latest_madura`: para cada versão `ENABLED` com `numero < latest.numero`: `inspecionar` → se válida, mesmo app e `expira_em` não `None` → `revogar` e `desabilitar`; senão só `desabilitar` + WARNING `meta_token_versao_desabilitada_sem_revogar`.
  4. Se `deve_renovar`: `renovar` → `conferir_me(novo)` → `inspecionar(novo)` + `violacoes` vazia → `adicionar_versao`. Qualquer falha antes do `adicionar_versao`: nada gravado, return 1.
  5. Batimento `log.info("meta_token_rodada", resultado=..., dias_restantes=..., versoes_aposentadas=n)`; audit `success` só se renovou ou aposentou.
- [ ] **Step 1:** Testes (fakes de `SecretManagerRest` em memória; `freezegun`):
  - `test_token_com_40_dias_so_verifica`: nada gravado/desabilitado; batimento `verificado`; **sem** linha de audit.
  - `test_token_com_30_dias_renova_testa_e_grava`: `adicionar_versao` chamada uma vez com o token novo; audit `success` com `params_summary` sem o valor.
  - `test_renovado_que_falha_no_me_nao_grava` (Review Focus 3) → return 1, `adicionar_versao` não chamada.
  - `test_retry_logo_apos_renovar_nao_revoga` (Review Focus 1): `latest` criada há 30 s, versão anterior válida → `revogar` e `desabilitar` não chamados.
  - `test_latest_madura_revoga_a_anterior_e_desabilita`.
  - `test_placeholder_e_token_sem_validade_so_desabilitam` (Review Focus 2): versões `" "` e `expira_em None` → `desabilitar` sim, `revogar` não, WARNING emitido.
  - `test_violacao_de_escopo_sai_1`.
  - `test_meta_desligada_sem_token_sai_0_com_batimento` e `test_meta_ligada_sem_token_sai_1` (Review Focus 5).
  - `test_nenhum_log_contem_o_token` (capture_logs sobre a rodada de renovação: nem o token velho nem o novo aparecem em nenhum evento).
  - `test_run_usa_executar_job_e_nao_get_settings`: `run()` não importa/chama `src.config.get_settings`.
- [ ] **Step 2:** FAIL. **Step 3:** implementar. `run()`: `configure_logging` antes do pool (contrato de `_runner`), `ConfigRotacao()`, `executar_job(operation="meta_token_rotacao", platform="meta", ...)`, `httpx.AsyncClient` único para Graph e Secret Manager. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(jobs): job de rotacao do token do system user Meta`.

### Task 6: Infra — bootstrap e deploy

**Files:**
- Modify: `scripts/infra/bootstrap_projeto.py`, `.github/workflows/deploy.yml`
- Modify (guards): `tests/unit/test_bootstrap_projeto.py`, `tests/unit/test_deploy_env_matches_settings.py`, `tests/unit/test_deploy_jobs_retiram_secrets.py` (só se precisar), `tests/unit/test_deploy_job_image_order.py` (só se precisar)

- [ ] **Step 1:** Testes:
  - bootstrap: `JOBS` ganha 4º campo SA; `meta-token` criado com `--service-account=v4-ads-mcp-meta-token@…`, `--max-retries=1`, `--task-timeout=300s`; os outros três seguem com a runtime. SA `v4-ads-mcp-meta-token` criada. Bindings **no recurso** (`gcloud secrets add-iam-policy-binding <secret>`): `secretAccessor` em `meta-app-id`, `meta-app-secret`, `meta-system-user-token`, `database-url`; `secretVersionAdder` e `secretVersionManager` só em `meta-system-user-token`; **nenhum** `add-iam-policy-binding` de projeto para essa SA. Scheduler `v4-ads-mcp-meta-token-6h` com `0 */6 * * *` e `apos_criar` = pause.
  - deploy: serviço monta `/secrets/meta-token/token=meta-system-user-token:latest` e `META_SYSTEM_USER_TOKEN_FILE` no `--set-env-vars`, e **não** monta mais `META_SYSTEM_USER_TOKEN`; resync idem (via `--update-secrets` + env), com `META_SYSTEM_USER_TOKEN` em `JOB_SECRETS_RETIRADOS`; step `Update meta-token job image` **depois** do `Smoke test`, com `--command=/cnb/process/meta-token`, env `APP_ENV`, `META_HABILITADA`, `GCP_PROJECT_ID`, secrets `DATABASE_URL`, `META_APP_ID`, `META_APP_SECRET` (sem `JOB_SECRETS`).
  - `test_todo_job_recebe_os_campos_obrigatorios`: `v4-ads-mcp-meta-token` sai de `_JOBS` e ganha teste próprio `test_job_de_token_recebe_os_campos_de_config_rotacao` (compara com os obrigatórios de `ConfigRotacao`).
- [ ] **Step 2:** FAIL. **Step 3:** implementar. **Step 4:** `pytest tests/unit -q -k "bootstrap or deploy"` → PASS.
- [ ] **Step 5:** Commit `feat(ci): job de rotacao do token Meta no bootstrap e no deploy`.

### Task 7: Monitoramento — batimento e ausência

**Files:**
- Modify: `scripts/infra/monitoramento_defs/metricas.json`, `scripts/infra/monitoramento_defs/policies.json`, `tests/unit/test_monitoramento.py` (contagem 9 → 11)

- [ ] **Step 1:** Ajustar testes de contagem para 11 e adicionar `test_policy_de_ausencia_do_token_cabe_no_limite`: a condição `conditionAbsent` da policy nova tem `duration` ≤ `84600s` (23,5 h) e filtra a métrica nova.
- [ ] **Step 2:** FAIL. **Step 3:** métrica `meta_token_rodadas` (counter INT64, label `resultado`, filtro `resource.type="cloud_run_job" AND resource.labels.job_name="v4-ads-mcp-meta-token" AND jsonPayload.event="meta_token_rodada"`); policy "Meta: job de rotacao do token nao roda ha 23h30" com `conditionAbsent`, `duration: "84600s"`, `aggregations` `ALIGN_COUNT` 3600 s, canal `{CHANNEL}`. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(ci): alerta de ausencia do job de rotacao do token Meta`.

### Task 8: Resultado da sonda, docs e gate

Executada **depois** de a sonda rodar com o token real (ativação, passo 3). Sem token, o plano para aqui com Tasks 1–7 commitadas numa branch e PR aberto em rascunho.

- [ ] **Step 1:** Aplicar o que a sonda mediu: `ESCOPOS_TOLERADOS` (com data); se `oauth/*` só aceitar GET, ruling no ledger e ajuste em `renovar`/`revogar` com teste de que o logger `httpx` está em WARNING no job. Se o token antigo morrer na troca: **parar** e levar ao Wellington.
- [ ] **Step 2:** Docs: `docs/operacao/estado-atual.md` (o que mudou e a ativação), `docs/operacao/infra-setup.md` (job, SA, Scheduler, alerta), `docs/convencoes/nucleo.md` (Meta: token por arquivo, rotação). Não escrever no `findings-catalog.md` (F129 é do Wellington via `/findings-add`).
- [ ] **Step 3:** `D:/v4-ads-mcp/.venv/Scripts/python.exe scripts/check_pre_push.py` mudo → `$?` = 0.
- [ ] **Step 4:** Commit `docs(operacao): rotacao do token Meta`.

## Ativação (fora do código; cada linha com aval nominal)

Conforme o spec, seção "Ativação": token no BM → 3 secrets por arquivo → sonda → `bootstrap_projeto --apply` → merge/deploy → `monitoramento --apply` → execução manual do job → `scheduler jobs resume` → revogar o token antigo no BM.
