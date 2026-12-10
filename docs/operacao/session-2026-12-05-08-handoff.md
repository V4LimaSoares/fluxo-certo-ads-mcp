# Sessão 05–10/12/2026: handoff da rotação automática do token Meta (em produção) e da restrição de ativos

> Anterior: [`session-2026-12-04-handoff.md`](session-2026-12-04-handoff.md).
> Spec: [`2026-12-05-meta-token-rotacao-design.md`](../superpowers/specs/2026-12-05-meta-token-rotacao-design.md).
> Plano: [`2026-12-05-meta-token-rotacao.md`](../superpowers/plans/2026-12-05-meta-token-rotacao.md).

## Decisões do Wellington

1. **Manter o token do system user**, com validade de 60 dias, rotação automática e menor privilégio. A pesquisa comparou os modelos de token, e o token de usuário do sistema ficou.
2. **Gerar o token pela API, pedindo os 4 escopos.** A tela do BM trava as 32 permissões dos casos de uso, e casos de uso não se removem.
3. **Tolerar os 33 escopos e restringir os ativos** (menu de 08/12). A Meta ignorou o `scope=`, então o limite real vem dos ativos atribuídos ao system user.
4. **Ligar a Meta só depois da restrição de ativos** (menu de 08/12).
   - **Por quê:** o system user ainda é admin de 24 contas. Ligado agora, o resync reativaria no inventário 23 contas descomissionadas em 25/11.
5. **O Stories sai do system user da BM V4.** Os tokens passam a vir das BMs de JP e Cabedelo, por usuário do sistema de cada BM. O trabalho está na sessão separada "Restaurar a publicação de Stories".

## Entregue

| PR | O quê |
|---|---|
| #300 | WIF do deploy confia no **ID** do repo (`1228102735`), não no nome. Resolveu o deploy quebrado pela transferência para `V4LimaSoares/v4-ads-mcp` |
| #299 | Rotação do token (spec 05/12). Inclui: <ul><li>leitura do token por arquivo montado, com cache de 60 s;</li><li>job `v4-ads-mcp-meta-token` a cada 6 h;</li><li>conta de serviço própria;</li><li>alertas;</li><li>`scripts/gerar_token_system_user.py`;</li><li>sonda de renovação;</li><li>commit `60b6f32b`, que aplica o que a sonda mediu (escopos tolerados e `access_token` na revogação).</li></ul> |
| #301 | Processo `meta_token` no Procfile. O buildpack descarta tipo com hífen, e o guard `test_procfile_processos.py` cobre isso |

**Produção (08/12):**
- revisão `v4-ads-mcp-00009-7bk`, com `/health?deep=1` ok e 85 tools;
- secrets `meta-app-id`, `meta-app-secret` e `meta-system-user-token` na v2, subidos por arquivo, com hash conferido;
- `bootstrap_projeto --apply` criou a conta de serviço, o job e o agendamento;
- `monitoramento --apply` criou a métrica `meta_token_rodadas` e a policy "job de rotação não roda há 23h30";
- execução manual `v4-ads-mcp-meta-token-rnhh4`: `verificado`, 59 dias restantes;
- agendamento `v4-ads-mcp-meta-token-6h` **ativo**. A Meta segue **desligada** no produto.

## Medido nesta sessão

- **Pedido de aprovação:**
  - Neste BM, o `POST /{system-user}/access_tokens` não devolve token de primeira. Ele abre um **pedido** que outro admin de acesso total aprova em Configurações > Pedidos. Foi o Felipe Carvalho.
  - Enquanto o pedido está pendente, a API responde 400 "Unsupported request" ou 500 code=2. O pedido expira em 7 dias.
  - Depois de aprovado, **a mesma chamada devolve o token**, sem abrir pedido novo.
- **ID do system user:** o ID Graph é `122108089587337023`. O `61590110716028` é o ID da tela do BM.
- **Escopos:** a Meta **ignora `scope=`**. O token saiu com 33 escopos, os mesmos que o app tem no system user, e o `fb_exchange_token` mantém o conjunto. A renovação **não** pede aprovação: HTTP 200 e 60 dias.
- **Revogação:**
  - O `oauth/revoke` sem `access_token` responde 500 code=1, tanto com token real quanto com token falso.
  - Com `access_token` igual ao próprio token revogado, responde 200 `{success:true}`.
  - O token renovado sobrevive à revogação do antigo.
