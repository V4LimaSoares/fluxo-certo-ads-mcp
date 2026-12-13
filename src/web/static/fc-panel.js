/* Comportamento do painel Fluxo Certo Ads.
 *
 * Existe pra que a CSP possa rodar sem `script-src 'unsafe-inline'`: todo
 * handler que antes vivia em atributo (onclick/oninput/onchange/hx-on) virou
 * listener delegado no document, acionado por atributos `data-fc-*`.
 *
 * Delegar tambem conserta uma classe de bug estrutural: fragmento devolvido
 * por rota HTMX nao precisa mais re-emitir o handler pra continuar funcionando
 * depois do swap (era o F74).
 *
 * Guard: tests/unit/test_frontend_a11y_guards.py falha se voltar atributo
 * inline em template, e se algum data-fc-action usado nao existir aqui.
 */

// ---------------------------------------------------------------- utilidades

function showToast(message, kind) {
  kind = kind || 'success';
  const region = document.getElementById('fc-toast-region');
  if (!region) return;
  const toast = document.createElement('div');
  toast.className = 'fc-toast fc-toast--' + kind;
  // Erro interrompe a leitura; sucesso entra na fila educada.
  toast.setAttribute('role', kind === 'error' ? 'alert' : 'status');
  toast.textContent = message;
  region.appendChild(toast);
  setTimeout(() => {
    toast.classList.add('is-leaving');
    setTimeout(() => toast.remove(), 200);
  }, 3500);
}

// API publica: openConfirm({ title, message, okLabel, kind, onConfirm })
function openConfirm(opts) {
  const dlg = document.getElementById('fc-confirm-dialog');
  if (!dlg) return;
  document.getElementById('fc-confirm-title').textContent = opts.title || 'Confirmar?';
  document.getElementById('fc-confirm-message').textContent = opts.message || '';
  const okBtn = dlg.querySelector('[data-confirm-ok]');
  okBtn.textContent = opts.okLabel || 'Confirmar';
  okBtn.className = 'fc-btn fc-btn--small fc-btn--' + (opts.kind || 'danger');
  okBtn.onclick = () => { dlg.close(); if (opts.onConfirm) opts.onConfirm(); };
  dlg.querySelector('[data-confirm-cancel]').onclick = () => dlg.close();
  dlg.showModal();
}

// Contentor de scroll mais proximo (ou null). `overflow-x: auto` obriga o eixo
// Y a virar auto tambem, entao QUALQUER scroller na linhagem clipa um menu
// absoluto — foi o que manteve /admin/managers fora do .fc-table-wrap ate aqui.
function fcScrollerAncestral(el) {
  let no = el.parentElement;
  while (no && no !== document.body) {
    const estilo = getComputedStyle(no);
    if (/(auto|scroll|hidden)/.test(estilo.overflowX + estilo.overflowY)) return no;
    no = no.parentElement;
  }
  return null;
}

// Solta o menu do fluxo do scroller: em `fixed` o bloco de contencao vira o
// viewport, entao nada mais o clipa. As coordenadas saem do rect do gatilho e
// sao grampeadas na tela (medido em 375px: o menu ia parar em left=711, fora
// de um scroller que termina em 320; grampeado cai em 187..367).
function fcDesancorarMenu(dd) {
  const menu = dd.querySelector('.fc-dropdown__menu');
  const gatilho = dd.querySelector('.fc-dropdown__trigger');
  if (!menu || !gatilho || !fcScrollerAncestral(gatilho)) return;
  menu.classList.add('is-detached');
  const r = gatilho.getBoundingClientRect();
  const folga = 8;
  const largura = menu.offsetWidth;
  const esquerda = Math.min(
    Math.max(folga, r.right - largura),
    Math.max(folga, document.documentElement.clientWidth - largura - folga),
  );
  menu.style.top = r.bottom + 4 + 'px';
  menu.style.left = esquerda + 'px';
}

function fcReancorarMenu(dd) {
  const menu = dd.querySelector('.fc-dropdown__menu');
  if (!menu) return;
  menu.classList.remove('is-detached');
  menu.style.top = '';
  menu.style.left = '';
}

