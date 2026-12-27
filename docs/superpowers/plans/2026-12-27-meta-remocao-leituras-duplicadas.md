# Remoção das leituras Meta duplicadas — plano (parte 4 do complemento Meta)

**Objetivo:** tirar do catálogo as leituras Meta que o MCP oficial da Meta já faz, sem perder resposta que só a nossa dá.

**Spec:** [`2026-12-04-meta-complemento-do-oficial-design.md`](../specs/2026-12-04-meta-complemento-do-oficial-design.md), seções "Descontinuar", "Sondas" (4) e "Remoção".

**Situação:** plano escrito em 27/12/2026. Nada foi removido. A execução só começa com as condições de entrada abaixo cumpridas.

> Este repositório é público: nenhum número de conta de cliente (gasto, nome de campanha) entra aqui.

## Condições de entrada

1. **Token Meta renovado** (previsto para ~07/01/2027), com uma rodada do job `v4-ads-mcp-meta-token` em `verificado` depois da renovação e uma leitura Meta real. Assim uma falha de token não se confunde com a remoção.
2. **Paridade numérica** (Task 0), numa sessão com os dois MCPs conectados.

## Sonda 4: o que foi medido em 27/12

Leituras no MCP oficial, contas JP e Cabedelo. As nossas tools **não** foram chamadas, porque o Fluxo Certo Ads não estava conectado nesta sessão. O lado de cá da comparação é o contrato lido no código. Falta comparar os números lado a lado.

| Tool nossa | No oficial | Resultado |
|---|---|---|
| `meta_get_account_overview` | `ads_get_ad_entities`, `level=ad_account` | **Equivale.** Com `time_range` de 14 dias e `time_increment="7"`, os dois períodos vêm numa chamada. A variação percentual fica por conta do assistente. |
| `meta_get_campaign_performance` | idem, `level=campaign` | **Equivale.** Todas as métricas, inclusive `actions:onsite_conversion.messaging_conversation_started_7d`. |
| `meta_get_ad_set_performance` | idem, `level=adset` | **Equivale.** |
| `meta_get_ad_performance` | idem, `level=ad` | **Equivale.** `sort=amount_spent_descending` devolveu os anúncios em ordem de gasto. |
| `meta_get_performance_breakdown` | idem, com `breakdowns` | **Equivale** nos 4 cortes: `publisher_platform`, `impression_device`, `country` e `hourly_stats_aggregated_by_advertiser_time_zone`. Controle: `dimensao_bogus` foi recusada. O corte por hora também não traz `reach`. |
| `meta_get_budget_pacing` | `ads_get_ad_entities` | **Só os ingredientes.** Traz gasto e orçamento, mas não a média nem a projeção do mês. Ver "Diferenças". |
| `meta_get_creatives` | `ads_get_creatives` + `ads_get_creative_ads` | **Equivale no principal.** `ads_vinculados` sai de `ads_get_creative_ads`. Não existe `instagram_permalink_url`; vem `effective_instagram_media_id`. |
| `meta_get_ad_preview` | `ads_get_ad_preview` | **Equivale.** Devolveu link da prévia em 10 posicionamentos. O link não foi aberto. |
| `meta_get_change_history` | `ads_account_get_activity_logs` | **Equivale para "quem mudou o quê e quando".** Filtra por objeto e por categoria, e a janela passa dos nossos 30 dias. |
| `meta_get_pages` | `ads_get_ad_account_pages` + `ads_get_ig_accounts` | **Equivale com duas chamadas**, ligadas por `page_id`. |
| `meta_get_entities` | `ads_get_ad_entities` + `ads_get_errors` | **Não equivale por completo.** Falta `ad_review_feedback`, o motivo da reprovação de um anúncio. |

### Diferenças que quem lê o oficial precisa conhecer