- **Buildpack:** o buildpack do Google lê o Procfile com `(?m)^(\w+):\s*(.+)$` (`pkg/entrypoint/procfile.go`). A linha `meta-token:` sumiu sem erro, e o job morreu com exit 1 e "Application exec likely failed", sem nenhuma linha de log.
- **Interruptor da Meta:** com o token configurado, o job roda a rotação **completa mesmo com `META_HABILITADA=false`**. O interruptor só pesa sem token.
- **Stories:**
  - Usava **token de página** do app V4 MDO Stories (`4419481288293195`), derivado do system user `v4-ads-mcp-integracao`. Esse token não expirava.
  - O "Anular tokens" de 07/12 o derrubou **em cascata e com atraso**: a última execução boa foi em 07/12 às 17h30, e a primeira falha em 08/12 às 08h.
  - O BM V4 tem um único system user, admin de 24 contas e 23 páginas.
- **Vazamento no n8n:** o n8n grava `meta_access_token` em texto puro nos dados de execução do Stories, porque o mascaramento de produção está desligado.
- **Transferência de app:** em BM cliente, "Apps > Adicionar" com ID de app de outra empresa **pede a transferência de dono** do app.

## Não medido

- A rodada agendada de 09/12 às 00h00: espera-se `verificado` e a v1 do secret desativada.
- A primeira renovação real (por volta de 07/01/2027) e a revogação do token B que vem em seguida.
- Se o Stories publica com os tokens das BMs dos clientes. Na sessão separada, o envio funcionou com vídeo de 790 KB e não publicou com o real, de 18,6 MB.

## Menores adiados

Da revisão final do #299:

- **Permissão de destruir versões:** o `secretVersionManager` permite destruir versões, e o spec manda só desabilitar. O mínimo seria um papel customizado com list, get, add e disable. Trade-off a decidir pelo Wellington.
- **Job e serviço podem divergir:** o job usa a versão habilitada mais nova; o alias `latest` do volume é a mais nova criada. Desabilitar à mão a mais nova faria os dois lerem valores diferentes.
- **Erro de rede sem batimento:** `httpx.HTTPError` ou `JSONDecodeError` no job cai como crash, sem batimento `falhou`. Ainda assim, a policy de job falho alerta.
- **Leitura do volume:** o `token.py` lê o volume de forma bloqueante e não guarda o último valor bom se o Secret Manager falhar por um instante.
- **Arquivo ilegível:** um `UnicodeDecodeError` na leitura do volume escapa como exceção crua; o spec manda tratar ilegível como `""`.
- **Comentários desatualizados:** a docstring e o comentário de `test_no_secrets_in_query_params` estão desatualizados.
- **Meta desligada:** com a Meta desligada, uma falha do Secret Manager faz o job sair com 1.

## Candidatos a finding (só o Wellington cataloga)

A numeração continua a do handoff de 04/12.

- **15. A Meta ignora `scope=` na geração do token de system user.** O script afirmava "token com os 4 escopos" sem medir. Corrigido no #299, que agora relata o `debug_token`. Família: não medido não é zero.
- **16. O `oauth/revoke` exige `access_token`.** Sem ele, a resposta é 500 code=1, que não diz o que falta. Família: afirmação sem probe; o contrato da Graph não está documentado.
- **17. A geração de token pede aprovação de um segundo admin, e a API não diz isso.** O erro "Unsupported request" esconde um pedido criado no BM. Quatro chamadas criaram quatro pedidos.
- **18. "Anular tokens" derruba em cascata, e com horas de atraso, os tokens de página derivados.** Ele pegou o Stories, que estava fora do inventário de impacto. Família: inventário que esquece quem consome de fora do repo.
- **19. O n8n grava token em texto puro no histórico de execuções.** Puxar `includeData` trouxe o token para o contexto. Família: segredo em artefato secundário.
- **20. O buildpack descarta em silêncio processo com hífen no Procfile.** O build passa, e o job falha sem log. Guard no #301. Família: regra sem mecanismo; build verde não prova processo.
- **21. O `META_HABILITADA=false` não segura a rotação quando há token.** O menu de aval do passo 5 descreveu o contrário e foi refeito antes de agir. Família: afirmação sem ler o código.

