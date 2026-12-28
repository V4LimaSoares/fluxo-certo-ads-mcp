# Estado atual — Fluxo Certo Ads (repositório `v4-ads-mcp`)

> **Volátil por natureza** — o `CLAUDE.md` mantém um resumo de poucas linhas e aponta para cá.
> **Ao terminar uma sessão, atualize ESTE arquivo** e mantenha-o curto (teto prático: ~10 KB).
> **Trabalho que fechou sai daqui:** o defeito vai para o catálogo, a narrativa para o handoff ou o
> `_archive/`, e aqui fica uma linha. O recorte de 11 a 24/11 (projeto antigo) está em
> [`_archive/estado-atual-2026-11-11-a-11-24.md`](../_archive/estado-atual-2026-11-11-a-11-24.md).

> **Última sessão:** [`session-2026-12-05-08-handoff.md`](session-2026-12-05-08-handoff.md) — 05–10/12:
> **rotação automática do token Meta em produção** (#299, #301), WIF pelo ID do repo (#300). Token de 60
> dias com 33 escopos (a Meta ignora `scope=`). Ativos restritos a JP e Cabedelo (10/12); tools Meta leem, sincronização Meta desligada até limpar a parceria do BM.
> Ainda em 10/12: 5 bumps do Dependabot consolidados (#304), OAuth em Produção conferido e repositório
> renomeado para `fluxo-certo-ads-mcp`.
>
> **Depois do handoff (sem handoff próprio):** 12/12, frente 1 do rebrand: textos sem a marca V4 (#306)
> e prefixo `v4-` → `fc-` no CSS, JS e atributos (#307), com o guard `tests/unit/test_sem_marca_v4.py`.
> 15/12: a mensagem de permissão do Google Ads aponta o login conectado e não o MCC (#313), e a auditoria
> do planejador, do upload de conversões e do Customer Match grava o erro traduzido em vez da tupla crua
> do SDK (#314, #315). 23/12: 5 bumps do Dependabot consolidados (#316). 27/12: mais
> 6 bumps consolidados (#325, no lugar de #317 a #322).
>
> Antes: [`session-2026-12-04-handoff.md`](session-2026-12-04-handoff.md) — 04/12: Meta passa a
> complementar o MCP oficial; `meta_search_geolocation` em produção (#294).
>
> Antes: [`session-2026-11-30-handoff.md`](session-2026-11-30-handoff.md) — 26–30/11: resync conferido
> e conversões offline da MDO (n8n → Data Manager) tiradas do projeto antigo e do MCC da V4. O de 24–25/11
> (migração para `fluxo-certo-ads`, #283–#289) foi para
> [`_archive/handoffs/`](../_archive/handoffs/session-2026-11-24-25-handoff.md).

## Direção (desde 24/11)

- **O Wellington saiu da V4 Lima Soares & Co.** O projeto segue com ele, atendendo **um único cliente**:
  Mestre da Obra João Pessoa + Cabedelo (Google `7862230676`, Meta `act_27798855556414269`, BM
  `3771852976434166`). Não há mais clientes nem gestores da V4 como usuários.
- **Produto renomeado para "Fluxo Certo Ads"** (nome num global Jinja, `src/web/templating.py`). O
  repositório, os service accounts, os jobs e a chave de protocolo `com.v4company/bucket` mantêm o nome
  `v4-ads-mcp` de propósito (contrato com clientes MCP e com o `deploy.yml`). Desde 12/12 o código interno
  usa o prefixo `fc-` (#307); ficaram de propósito o apelido `v4-ads` dos snippets (prefixo
  `mcp__v4-ads__*` das skills) e os 4 cookies `v4_*`, contados por piso no guard `test_sem_marca_v4.py`.
- **Acesso:** a tabela `managers` é a única allowlist — sem trava de domínio desde #283.
- **Meta (decisão de 04/12):** o BM `619664032237208` ("V4 Lima Soares & Co") é do Wellington; a Meta
  volta com o system user e o token que já usava. Ela **complementa o MCP oficial** da Meta e não
  repete o que ele faz ([desenho](../superpowers/specs/2026-12-04-meta-complemento-do-oficial-design.md)).
  O token subiu em 08/12 (rotação automática, #299); a Meta segue desligada até a restrição de ativos
  do system user (decisão de 08/12).
- O "teste de 30 dias até 02/12" e a Fase 2B (soak de gestores) perderam o objeto com a saída dos
  gestores; ficam no arquivo.

## Produção — medido em 25/11 (linhas datadas quando atualizadas depois)

| | |
|---|---|
| Projeto GCP | **`fluxo-certo-ads`** (número `505452482961`), sem organização, owner e faturamento do Gmail |
| URL | **`https://v4-ads-mcp-505452482961.southamerica-east1.run.app`** — a única cadastrada no OAuth; o endereço alternativo `v4-ads-mcp-nbuw3bjhpq-rj.a.run.app` também responde, mas o login falha por ele |
| Revisão | `v4-ads-mcp-00020-tl9`, 100% (CI + deploy `52191554291`, commit `5c8ecaee`, 27/12 21:06 BRT: #325 — google-auth-oauthlib, protobuf, google-api-core, idna, pyyaml e a action `google-github-actions/auth`). Lido no log do deploy. Prova em 27/12 à noite, depois do deploy, na conta `7862230676`: `get_campaign_performance` e `run_gaql` devolveram dados reais, e o dry-run de `update_campaign_budget` saiu `dry_run`, sem nada aplicado. As respostas não trazem a revisão (inferida do log). **Não medido:** escrita real (o preview não envia mutação ao Google) e o smoke autenticado do `/mcp` (F186). A cadeia desde 10/12: `00012-9lr` (#304, bumps do Dependabot), `00013-868` (#305, docs), `00014-2r2` (#306), `00015-bsd` (#307), `00016-fk5` (#313), `00017-qp2` (#314), `00018-9rl` (#315), `00019-9tb` (#316), `00020-tl9` (#325). Prova do #307: assets `fc-*` 200, `v4-tailwind.css` 404, login e ajuda iguais às capturas de antes, clique real no "Copiar"; as páginas logadas não foram clicadas (cobertas pela equivalência byte a byte do CSS) |
| Saúde | `/health?deep=1` ok (`db: ok`, 85 tools, medido pelo smoke do deploy em 27/12 na `00020-tl9`); `/mcp` sem token → 401 |
| Repositório | **`V4LimaSoares/fluxo-certo-ads-mcp`** (renomeado de `v4-ads-mcp` em 10/12; ID `1228102735`, no qual o WIF confia, então o deploy não mudou) |
| Google Ads API | nível **Básico** (15.000 ops/dia) no projeto; medido com `plan_keyword_ideas` real |
| Login-customer-id | **`7862230676`** (a própria MDO, acesso direto do Gmail) — **provisório**, sem MCC próprio |
| Admin | `wellington.ribeiro.eng@gmail.com` (`bootstrap-admin`, audit `cli_bootstrap_admin`) |
| OAuth | cliente web do projeto novo; marca **não verificada**; app **"Em produção"** (Externo, 2 usuários), **conferido em 10/12** na tela de consentimento — sem o prazo de 7 dias do modo Teste |
| Agendamentos | **`v4-ads-mcp-meta-token-6h` ligado em 08/12** (rotação do token Meta; execução manual `rnhh4`: `verificado`, 59 dias); e os dois de 25/11 ligados: `v4-ads-mcp-backup-weekly` (25/11, backup manual provado: 13 tabelas, audit 12853) e `v4-ads-mcp-resync-daily` (25/11, depois de uma rodada sem aplicar com exit 0: audits 12931–12935). Primeira rodada agendada aplicando, em 26/11 às 06:00 BRT (`v4-ads-mcp-resync-rz4c4`, audits 12936–12940): sucesso, 1 conta Google, nada adicionado, removido ou com `bumped`, Meta `{desligada: true}` e `conexoes_a_revogar=0` |
| Escopo | **1 conta Google** (`7862230676`) e **2 Meta** (JP `act_27798855556414269` e Cabedelo `act_1792928835110525`, liberada em 10/12) ativas; 24 Meta descomissionadas de novo em 10/12 (o resync com a Meta ligada as reativou); 23 + 25 descomissionadas em 25/11 (`cli_decommission`, 48 linhas `*_access_cleanup`); **medido em 15/12:** 2 admins ativos (`wellington.ribeiro.eng@gmail.com` e `v4limasoares@gmail.com`, este criado em 10/12), cada um com 1 grant Google e 2 Meta, e 2 conexões OAuth vivas, uma de cada; os 6 `@v4company` seguem inativos sem grants |
| Meta | **sincronização desligada** (`META_HABILITADA=false`, `vars.META_BUSINESS_ID=619664032237208`): as **tools Meta leem** normalmente; o que para é a etapa Meta do resync e a reconciliação. **Não religar antes de limpar a parceria do BM:** o inventário vem de `client_ad_accounts` + `owned_ad_accounts` do BM, não dos ativos do system user (medido 10/12: 26 contas reativadas). Os 3 secrets na **v2** desde 08/12 (token do system user de 60 dias, vence ~06/02/2027, renovação automática ~07/01). **O job de rotação roda mesmo com a Meta desligada** (o interruptor só pesa sem token). **Risco aceito (10/12):** o `v4-ads-mcp-integracao` é **Admin** do BM e o token lê toda conta do BM, mesmo as que saíram dos ativos dele (medido: 200); o papel não muda depois de criado (a tela só edita nome e função financeira). Ativos atribuídos: contas JP e Cabedelo em ANALYZE, páginas e Instagram de JP e Cabedelo, app V4 Ads MCP, 2 domínios, 2 WhatsApp, 2 contas de mensagens |
| Alertas | canal do Gmail + uptime + 3 métricas + **6 policies** (+ `meta_token_rodadas` e "job de rotação não roda há 23h30", 08/12) (IDs no `infra-setup.md`), versionados em `scripts/infra/monitoramento_defs/`; e-mail do job falho forçado **chegou** (confirmado pelo Wellington em 25/11) |
| Conversões offline | fora deste repo: n8n `LW6C5uJNEytDfp07` (Casador, versão `ca23ac9a`) → Data Manager API, login `7862230676`. Acesso provado com `validateOnly` em 30/11; **envio agendado medido em 10/12**: último envio `loc-24068`, 09/12 às 09h00, status `ok` (depois da data em que a credencial cairia em modo Teste). **Medido em 12/12:** o Casador usa só a credencial `Data Manager wellington.eng` (a `Google Ads MDO JP` não existe mais), e o cliente OAuth dela é deste projeto (requisições 2xx em `datamanager.googleapis.com` no Monitoring do `fluxo-certo-ads` em 01, 02, 07 e 09/12). Os dois 403 de 01/12 caem em 30/11 22:50–23:10 BRT, a janela dos testes manuais. A tabela `lPVrJI8vZD5be2c4` tem 4 linhas desde 30/11, todas `ok`, nenhuma `rejeitada`; a `loc-22737` aparece como 1 conversão de R$ 300 em 06/11 na ação `7628619509`. O n8n guarda só ~34 h de execuções |
| Banco | o mesmo Supabase (Session Pooler `:5432`), 11 migrations, `audit_log` íntegro |
| Catálogo | até **F215** (~6.400 linhas, 631 KB); 24 candidatos sem catalogar: 10 no handoff de 24–25/11, 2 no de 30/11, 2 no de 04/12 e 10 no de 05–10/12 |

**Projeto antigo `v4-ads-mcp` (`299432068772`):** dentro da organização `v4company.com`, faturamento
**desligado em 24/11 às 21:30 BRT** pela própria conta `@v4company.com` (log de auditoria), serviço 503.
Os backups de `gs://v4-ads-mcp-backups` e o Secret Manager de lá ficaram inacessíveis.

## Decision gates abertos

Nenhum. Os quatro de 25/11 fecharam no mesmo dia:

1. **Reconciliação com login-customer-id de conta:** o inventário passou a ser só a MDO, por
   descomissionamento explícito (#289, `admin descomissionar`), em vez de subir o teto de segurança.
   Uma conta que voltar ao alcance é reativada pelo resync, e os grants voltam pelo botão de restaurar
   churn do painel. O resync roda com as três travas ligadas.
2. **Backup:** corrigido (#286) e ligado.
3. **Grants do Gmail:** só a MDO, nos dois lados.
4. **Gestores `@v4company`:** os 6 inativos. As 5 conexões OAuth vivas foram revogadas
   (`cli_revoke_inactive_connections`). Desde #289:
   - desativar no painel revoga também as conexões;
   - a convergência diária revoga as que sobrarem;
   - o fallback de credencial do job ignora gestor desativado.

## Próximo trabalho (em ordem)

1. **Gestor `v4limasoares@gmail.com`** (admin, Google conectado em 15/12, usado pelo Muse): as leituras
   Google dele recebem `PERMISSION_DENIED` porque esse login não é usuário da conta `7862230676` no Google
   Ads (medido em `customer_user_access`: só `mestredaobrajp@` e `wellington.ribeiro.eng@`, sem convite
   pendente). Destrava convidando o e-mail na conta, ou usando a sessão do `wellington.ribeiro.eng@`.
   As tools Meta dele funcionam (token compartilhado).
2. **Meta** (ordem no [handoff de 05–10/12](session-2026-12-05-08-handoff.md)):
   1. Limpar a parceria do BM V4 (tirar as contas de ex-clientes) e só então `META_HABILITADA=true`.
      Feito em 10/12: Stories fora do system user, restrição de ativos, Cabedelo liberada.
   2. Sondas 1 (`meta_search_geolocation`) e 3 (`meta_get_ad_rules`, na `main` desde 04/12, #296) do
      [desenho](../superpowers/specs/2026-12-04-meta-complemento-do-oficial-design.md): sem registro de que
      rodaram.
   3. Partes 3 e 4: WhatsApp da Página (depois da sonda 2) e remoção das 11 leituras duplicadas (depois
      da sonda 4).
3. **Domínio próprio** na frente do Cloud Run (F67) — pré-requisito da verificação de marca do OAuth
   com redirect em domínio autorizado; o Básico já saiu sem ele.
4. **`oauthlib` 4.0.0 → 4.0.1** (CVE-2026-49272, no servidor do fluxo `device_code`; aqui ela entra só como
   dependência do `google-auth-oauthlib`).
5. Pendências menores da migração: M1/M5/M6 do bootstrap; logo definitivo no lugar da marca "FC" (o cabeçalho do painel ainda diz "Ads MCP" ao lado do logo);
   revisar privacidade e termos (rascunho; a verificação de marca usa as páginas da Vercel em
   `www.fluxocerto.dev.br`).

## Pendências que dependem do Wellington

- n8n: ver na interface se `MO-TEMP-OCI-validateOnly-login` e `MO-Casador-DataManager-TEST` estão
  inativos (o MCP do n8n não os encontra); e se a instância Evolution `Wellington Ribeiro V4`, por onde
  saem os alertas, continua sua.
- Search Console: verificar `fluxocerto.dev.br` com o Gmail (TXT no Registro.br) — a verificação de
  marca recusou por isso em 25/11.
- **Meta:**
  - **limpar a parceria do BM V4** antes de religar a sincronização Meta;
  - reduzir a leitura as permissões das páginas e Instagram de JP e Cabedelo; decidir domínios, WhatsApp
    e contas de mensagens que ficaram no system user; decidir se a página "Vagas JP" (removida por engano
    em 10/12) volta;
  - para o token ler só JP e Cabedelo: system user novo com papel Funcionário (o atual é Admin, fixo);
  - **Stories (n8n):** tokens vindos das BMs de JP (`3771852976434166`) e Cabedelo; ligar o mascaramento
    das execuções (hoje o token fica em texto puro no histórico); os tokens do Stories não expiram e não
    têm rotação;
  - **"Anular tokens" no `v4-ads-mcp-integracao` derruba o token do MCP** e, em cascata, todo token de
    página derivado dele;
  - gerar token desse system user pede aprovação de outro admin de acesso total (Configurações > Pedidos);
  - o app `1522411803012799` é do BM do Wellington (confirmado em 05/12); revisar os 6 admins do BM.
- MCC próprio; pedir à V4 que desvincule a MDO do MCC `6436352492` **depois** de o acesso próprio
  valer (o Google já vale, direto).
- O que fazer com o projeto antigo `v4-ads-mcp` (parado) e com o app Meta "V4 MDO Stories"
  (`4419481288293195`).
- Assinatura do Google AI Pro do Gmail (plano da Jio, terminou em 24/11) — fora do projeto.

## Findings abertos

| ID | o que é |
|---|---|
| **F180** | em parte, provavelmente para sempre — o Google aceita operação impossível em vez de errar: leia `efeito` e `changed_count` |
| **F185** | `recommendation_subscription`: 4 de 11 opacos — limitação da API |
| **F187** | resumo no topo × detalhe embaixo — 4 instâncias |
| **F214** | log `conversion_upload_executed` diz `success` num upload 100% recusado quando o audit não pega conexão |
| **F186** | smoke autenticado do `/mcp` desarmado no pipeline (`SMOKE_MCP_BEARER`) |
| — | candidatos a finding desta sessão (só o Wellington cataloga, `/findings-add`): ver os handoffs de [24–25/11](../_archive/handoffs/session-2026-11-24-25-handoff.md) , de [30/11](session-2026-11-30-handoff.md) , de [04/12](session-2026-12-04-handoff.md) e de [05–10/12](session-2026-12-05-08-handoff.md) |

O defeito de cada finding está no [catálogo](findings-catalog.md). 🔑 A lição que atravessa todos:
**existia a regra e não existia o mecanismo**.
