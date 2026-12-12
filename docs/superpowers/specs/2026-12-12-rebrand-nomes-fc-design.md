# Rebrand dos nomes internos: V4 → Fluxo Certo (frente 1)

Desenho curto, aprovado em conversa em 12/12/2026.

## Intenção

O produto deixou de ser da V4 em 25/11. O painel já se chama "Fluxo Certo Ads" (`src/web/templating.py`),
mas o código ainda carrega a marca de quem o Wellington deixou: classes `v4-*`, variáveis `--v4-*`,
atributos `data-v4-*`, arquivos `v4-*.css`/`v4-panel.js` e comentários/docstrings "V4 invariant", "gestor V4".
A frente 1 tira a marca **dos nomes**, sem mudar contrato nem aparência.

> **Correção (12/12, medida ao escrever o plano):** as descrições e schemas **servidos** pelas 85 tools já não
> citam V4, e isso já tem guard desde 25/11 (`test_paginas_publicas_sem_v4.py::test_descricoes_das_tools_sem_v4`).
> As menções em `src/mcp/tools/` estão em docstrings de módulo e comentários, que não são servidos. O PR 1 é
> limpeza de texto interno, sem mudança de comportamento.

## Objetivos

- Nenhum `v4-` / `--v4-` / `data-v4-` em `src/web`, `scripts`, `tailwind.config.js` e testes, fora das exceções.
- Nenhuma menção a "V4" como marca nas descrições das tools MCP, em comentários de `src/`, no `pyproject.toml`,
  no `AGENTS.md` e nos agentes de `.claude/agents` e `.codex/agents`.
- Um guard que impeça o prefixo antigo de voltar.

## Não-objetivos

- **Aparência:** a paleta (vermelho `#e50914`, dourado `#ffc02a`) e o layout ficam iguais. Paleta e logo da
  Fluxo Certo são frente própria, quando a identidade estiver definida (decisão do Wellington, 12/12).
- **Contratos:** serviço, URL, service accounts, jobs, secrets e a chave `com.v4company/bucket` mantêm o nome
  `v4-ads-mcp` (decisão do `CLAUDE.md`). Os cookies `v4_panel_session`, `v4_oauth_nonce`, `v4_attempted_email` e
  `v4_session_flash_token` também ficam: renomear derruba a sessão aberta e quebra login em andamento. A URL se resolve pelo domínio próprio (F67), em outra frente.
- **Histórico:** catálogo, handoffs, `_archive`, specs e planos antigos ficam como escritos.

## Anti-objetivos

- Painel com aparência diferente depois do PR 2 (seria sinal de classe trocada pela metade ou CSS não regenerado).
- Quebrar um nome de contrato por substituição cega (ex.: `v4-ads-mcp-meta-token` virar `fc-ads-mcp-meta-token`).
- O "invariante" perder o sentido: o texto novo tem que dizer **qual** regra é (moeda BRL, país BR, pt-BR,
  consentimento LGPD), não só trocar a palavra.

## Abordagens consideradas

- **A. Dois PRs em sequência (escolhida pelo Wellington).** PR 1: textos (comentários, `pyproject`, descrições
  das tools, agentes, `AGENTS.md`). PR 2: prefixo `v4-` → `fc-` (CSS, JS, templates, Tailwind, arquivos estáticos,
  snapshots, testes, `painel.md`), mais a remoção do logo órfão e o guard. Cada PR tem a sua prova, e o diff
  mecânico não esconde o texto que precisa de leitura.
- **B. Um PR só.** Um deploy a menos, mas as descrições das tools ficam enterradas em milhares de linhas mecânicas.
- **Descartada: os dois prefixos convivendo.** Só faz sentido quando alguém de fora depende dos nomes; nenhum
  cliente MCP vê classe CSS. Seria estado duplicado sem motivo.

## Decidido

- **Prefixo novo: `fc-`** (classes `fc-btn`, variáveis `--fc-red`, atributos `data-fc-action`, cores Tailwind
  `fc-red`/`fc-gray`, arquivos `fc-tailwind.css`, `fc-tokens.css`, `fc-base.css`, `fc-components.css`,
  `fc-help.css`, `fc-motion.css`, `fc-panel.js`).
- **Só os nomes**, mesma aparência.
- **Logo órfão** `src/web/static/logo/logo_v4_puro_round.svg` sai (nada o referencia; medido em 12/12).
- **Troca por script** com lista explícita de padrões e delimitação, não "localizar e substituir" cego. O script
  é ferramenta da execução, não entra no repositório.
- **Guard novo** (PR 2): teste que falha se `v4-`, `--v4-` ou `data-v4-` aparecer em `src/`, `scripts/`,
  `tailwind.config.js` ou `tests/`, com allowlist explícita e contada dos contratos que ficam (nomes que começam
  com `v4-ads-mcp`, `com.v4company/bucket`). O guard tem que falhar contra o código de antes da troca.

## Provas (definição de pronto)

- **PR 1:** gate verde e guard de texto verificado contra o código de antes; depois do deploy, a prova da linha
  "deploy" da definição de pronto (revisão servindo, `/health?deep=1`, uma leitura real).
- **PR 2:** gate verde, `tests/browser` verde, Tailwind regenerado no mesmo commit, guard verificado contra o
  código pré-troca; depois do deploy, clique em produção no painel (login, auditoria, matriz de acesso, ajuda) com
  a mesma aparência, e os arquivos `fc-*` servidos.

## Deixado para quem constrói

- A redação nova de cada "V4 invariant" (regra descrita pelo conteúdo: BRL, BR, pt-BR, LGPD, padrão PAUSED).
- A lista exata de padrões do script e a ordem dos passos do PR 2.
- Como regenerar os snapshots de `tests/unit/fixtures/acesso_snapshot/` (o mecanismo que os gerou).
- Pontos que citam os nomes de arquivo além dos templates: `src/web/middleware.py`, `src/web/routes/_shared.py`,
  `scripts/build_tailwind.py`, `scripts/check_tailwind_sync.py`, `scripts/tailwind-input.css`, `.github/workflows/ci.yml`.
