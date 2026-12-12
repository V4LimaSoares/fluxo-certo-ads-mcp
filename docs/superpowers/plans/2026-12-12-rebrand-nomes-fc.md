# Rebrand dos nomes internos V4 → Fluxo Certo — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** tirar a marca V4 dos nomes internos (textos no PR 1, prefixo `v4-` → `fc-` no PR 2) sem mudar contrato nem aparência.

**Architecture:** dois PRs em sequência a partir de `main`. Cada um começa por um guard que falha contra o código de hoje, depois a troca, depois a prova. A troca do PR 2 é feita por script com lista ordenada de padrões (ferramenta da execução, fica no scratchpad, não entra no repo).

**Tech Stack:** Python 3.13, pytest, Jinja2, Tailwind 3.4.17 gerado offline (`scripts/build_tailwind.py`, Node 24), Playwright (`tests/browser`).

**Spec:** `docs/superpowers/specs/2026-12-12-rebrand-nomes-fc-design.md`

## Fatos medidos em 12/12 (base do plano)

- As **85 descrições e schemas servidos** pelas tools **não contêm "V4"** (varredura de `all_tools()`; controle: 71 ocorrências de `DEFER` achadas pelo mesmo script). As menções a V4 em `src/mcp/tools/` estão em **docstrings de módulo e comentários**, que não são servidos. O desenho dizia o contrário; a Task 3 corrige o spec.
- Escopo do prefixo: **2.722** ocorrências de `v4-`/`--v4-`/`data-v4-` em **103 arquivos** de `src scripts tests tailwind.config.js .github`, fora os contratos.
- Formas além de `v4-`: `dataset.v4X` (10, em `v4-panel.js`), identificadores JS `v4Camel`/`_v4Camel`, variáveis de teste `V4_REGRAVAR_SNAPSHOT_ACESSO` e `V4_REGRAVAR_SCHEMAS`, ids `v4-mgr-`/`v4-acc-` (inclusive em `src/web/routes/_shared.py:201`).
- Contratos com `v4` no nome (ficam): tudo que começa com `v4-ads-mcp` (serviço, jobs, SAs, secrets, revisões, `v4-ads-mcp-meta-token`, `-resync`, `-backup`, `-migrate`, `-runtime`, `-deploy`, `-scheduler`), `v4-trafego` (nome de plugin de skills externo, `src/google_ads/competitor_analysis.py:83`), `com.v4company/bucket`, e os cookies `v4_panel_session`, `v4_oauth_nonce`, `v4_attempted_email`, `v4_session_flash_token`.
- Snapshots de acesso regravam com `V4_REGRAVAR_SNAPSHOT_ACESSO=1` (`tests/unit/test_acesso_templates_snapshot.py:36`); depois da troca a variável se chama `FC_REGRAVAR_SNAPSHOT_ACESSO`.
- Logo `src/web/static/logo/logo_v4_puro_round.svg`: nenhuma referência.

## Global Constraints

- Prefixo novo: **`fc-`** (`fc-btn`, `--fc-red`, `data-fc-action`, `dataset.fcAction`, `fcDropdownToggle`, `fc-tailwind.css`, `fc-panel.js`).
- **Mesma aparência**: nenhum valor de cor, espaço, fonte ou regra muda; só nomes.
- **Contratos não mudam** (lista em "Fatos medidos"). Ruling do plano: **os 4 cookies `v4_*` ficam** — renomear derruba a sessão aberta e quebra login em andamento, e só aparecem nas ferramentas do navegador. Custo se errado: o nome segue visível no DevTools; trocar depois é um PR pequeno.
- Histórico fica: `docs/operacao/findings-catalog.md`, `docs/operacao/session-*`, `docs/_archive/`, specs e planos antigos. **Migrations commitadas não se editam** (hook bloqueia).
- "V4" que é **fato histórico** fica (`MCC da V4`, `BM da V4`, conta `CA - V4 Lima Soares`, "desligamento da V4"). Sai o "V4" usado como **marca do produto ou da regra** ("V4 invariant", "gestor V4", "V4 Ads MCP", "V4 Company Design Tokens").
- Gate antes de todo commit, mudo e lendo o exit code (sem pipe antes do `&&`). Push, PR e merge só com aval nominal do Wellington, por menu, um por PR.

## Review Focus