function fcDropdownToggle(id) {
  const dd = document.getElementById(id);
  if (!dd) return;
  const isOpen = dd.classList.toggle('is-open');
  dd.querySelector('.fc-dropdown__trigger').setAttribute('aria-expanded', String(isOpen));
  if (!isOpen) {
    fcReancorarMenu(dd);
    return;
  }
  fcDesancorarMenu(dd);
  const fechar = () => {
    dd.classList.remove('is-open');
    dd.querySelector('.fc-dropdown__trigger').setAttribute('aria-expanded', 'false');
    fcReancorarMenu(dd);
    document.removeEventListener('click', closeOnOutside);
    document.removeEventListener('scroll', fechar, true);
  };
  // O menu segue filho do .fc-dropdown mesmo destacado (so a posicao mudou),
  // entao contains() continua cobrindo cliques dentro dele.
  const closeOnOutside = (e) => {
    if (!dd.contains(e.target)) fechar();
  };
  setTimeout(() => document.addEventListener('click', closeOnOutside), 0);
  // Menu destacado nao acompanha o scroll (esta em fixed), entao fecha junto —
  // capture:true porque `scroll` de elemento nao borbulha.
  document.addEventListener('scroll', fechar, true);
}

function fcToggleRow(rowId) {
  const row = document.getElementById(rowId);
  const detail = document.getElementById(rowId + '-detail');
  if (!row || !detail) return;
  row.classList.toggle('is-open');
  detail.classList.toggle('is-open');
  row.setAttribute('aria-expanded', String(row.classList.contains('is-open')));
}

function toggleDrawer() {
  const drawer = document.getElementById('mobile-drawer');
  if (!drawer) return;
  const isOpen = drawer.classList.toggle('is-open');
  drawer.setAttribute('aria-hidden', String(!isOpen));
  document.querySelector('.fc-header__hamburger')?.setAttribute('aria-expanded', String(isOpen));
  document.body.style.overflow = isOpen ? 'hidden' : '';
  // Contem o Tab: o resto da pagina fica inerte enquanto a gaveta esta aberta.
  for (const el of [document.querySelector('header'), document.querySelector('main'), document.querySelector('footer')]) {
    if (el) el.inert = isOpen;
  }
  if (isOpen) {
    window._fcDrawerReturnFocus = document.activeElement;
    document.querySelector('.fc-drawer__panel a, .fc-drawer__panel button')?.focus();
  } else {
    window._fcDrawerReturnFocus?.focus();
    window._fcDrawerReturnFocus = null;
  }
}

async function copiarTexto(el) {
  const origem = el.dataset.fcCopyFrom;
  const texto = origem
    ? (document.querySelector(origem)?.innerText ?? '')
    : (el.dataset.fcCopyText ?? '');
  try {
    await navigator.clipboard.writeText(texto);
  } catch {
    // Contexto inseguro ou permissao negada — avisa em vez de falhar calado.
    showToast('Não foi possível copiar. Selecione e copie manualmente.', 'error');
    return;
  }
  showToast(el.dataset.fcCopyToast || 'Copiado!', 'success');
  const rotulo = el.dataset.fcCopiedLabel;
  if (rotulo) {
    const original = el.textContent;
    el.textContent = rotulo;
    setTimeout(() => { el.textContent = original; }, 2000);
  }
}

// ------------------------------------------------------------------- filtros

/** Filtro de linhas de tabela por atributos data-* na <tr>.
 *  Controles: [data-fc-filter="<seletor da tabela>"] com
 *    - data-fc-filter-fields="a,b"  -> texto, casa substring em qualquer campo
 *    - data-fc-filter-field="x"     -> select, casa exato ("all" = sem filtro)
 */