- **Período sem entrega:** o oficial **omite** as métricas. A nossa dizia gasto 0. Campo ausente não é erro.
- **`null` continua existindo:** compra e lead não reportados vieram `null`, não zero. A perda prevista no spec não se confirmou nesses campos.
- **`ctr` vem como texto em porcentagem** (`"0,99%"`). A nossa devolvia fração.
- **Campo desconhecido não é recusado:** a chamada funciona e o aviso sai em `additional_info.unsupported_fields`. Já o corte desconhecido dá erro.
- **`budget_remaining` da campanha vem `0`** quando o orçamento está no conjunto. Isso não quer dizer verba esgotada: leia `daily_budget` no conjunto.
- **Ritmo do mês:** pedir `time_range` do dia 1 até ontem. `this_month` inclui o dia corrente e distorce a média.
- **Histórico:** o tipo do evento vem traduzido, sem o código. Não há tipo do objeto, e a hora vem só no fuso da conta. Traz também cobranças, então filtre por `event_category` ou `object_id`.
- **Páginas:** `ads_get_ad_account_pages` só lista Páginas que já anunciaram pela conta. Conta nova volta vazia; aí use `ads_get_pages_for_business`.
- **Alcance do conector:** o oficial usa o login pessoal do Wellington e enxerga também contas de ex-clientes (27 no total). `ads_get_ig_accounts` chamado para a JP devolveu perfis de outros clientes. O nosso gate por conta não vale lá: confira sempre o `ad_account_id`.

### Não medido

- Números iguais entre as duas fontes no mesmo período (Task 0). O oficial documenta que usa a atribuição do próprio conjunto, a mesma que a nossa pede.
- `image_url`: é campo aceito, mas nenhum dos criativos lidos o trouxe. São vídeo ou `SHARE`, então falta um criativo de imagem.
- Um anúncio reprovado de verdade: as duas contas não têm nenhum. `ads_get_errors` voltou vazio e a documentação dele exclui reprovação.
- `special_ad_categories`: o oficial só oferece `special_ad_category_country`.

## Decisão: `meta_get_entities` fica

O spec manda voltar ao Wellington o par sem equivalente. **Decisão dele, 27/12: remover 10 e manter `meta_get_entities`.** Ela é a única das 11 que responde algo fora do alcance do oficial. O catálogo vai de 85 para 75 tools, e ficam `entidades.py`, `moeda.py` e os testes delas.

`meta_get_budget_pacing` sai: a conta é gasto fechado ÷ dias fechados × dias do mês, e o oficial traz os ingredientes.

## Mapa da remoção

Medido numa cópia descartável do commit `2b756a7`, apagando os arquivos e rodando `mypy src` e os testes. `mypy src` passou. As quebras abaixo são só de teste.

**Apagar:**

- `src/mcp/tools/`: `meta_get_account_overview.py`, `meta_get_campaign_performance.py`, `meta_get_ad_set_performance.py`, `meta_get_ad_performance.py`, `meta_get_performance_breakdown.py`, `meta_get_budget_pacing.py`, `meta_get_creatives.py`, `meta_get_ad_preview.py`, `meta_get_change_history.py`, `meta_get_pages.py` e `_meta_performance.py`.
- `src/meta_ads/`: `account_overview.py`, `criativos.py`, `historico.py`, `pacing.py` e `paginas.py`.
- **Não** apagar `meta_get_entities.py`, `entidades.py` nem `moeda.py`.

**Símbolos que ficam sem leitor em `src/`:**

- `_meta_common.propriedades_de_janela_meta`
- `insights.parse_insights_row`, `Level`, `BREAKDOWN_META_PARAM` e as três listas `INSIGHTS_FIELDS_*` com seus níveis
- `metricas.metricas_sem_linha`
- `account_clock.resolve_meta_account_zone`

`scripts/probe_meta_combinacoes.py` importa `BREAKDOWN_META_PARAM`: copie a constante para o script, que é evidência de sonda.

**Não apagar (ainda têm leitor):**

- `insights.build_insights_call`: `meta_get_account_balance` e `alcance.py`, que o resync usa.
- `metricas.metricas_da_linha` e `CONTRATO_NA_DESCRIPTION`: `meta_get_account_balance`.
- `colecao.ler_colecao`: `regras.py`.
- `labels.py`: painel, saldo e `meta_list_my_ad_accounts`.
- `src/janelas.py`: lado Google.

**Testes que saem com o código:**

