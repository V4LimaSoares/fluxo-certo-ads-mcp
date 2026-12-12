"""Gera o token do system user Meta com `scope` explícito e validade de 60 dias.

Por que existe: o app Fluxo Certo Ads tem 14 casos de uso, que a Meta não deixa remover,
e o "Gerar token" do BM oferece as 32 permissões travadas. O script pede `scope` com os
4 escopos de leitura, mas a Meta IGNORA esse parâmetro (medido 08/12/2026: o token saiu
com 33 escopos). Por isso o relato vem do debug_token, não do pedido; o menor privilégio
fica nos ativos atribuídos ao system user.

Neste BM a chamada não devolve token na primeira vez: abre um pedido que outro admin de
acesso total aprova em Configurações > Pedidos (a API responde 400 "Unsupported request"
ou 500 code=2). Depois de aprovado, a MESMA chamada devolve o token (medido 08/12/2026).

Entrada por ARQUIVO, nunca por argumento nem chat:
  --admin-token-file  token do SEU usuário (administrador do BM) com business_management,
                      tirado no Graph API Explorer com o app Fluxo Certo Ads selecionado;
  --app-secret-file   segredo do app (para o appsecret_proof).
Saída: o token novo gravado em --saida. Imprime só fatos, nunca valores. Apague os três
arquivos depois de subir o token como versão nova de `meta-system-user-token`.

    python -m scripts.gerar_token_system_user --system-user-id 122108089587337023 \
        --app-id 1522411803012799 --admin-token-file admin.txt \
        --app-secret-file segredo.txt --saida token-novo.txt
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
from pathlib import Path
from typing import Any

import httpx

from src.meta_ads.client import META_GRAPH_BASE_URL
from src.meta_ads.token_sistema import ESCOPOS_ESPERADOS

# Ordem fixa para a mensagem e o teste; o conteúdo é o de ESCOPOS_ESPERADOS.
ESCOPOS = ("ads_read", "business_management", "pages_show_list", "pages_read_engagement")
assert frozenset(ESCOPOS) == ESCOPOS_ESPERADOS


def _ler(caminho: str) -> str:
    return Path(caminho).read_text(encoding="utf-8").strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--system-user-id", required=True)
    ap.add_argument("--app-id", required=True)
    ap.add_argument("--admin-token-file", required=True)
    ap.add_argument("--app-secret-file", required=True)
    ap.add_argument("--saida", required=True)
    a = ap.parse_args(argv)
    admin, segredo = _ler(a.admin_token_file), _ler(a.app_secret_file)
    prova = hmac.new(segredo.encode(), admin.encode(), hashlib.sha256).hexdigest()

    resp = httpx.post(
        f"{META_GRAPH_BASE_URL}/{a.system_user_id.strip()}/access_tokens",
        data={
            "business_app": a.app_id.strip(),
            "scope": ",".join(ESCOPOS),
            "set_token_expires_in_60_days": "true",
            "appsecret_proof": prova,
        },
        headers={"Authorization": f"Bearer {admin}"},
        timeout=30.0,
    )
    if resp.status_code != 200:
        err: Any = {}
        try:
            corpo = resp.json()
            err = corpo.get("error", {}) if isinstance(corpo, dict) else {}
        except ValueError:
            pass
        print(
            f"Falhou: HTTP {resp.status_code} code={err.get('code')} "
            f"subcode={err.get('error_subcode')} type={err.get('type')}"
        )
        return 1
    novo = str(resp.json().get("access_token") or "")
    if not novo:
        print("Falhou: resposta sem access_token")
        return 1
    Path(a.saida).write_text(novo, encoding="utf-8")
    print(f"OK: token gravado em {a.saida}")
    _relatar_escopos(novo, app_id=a.app_id.strip(), segredo=segredo)
    return 0


def _relatar_escopos(token: str, *, app_id: str, segredo: str) -> None:
    """Relata o que o debug_token MEDE, não o que foi pedido."""
    resp = httpx.get(
        f"{META_GRAPH_BASE_URL}/debug_token",
        params={"input_token": token},
        headers={"Authorization": f"Bearer {app_id}|{segredo}"},
        timeout=30.0,
    )
    if resp.status_code != 200:
        print(f"Escopos NÃO medidos: debug_token HTTP {resp.status_code}")
        return
    dados = resp.json().get("data") or {}
    escopos = sorted(dados.get("scopes") or [])
    print(
        f"{len(escopos)} escopos medidos (is_valid={dados.get('is_valid')}, "
        f"expires_at={dados.get('expires_at')})"
    )
    alem = [e for e in escopos if e not in ESCOPOS_ESPERADOS]
    if alem:
        print(f"Além dos 4 pedidos: {', '.join(alem)}")


if __name__ == "__main__":
    raise SystemExit(main())