function aplicarFiltroDeTabela(seletorTabela) {
  const tabela = document.querySelector(seletorTabela);
  if (!tabela) return;
  const controles = [...document.querySelectorAll(`[data-fc-filter="${seletorTabela}"]`)];
  for (const tr of tabela.querySelectorAll('tbody tr')) {
    const visivel = controles.every((c) => {
      const v = (c.value || '').toLowerCase().trim();
      if (c.dataset.fcFilterFields) {
        if (!v) return true;
        return c.dataset.fcFilterFields
          .split(',')
          .some((campo) => (tr.dataset[campo.trim()] || '').toLowerCase().includes(v));
      }
      const campo = c.dataset.fcFilterField;
      return !campo || v === 'all' || (tr.dataset[campo] || '') === c.value;
    });
    tr.style.display = visivel ? '' : 'none';
  }
}

/** Matriz de acessos: filtra COLUNAS por gestor e LINHAS por conta.
 *  Estrutura distinta o bastante da tabela simples pra ter caminho proprio. */
function aplicarFiltroDaMatriz() {
  const gestor = (document.querySelector('[data-fc-matrix-filter="manager"]')?.value || '').toLowerCase();
  const conta = (document.querySelector('[data-fc-matrix-filter="account"]')?.value || '').toLowerCase();

  document.querySelectorAll('th[data-manager-email]').forEach((th) => {
    const visivel = !gestor || th.dataset.managerEmail.includes(gestor);
    th.style.display = visivel ? '' : 'none';
    const col = Array.from(th.parentNode.children).indexOf(th);
    document.querySelectorAll('tbody tr').forEach((tr) => {
      const cell = tr.children[col];
      if (cell) cell.style.display = visivel ? '' : 'none';
    });
  });

  document.querySelectorAll('tbody tr[data-account-name]').forEach((tr) => {
    const visivel = !conta
      || tr.dataset.accountName.includes(conta)
      || tr.dataset.accountId.includes(conta);
    tr.style.display = visivel ? '' : 'none';
  });
}

// -------------------------------------------------- despacho de acoes (click)

const ACOES = {
  'drawer-toggle': () => toggleDrawer(),
  'dropdown-toggle': (el) => fcDropdownToggle(el.dataset.fcTarget),
  // Link ou botao dentro da linha (ex.: "Detalhe") navega em vez de expandir —
  // substitui o antigo onclick="event.stopPropagation()" no proprio link.
  'row-toggle': (el, e) => {
    if (e && e.target.closest('a, button')) return;
    fcToggleRow(el.dataset.fcTarget);
  },
  'dialog-open': (el) => document.getElementById(el.dataset.fcTarget)?.showModal(),
  'dialog-close': (el) => document.getElementById(el.dataset.fcTarget)?.close(),
  copy: (el) => copiarTexto(el),
  confirm: (el) => openConfirm({
    title: el.dataset.fcConfirmTitle,
    message: el.dataset.fcConfirmMessage,
    okLabel: el.dataset.fcConfirmOk,
    // Todo confirm do painel e destrutivo (revogar conexao, revogar sessao).
    kind: 'danger',
    onConfirm: () => {
      // F75: o `target` do htmx.ajax resolve via querySelector — nada de
      // "closest tr" aqui. Sem alvo, swap:"none".
      // Sem `source` o htmx para em htmx:targetError e nao envia nada.
      const opts = { source: el, swap: el.dataset.fcSwap || 'none' };
      if (el.dataset.fcTarget) opts.target = el.dataset.fcTarget;
      // Recarregar depois da acao e responsabilidade da ROTA, via HX-Refresh.
      htmx.ajax('POST', el.dataset.fcPost, opts);
    },
  }),
};

document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-fc-action]');
  if (!el) return;
  const acao = ACOES[el.dataset.fcAction];
  if (acao) acao(el, e);
});

// Linha expansivel tambem responde a teclado (Enter/Espaco).
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  const el = e.target.closest?.('[data-fc-action="row-toggle"]');
  if (!el) return;
  e.preventDefault();
  fcToggleRow(el.dataset.fcTarget);
});

// ------------------------------------------------ despacho de input / change