- unitários: `test_meta_account_overview`, `test_meta_overview_janelas`, `test_meta_performance_core`, `test_meta_ordenacao_sem_gasto`, `test_meta_datas_invalidas`, `test_meta_pacing`, `test_meta_historico`, `test_meta_get_change_history_tool`, `test_meta_get_creatives_tool`, `test_meta_get_pages`;
- integração: `test_meta_get_account_overview`, `test_meta_get_performance_breakdown`, `test_meta_get_performance_trio`.

**Testes a ajustar, sem apagar o arquivo:**

| Teste | O que muda |
|---|---|
| `test_tools_schemas`, `test_schemas_snapshot` | lista de tools e `fixtures/schemas_das_tools.json` |
| `test_leitura_audita_no_sucesso` | tirar as removidas da tabela; `test_executor_sem_opt_in_audita_sempre` perde o alvo |
| `test_medir_uso_tools` e `scripts/medir_uso_tools.py` | `VARIAS_LINHAS_POR_CHAMADA`; trocar o controle `meta_get_budget_pacing` por outra tool com mais de um ponto |
| `test_meta_metricas_guards` | alvos e piso (hoje 5 tools) medidos de novo |
| `test_meta_sort_server_side`, `test_meta_pagination_and_ranking`, `test_meta_paginacao_usa_url_completa` | manter o que testa construtor e paginador; tirar o que testa as tools de desempenho |
| `test_meta_tools_usam_fuso_da_conta`, `test_no_server_clock_in_google_tools` | listas de arquivos vigiados |
| `test_janelas` | manter o lado Google; tirar a comparação com `resolve_meta_date_window` |
| `test_meta_colecao_caracterizacao` | manter só o que cobre `ler_colecao`; se não sobrar caso, reescrever com `regras.py` |
| `test_painel_hora_e_textos` | lê `account_overview.py` do disco |
| `test_docs_links` | dois links no `findings-catalog.md` apontam para arquivos apagados: virar texto |

**Guard que perde o alvo não se afrouxa:** baixe o piso para o valor medido e prove com sabotagem que ele ainda falha.

**Documentação:** `docs/convencoes/nucleo.md` (contrato de métrica e padrão de breakdown), `estado-atual.md` (contagem e pendência), comentários em `get_performance_breakdown.py`, `janelas.py`, `reports.py`, `colecao.py` e `meta_ads/__init__.py`, e as descriptions que citam tool removida.

## Tarefas

### Task 0: paridade numérica (antes de qualquer código)

- [ ] Numa sessão com os dois MCPs, JP e Cabedelo, últimos 7 dias fechados: gasto, impressões, cliques, alcance e conversas iniciadas por conta, campanha, conjunto e anúncio, e os 4 cortes.
- [ ] Critério: iguais, salvo arredondamento. Divergiu, o par **não** é removido e volta ao Wellington.
- [ ] Rodar `scripts/medir_uso_tools.py --dias 30` para saber se algo ainda chama as removidas.

### Task 1: remoção, num PR só

- [ ] Apagar as tools, depois os módulos sem leitor, depois os símbolos. Refazer a busca de leitores a cada passo, incluindo `scripts/` e `tests/`.
- [ ] Ajustar testes, fixture e documentação conforme o mapa.
- [ ] `git grep` pelos nomes removidos: só podem sobrar em histórico (catálogo, specs, planos, handoffs).
- [ ] `check_pre_push.py` e `check_pre_push_full.py` (full sweep), rodados mudos, com `$?` lido.

### Task 2: entrega (merge com aval nominal)

- [ ] Merge só com o "pode" do Wellington para este PR: ele dispara deploy.
- [ ] Conferir a revisão servindo, `/health?deep=1` com a nova contagem e, em **sessão nova** (F140), uma leitura de cada tool Meta que ficou.
- [ ] Conferir o resync diário e o job `meta-token` seguintes.
- [ ] Atualizar `estado-atual.md`.

**Volta atrás:** `git revert` do PR e novo deploy. Não há migration nem dado apagado, e o `audit_log` das tools removidas continua lá.

## Riscos

- **Dependência do conector oficial:** sem ele, não há leitura de desempenho Meta. O token do servidor continua servindo saldo, segmentação, regras e localização.
- **Sessão aberta durante o deploy** ainda lista as tools removidas e recebe erro ao chamá-las. Basta abrir outra conversa.
