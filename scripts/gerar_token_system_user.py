"""Gera o token do system user Meta com `scope` explícito e validade de 60 dias.

Por que existe: o app V4 Ads MCP tem 14 casos de uso, que a Meta não deixa remover,
e o "Gerar token" do BM oferece as 32 permissões travadas. A API aceita `scope`, e o
token sai só com o que for pedido (spec 2026-12-05: os 4 escopos de leitura).

Entrada por ARQUIVO, nunca por argumento nem chat:
  --admin-token-file  token do SEU usuário (administrador do BM) com business_management,
                      tirado no Graph API Explorer com o app V4 Ads MCP selecionado;
  --app-secret-file   segredo do app (para o appsecret_proof).
Saída: o token novo gravado em --saida. Imprime só fatos, nunca valores. Apague os três
arquivos depois de subir o token como versão nova de `meta-system-user-token`.

    python -m scripts.gerar_token_system_user --system-user-id 61590110716028 \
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
    print(f"OK: token com {', '.join(ESCOPOS)} e validade de 60 dias gravado em {a.saida}")
    print("Confira os escopos na sonda (debug_token) antes de anular o token antigo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