function aoFiltrar(e) {
  const el = e.target;
  if (el.dataset?.fcFilter) aplicarFiltroDeTabela(el.dataset.fcFilter);
  if (el.dataset?.fcMatrixFilter) aplicarFiltroDaMatriz();
}
document.addEventListener('input', aoFiltrar);
document.addEventListener('change', (e) => {
  aoFiltrar(e);
  if (e.target.dataset?.fcAutosubmit !== undefined) e.target.form?.submit();
});

// Envio unico: desabilita o botao DEPOIS que o submit valido saiu.
document.addEventListener('submit', (e) => {
  if (e.target.dataset?.fcSubmitOnce === undefined) return;
  const btn = e.target.querySelector('button[type=submit]');
  if (btn) setTimeout(() => { btn.disabled = true; }, 0);
});

// Voltar pelo historico (bfcache) reabilita botoes travados pelo submit-once.
window.addEventListener('pageshow', (e) => {
  if (!e.persisted) return;
  document.querySelectorAll('form button[type=submit][disabled]').forEach((b) => { b.disabled = false; });
});

// Escape fecha a gaveta.
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  const drawer = document.getElementById('mobile-drawer');
  if (drawer?.classList.contains('is-open')) toggleDrawer();
});

// ------------------------------------------------------------- ganchos HTMX

document.addEventListener('DOMContentLoaded', () => {
  // HX-Trigger: {"toast": {"message": "...", "kind": "success"}}
  document.body.addEventListener('toast', (e) => showToast(e.detail.message, e.detail.kind));
  // Requisicao que falha (4xx/5xx/rede) nao morre calada.
  document.body.addEventListener('htmx:responseError', () => showToast('Erro na requisição — a ação pode não ter sido aplicada.', 'error'));
  document.body.addEventListener('htmx:sendError', () => showToast('Falha de rede — a ação não foi aplicada.', 'error'));
  document.body.addEventListener('htmx:targetError', () => showToast('Erro no painel — a ação não foi enviada.', 'error'));

  // Checkbox da matriz de acessos: toast no sucesso, reverte no erro.
  // Delegado de proposito — o fragmento de reposicao servido pela rota nao
  // precisa carregar handler nenhum pra continuar funcionando (F74).
  document.body.addEventListener('htmx:afterRequest', (e) => {
    const el = e.target;
    if (!el.matches?.('[data-fc-access-toggle]')) return;
    // O toast de sucesso vem do servidor (HX-Trigger): so ele sabe se o pedido
    // mudou algo. `el.checked` diz o que o clique pediu, nao o que aconteceu.
    if (!e.detail.successful) el.checked = !el.checked;
  });
});

// ------------------------------------- medicao da barra de filtros (sticky)

// Offset sticky = altura MEDIDA, nao estimada (licao do F79). A barra de
// filtros da auditoria embrulha conforme a largura (medido: 88px a partir de
// 831px, 164px a partir de 618px, 240px abaixo), e os cabecalhos de dia grudam
// logo abaixo dela. Como os pontos de quebra emergem da largura do conteudo —
// nao de breakpoints padrao — nem literal nem media query acerta em toda
// janela. Sem JS o valor estatico de fc-tokens.css vale como fallback.
(function () {
  const barra = document.querySelector('[data-sticky-measure]');
  if (!barra || typeof ResizeObserver === 'undefined') return;
  let ultimo = null;
  const publicar = () => {
    // Barra nao-sticky (max-sm:static no celular) nao empurra nada abaixo.
    const empilha = getComputedStyle(barra).position === 'sticky';
    const altura = empilha ? Math.round(barra.getBoundingClientRect().height) : 0;
    if (altura === ultimo) return;
    ultimo = altura;
    document.documentElement.style.setProperty('--fc-filter-bar-h', altura + 'px');
  };
  // O observer pega mudanca de ALTURA (embrulho). O listener de resize pega a
  // mudanca de POSITION no breakpoint, que pode ocorrer sem mudar altura — e
  // evita duplicar o valor do breakpoint aqui no JS. Ambos saem cedo quando
  // nada mudou, entao o custo e duas leituras por evento.
  new ResizeObserver(publicar).observe(barra);
  window.addEventListener('resize', publicar, { passive: true });
  publicar();
})();
