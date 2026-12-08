"""Sonda descartavel da renovacao do token do system user Meta (spec 2026-12-05).

ATENCAO: GASTA UMA RENOVACAO. O token devolvido pela troca passa a ser o vigente e e
gravado em `--saida`; suba-o como versao nova de `meta-system-user-token` (por arquivo,
nunca por pipe do PowerShell, F47) e apague o arquivo depois.

Mede, antes do merge da rotacao automatica:
  1. `oauth/access_token` aceita POST com corpo? (senao tenta GET e diz)
  2. o token ANTIGO continua valido depois da troca? (se NAO: pare, o desenho volta)
  3. que `scopes` o `debug_token` lista para o token novo
  4. `oauth/revoke` aceita POST com corpo? (com um token falso)
  5. REVOGA o token antigo e confere que o novo continua valido (se nao: pare). Isto e
     irreversivel e de proposito: a primeira revogacao real nao pode acontecer em producao
     pelo job. Depois desta sonda so o token de `--saida` vale.
Sai 1 em qualquer condicao de parada.

Le token e segredo de ARQUIVO (nunca de argumento) e imprime so fatos, nunca valores.

    python -m scripts.probe_meta_token_renovacao --token-file t.txt --app-id <ID> \
        --app-secret-file s.txt --saida novo.txt
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import httpx

from src.meta_ads.client import META_GRAPH_BASE_URL

_TOKEN_FALSO = "INVALIDO_DE_PROPOSITO"


def _ler(caminho: str) -> str:
    return Path(caminho).read_text(encoding="utf-8").strip()


def _erro(resp: httpx.Response) -> str:
    try:
        corpo: Any = resp.json()
        err = corpo.get("error", {}) if isinstance(corpo, dict) else {}
        return f"code={err.get('code')} subcode={err.get('error_subcode')} type={err.get('type')}"
    except ValueError:
        return "corpo nao-JSON"


def _debug(http: httpx.Client, *, token: str, app_id: str, segredo: str) -> dict[str, Any]:
    resp = http.get(
        f"{META_GRAPH_BASE_URL}/debug_token",
        params={"input_token": token},
        headers={"Authorization": f"Bearer {app_id}|{segredo}"},
    )
    if resp.status_code != 200:
        print(f"  debug_token HTTP {resp.status_code} {_erro(resp)}")
        return {}
    dados = resp.json().get("data", {})
    return dados if isinstance(dados, dict) else {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token-file", required=True)
    ap.add_argument("--app-id", required=True)
    ap.add_argument("--app-secret-file", required=True)
    ap.add_argument("--saida", required=True)
    a = ap.parse_args(argv)
    token, segredo, app_id = _ler(a.token_file), _ler(a.app_secret_file), a.app_id.strip()
    corpo = {
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": segredo,
        "fb_exchange_token": token,
        "set_token_expires_in_60_days": "true",
    }

    with httpx.Client(timeout=30.0) as http:
        print("1. oauth/access_token por POST com corpo")
        resp = http.post(f"{META_GRAPH_BASE_URL}/oauth/access_token", data=corpo)
        print(f"  HTTP {resp.status_code}" + ("" if resp.status_code == 200 else f" {_erro(resp)}"))
        if resp.status_code != 200:
            print("  POST recusado; GET poria o segredo na URL e NAO e tentado aqui.")
            print("  Resultado: a renovacao exige GET -> ruling antes do merge.")
            return 1
        novo = str(resp.json().get("access_token", ""))
        print(f"  expires_in={resp.json().get('expires_in')} token_novo_recebido={bool(novo)}")
        if not novo:
            return 1
        Path(a.saida).write_text(novo, encoding="utf-8")
        print(f"  token novo gravado em {a.saida} (suba como versao nova e apague o arquivo)")

        print("2. o token ANTIGO segue valido depois da troca?")
        antigo = _debug(http, token=token, app_id=app_id, segredo=segredo)
        print(f"  is_valid={antigo.get('is_valid')} expires_at={antigo.get('expires_at')}")
        if antigo.get("is_valid") is not True:
            print("  PARE: a troca invalidou o token antigo; o desenho volta ao Wellington.")
            return 1

        print("3. scopes do token novo")
        info = _debug(http, token=novo, app_id=app_id, segredo=segredo)
        print(f"  is_valid={info.get('is_valid')} expires_at={info.get('expires_at')}")
        print(f"  scopes={sorted(info.get('scopes') or [])}")

        print("4. oauth/revoke por POST com corpo (token falso)")
        resp = http.post(
            f"{META_GRAPH_BASE_URL}/oauth/revoke",
            data={"client_id": app_id, "client_secret": segredo, "revoke_token": _TOKEN_FALSO},
            headers={"Authorization": f"Bearer {novo}"},
        )
        print(f"  HTTP {resp.status_code} {_erro(resp) if resp.status_code != 200 else ''}")
        print("  (405/metodo nao suportado = so GET; 400 com code de token = POST aceito)")

        print("5. revoga o token ANTIGO e confere o novo")
        resp = http.post(
            f"{META_GRAPH_BASE_URL}/oauth/revoke",
            data={"client_id": app_id, "client_secret": segredo, "revoke_token": token},
            headers={"Authorization": f"Bearer {token}"},
        )
        print(
            f"  revogar antigo: HTTP {resp.status_code} {_erro(resp) if resp.status_code != 200 else ''}"
        )
        antigo = _debug(http, token=token, app_id=app_id, segredo=segredo)
        novo_info = _debug(http, token=novo, app_id=app_id, segredo=segredo)
        print(
            f"  antigo is_valid={antigo.get('is_valid')} novo is_valid={novo_info.get('is_valid')}"
        )
        if novo_info.get("is_valid") is not True:
            print("  PARE: revogar o antigo derrubou o novo; o desenho volta ao Wellington.")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