1. **Substituição que atravessa contrato** (ex.: `v4-ads-mcp-meta-token` → `fc-...`): o job de rotação e o deploy quebrariam. Pinado pelo guard da Task 4, que exige que a allowlist de contratos continue presente **e contada**.
2. **Classe trocada num lado só** (template `fc-btn`, CSS ainda `.v4-btn`): elemento sem estilo. Pinado pela equivalência dos CSS (Task 5, passo 5) e por `tests/browser`.
3. **`data-v4-*` trocado no HTML e não no `dataset.v4X` do JS** (ou o inverso): botões param de responder sem erro. Pinado pela regra de troca de `dataset` (Task 5) e por `tests/browser` (confirmações).
4. **Tailwind não regenerado no mesmo commit**: CI barra no `git diff --exit-code`, mas localmente o painel perde utilitários. Pinado pela Task 5, passo 4.
5. **Cache do navegador servindo `v4-*.css` velho**: não acontece, porque a URL muda; a prova pós-deploy confere `/static/fc-tailwind.css` 200 e `/static/v4-tailwind.css` 404 (Task 6).

---

## PR 1 — textos (branch `chore/rebrand-textos`)

### Task 1: Guards dos textos

**Files:**
- Create: `tests/unit/test_sem_marca_v4.py`

**Interfaces:**
- Produces: `_arquivos_rastreados(raizes: tuple[str, ...]) -> list[Path]` (via `git ls-files`, excluindo o próprio arquivo de teste), reusado pela Task 4.

- [ ] **Step 1: Escrever os dois testes**

```python
def test_descricoes_servidas_nao_citam_v4() -> None:
    import_all_tools()
    achados = [t.name for t in all_tools()
               if re.search(r"\bV4\b", t.description + json.dumps(t.input_schema, ensure_ascii=False))]
    assert achados == []

def test_textos_nao_usam_v4_como_marca() -> None:
    # raízes: src scripts tests pyproject.toml AGENTS.md .claude/agents .codex/agents
    # proibido: \bV4\b, exceto linhas que casam _HISTORICO
    _HISTORICO = re.compile(r"\b(da|na|pela|pra|para a|ex-)\s+V4\b|V4 Lima Soares|v4company")
    ...
    assert violacoes == [], "\n".join(violacoes)
```

`violacoes` no formato `caminho:linha: texto`. `src/db/migrations/` fica fora (não se edita).