## Próxima sessão

1. **Conferir as rodadas agendadas** (00h00, 06h00, 12h00) e o resync das 06h00 com a Meta desligada.
2. **Stories**, na sessão separada: publicar com os tokens das BMs de JP e Cabedelo, medido no IG e no FB.
3. **Restrição de ativos do `v4-ads-mcp-integracao`:**
   - deixar só a conta de JP (papel de análise) e a página de JP (leitura);
   - feita pelo Wellington, no BM;
   - depois, conferir pela API.
4. **Ligar a Meta** (`vars.META_BUSINESS_ID=619664032237208`, `META_HABILITADA=true`, redeploy). Prova:
   - resync vendo só JP;
   - nenhuma revogação;
   - tool Meta real numa conversa nova.
5. **Limpeza:**
   - apagar os arquivos `stories-*` de `C:\temp`;
   - ligar o mascaramento das execuções no n8n;
   - revisar os 6 admins da BM V4.

## Atualização 10/12

**Decisões do Wellington:**

- Restringir os ativos do `v4-ads-mcp-integracao` a JP e Cabedelo.
- Ligar a Meta para a Cabedelo entrar no cadastro, e depois **desligar a sincronização de novo e descomissionar** as contas reativadas.
- **Manter o system user como Admin por ora**, como risco aceito.

**Feito:**

- **Restrição de ativos pela tela do BM.** O system user caiu de mais de 50 ativos para 13:
  - contas JP e Cabedelo com ANALYZE;
  - páginas e Instagram de JP e Cabedelo;
  - app V4 Ads MCP;
  - 2 domínios, 2 contas de WhatsApp e 2 contas de mensagens, que ficaram para decidir.
- **Meta ligada e desligada no mesmo dia:**
  - ligada pelo deploy `48650429054`;
  - resync manual `nnl8p`: **reativou 26 contas**, entre elas a Cabedelo, sem revogar nada;
  - `admin descomissionar --apply`: 24 contas, 0 grants;
  - desligada pelo deploy `48651814772`, revisão `00011-nhs`.
- **Cabedelo liberada no painel** pelo Wellington, e a leitura foi confirmada pela sessão "Verificação do dia".

**Medido:**

- O inventário Meta vem da parceria do BM (`client_ad_accounts` + `owned_ad_accounts`, em `src/meta_ads/partnership.py`), e não dos ativos do system user.
- Um system user **Admin** lê toda conta do BM, mesmo sem atribuição: a conta V4 Lima Soares e a Fardim responderam 200 depois de removidas dos ativos.
- O papel do system user não muda depois de criado: a tela "Editar informações" só permite mudar o nome e a função financeira.
- As tools Meta leem com `META_HABILITADA=false`. O interruptor controla só a etapa Meta do resync e a reconciliação.

**Erro desta sessão:** a página "Vagas JP" foi removida sem querer. A lista se deslocou depois de uma remoção e o clique pegou a linha errada. Dá para reverter em "Adicionar ativos".

### Candidatos a finding (continuação)

- **22. Restrição de ativos não limita system user Admin.** O token lê o BM inteiro. Família: guard mais estreito que a invariante (o controle aparente não é o controle real).
- **23. O inventário Meta vem da parceria do BM, não do alcance do system user.** Restringir ativos não muda o que o resync reativa. Família: afirmação sem probe, porque eu previ "o resync verá só JP" sem ler `partnership.py`.
- **24. Remoção em massa pela tela do BM desloca a lista.** Uma página ficou presa ao Instagram, a lista se deslocou e um clique removeu um ativo que não era o alvo. Família: ação destrutiva sem conferência por item. A conferência por diálogo pegou quase tudo, menos o clique que abriu o diálogo de outra linha.