- [ ] **Step 2: Rodar e ver o estado de cada um**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_sem_marca_v4.py -v`
Expected: `test_descricoes_servidas_nao_citam_v4` PASS (fato medido); `test_textos_nao_usam_v4_como_marca` FAIL listando as ocorrências (~70 em `src`, mais `pyproject.toml`, `AGENTS.md`, agentes).

- [ ] **Step 3: Sabotagem do guard que passou de primeira**

Acrescentar temporariamente `" V4"` à descrição de `create_campaign` (`src/mcp/tools/create_campaign.py:138`), rodar o teste, ver FAIL com `['create_campaign']`, desfazer pelo Edit (nunca `git checkout`). Registrar no ledger.

### Task 2: Reescrever os textos

**Files:**
- Modify: os arquivos que a Task 1 lista (em `src/google_ads/`, `src/mcp/tools/`, `src/mcp/server.py`, `src/meta_ads/`, `src/auth/domain_check.py`, `src/config.py`, `src/db/repositories/meta_ad_accounts.py`, `src/web/templating.py`, `src/web/static/v4-tokens.css`, `src/web/static/v4-panel.js`, `scripts/`, `tests/`), `pyproject.toml`, `AGENTS.md`, `.claude/agents/*.md`, `.codex/agents/*.toml` (os dois diretórios em lockstep; os `.toml` são CRLF — preservar).

- [ ] **Step 1: Reescrever pelo conteúdo da regra**

| Hoje | Vira |
|---|---|
| `V4 invariant(s)` / `V4 BR-invariant` | `invariante(s) BR` (e, quando a linha já diz qual, só a regra: "moeda BRL", "país BR", "pt-BR", "consentimento LGPD", "status PAUSED no create") |
| `V4 = Brazil only` / `V4 is Brazilian` / `BR-only V4` | `o produto atende só o Brasil` |
| `gestor(es) V4` | `gestor(es)` |
| `V4 Ads MCP` (pyproject, AGENTS.md, agentes) | `Fluxo Certo Ads` |
| `V4 Company Design Tokens` | `Fluxo Certo Ads — design tokens` |
| `V4 playbook` / `Padrão V4` / `V4 skills` / `V4 tool` / `V4-focused` / `V4-specific` / `V4 manual apply` / `pós-batch V4` | o mesmo sem a marca ("playbook", "padrão", "skills de tráfego", "tool", "do produto", "aplicação manual", "pós-lote") |
| `(era "V4 Ads MCP" ate o desligamento da V4, 25/11/2026)` | manter o fato, que casa `_HISTORICO` ("da V4"); só ajustar se o guard reclamar |

Tests: só trocar texto de comentário/docstring; nenhum nome de teste muda neste PR.

- [ ] **Step 2: Rodar o guard**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_sem_marca_v4.py -v`
Expected: 2 passed.

### Task 3: Spec, gate, PR 1 e prova

- [ ] **Step 1: Corrigir o spec** — em `docs/superpowers/specs/2026-12-12-rebrand-nomes-fc-design.md`, Intenção e Objetivos: as descrições servidas já não citam V4 (medido 12/12); a prova do PR 1 passa a ser a da linha "deploy" da definição de pronto. Acrescentar os 4 cookies à lista de contratos que ficam.
- [ ] **Step 2: Gate** — `.venv/Scripts/python.exe scripts/check_pre_push.py`, mudo, ler o exit code. Expected: `All pre-push checks passed`, exit 0.
- [ ] **Step 3: Commit** — spec, plano, guard e textos: `docs(mcp): tira a marca V4 dos textos internos (frente 1, PR 1)`, mensagem por arquivo (`git commit -F`), trailer Co-Authored-By.
- [ ] **Step 4: Aval por menu** — "Aprovo push, PR e merge do PR 1". Sem aval, parar.
- [ ] **Step 5: Push, PR, CI do PR** — `gh run view <id> --json conclusion,jobs`. Expected: `test` success, `deploy` skipped.
- [ ] **Step 6: Merge e prova** — `gh pr merge --merge --delete-branch`; run do `main` com `test` e `deploy / deploy` success; revisão nova com 100%; `/health?deep=1` → `{"status":"ok","db":"ok","tools":85}`; uma leitura real (`get_campaign_performance` em `7862230676`, `LAST_7_DAYS`).

---

## PR 2 — prefixo `fc-` (branch `chore/rebrand-prefixo-fc`, cortada do `main` depois do merge do PR 1)

### Task 4: Guard do prefixo + capturas "antes"

**Files:**
- Modify: `tests/unit/test_sem_marca_v4.py`

**Interfaces:**
- Consumes: `_arquivos_rastreados` (Task 1).

- [ ] **Step 1: Capturas de referência** — antes de qualquer troca, pelo Claude in Chrome na sessão do painel em produção, capturar login, `/audit`, `/admin/access` e `/help`. Salvar no scratchpad. São o "antes" da prova de aparência.

- [ ] **Step 2: Escrever o teste**

```python
_PREFIXO_V4 = re.compile(
    r"(?:--|data-)?\bv4-[A-Za-z0-9_-]*|dataset\.v4[A-Z]\w*|\b_?v4[A-Z]\w*|\bV4_[A-Z_]+|\b_?v4_[a-z_]+"
)
_CONTRATOS = re.compile(r"^(v4-ads-mcp[\w-]*|v4-trafego[\w-]*|v4_panel_session|v4_oauth_nonce|v4_attempted_email|v4_session_flash_token)$")
_CONTRATOS_ESPERADOS = {"v4-ads-mcp", "v4-trafego", "v4_panel_session", "v4_oauth_nonce",
                        "v4_attempted_email", "v4_session_flash_token"}  # prefixo de cada família achada

def test_prefixo_v4_so_em_contratos() -> None:
    # raízes: src scripts tests tailwind.config.js .github
    # cada achado que NÃO casa _CONTRATOS é violação (caminho:linha:token)
    assert violacoes == []
    assert familias_de_contrato_achadas == _CONTRATOS_ESPERADOS  # allowlist contada: some uma, o teste avisa

def test_nenhum_arquivo_com_v4_no_nome() -> None:
    # git ls-files de src/web e scripts: nenhum caminho com "v4-" ou "_v4" no nome
    assert [p for p in arquivos if re.search(r"v4[-_]|_v4", p.name)] == []
```

A família de um achado é o token inteiro para os cookies, e `v4-ads-mcp`/`v4-trafego` para os demais.

- [ ] **Step 3: Rodar e ver falhar** — Expected: os dois FAIL; o primeiro lista ~2.700 achados, o segundo os 7 estáticos e o logo. Registrar as contagens no ledger.

### Task 5: Troca por script

**Files:**
- Rename (`git mv`): `src/web/static/v4-{tailwind,tokens,base,components,help,motion}.css` → `fc-*.css`; `src/web/static/v4-panel.js` → `fc-panel.js`
- Delete (`git rm`): `src/web/static/logo/logo_v4_puro_round.svg`
- Modify: todo arquivo rastreado em `src scripts tests tailwind.config.js .github`, mais `docs/convencoes/*.md`, `CLAUDE.md`, `README.md` e `AGENTS.md` (só as ocorrências do prefixo/nomes de arquivo)

- [ ] **Step 1: Script no scratchpad** — `rebrand_fc.py`, aplicado em ordem, por arquivo de texto (preservando LF/CRLF de cada arquivo; ler e gravar em bytes):

| # | Padrão | Vira |
|---|---|---|
| 1 | `\bv4-(tailwind\|tokens\|base\|components\|help\|motion)\.css` / `\bv4-panel\.js` | `fc-\1.css` / `fc-panel.js` |
| 2 | `--v4-` | `--fc-` |
| 3 | `data-v4-` | `data-fc-` |
| 4 | `dataset\.v4([A-Z])` | `dataset.fc\1` |
| 5 | `\b(_?)v4([A-Z])` | `\1fc\2` |
| 6 | `\bV4_REGRAVAR_` | `FC_REGRAVAR_` |
| 7 | `\bv4-(?!ads-mcp\|trafego)` | `fc-` |

Os cookies `v4_*` não casam nenhuma regra (underscore), de propósito. O script imprime contagem por regra e por arquivo.

- [ ] **Step 2: Rodar o script e conferir o que sobrou** — `git grep -n -E "v4" -- src scripts tests tailwind.config.js .github` deve listar só contratos, os cookies e o "não subir pra v4" do Tailwind (versão, não prefixo).
- [ ] **Step 3: Regravar snapshots** — `FC_REGRAVAR_SNAPSHOT_ACESSO=1 .venv/Scripts/python.exe -m pytest tests/unit/test_acesso_templates_snapshot.py -q`, depois rodar sem a variável. Expected: passa; o diff dos 10 `.html` em `tests/unit/fixtures/acesso_snapshot/` é só `v4`→`fc` (conferir com `git diff --word-diff=porcelain` que nenhuma palavra removida, depois de trocar `fc` por `v4`, difere da adicionada).
- [ ] **Step 4: Regenerar o Tailwind** — `.venv/Scripts/python.exe scripts/build_tailwind.py`. Expected: grava `src/web/static/fc-tailwind.css`.
- [ ] **Step 5: Equivalência da aparência** — para cada um dos 7 estáticos: `git show HEAD:src/web/static/v4-X` com `v4`→`fc` (mesmas regras 1–7) tem que ser **byte a byte igual** ao `fc-X` novo. Para o `fc-tailwind.css` regenerado vale o mesmo contra o `v4-tailwind.css` antigo. Qualquer diferença é classe trocada de um lado só: corrigir na origem, não no CSS.
- [ ] **Step 6: Guards** — `pytest tests/unit/test_sem_marca_v4.py -v`. Expected: 4 passed.

### Task 6: Gate, browser, PR 2 e prova

- [ ] **Step 1: Sabotagem** — pôr temporariamente `class="v4-btn"` num template e `--v4-x` no `fc-tokens.css`; rodar o guard; ver FAIL apontando as duas linhas; desfazer pelo Edit.
- [ ] **Step 2: Gate + browser** — `scripts/check_pre_push.py` (exit 0) e `.venv/Scripts/python.exe -m pytest tests/browser` (todos passam).
- [ ] **Step 3: Atualizar `docs/convencoes/painel.md`** se a Task 5 não cobriu algum nome (conferir `fc-tailwind.css`, `data-fc-action`, `--fc-*`, `fc-panel.js`).
- [ ] **Step 4: Commit** — `chore(design-system): prefixo v4- vira fc- (frente 1, PR 2)`, incluindo o CSS regenerado no mesmo commit.
- [ ] **Step 5: Aval por menu** — "Aprovo push, PR e merge do PR 2". Sem aval, parar.
- [ ] **Step 6: Push, PR, CI, merge** — mesma conferência da Task 3 (`gh run view --json conclusion,jobs`).
- [ ] **Step 7: Prova em produção** — revisão nova 100%; `/health?deep=1` ok; `GET /static/fc-tailwind.css` 200 e `GET /static/v4-tailwind.css` 404; Claude in Chrome nas mesmas 4 páginas da Task 4, capturas lado a lado com as do "antes" (mesma aparência), e um clique que usa `data-fc-action` (abrir o menu ou um diálogo de confirmação) funcionando.
- [ ] **Step 8: Fecho** — linha no `estado-atual.md` no próximo fecho (revisão, PRs, cookies que ficaram).
