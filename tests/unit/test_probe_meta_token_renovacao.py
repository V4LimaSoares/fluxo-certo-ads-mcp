"""Sonda da renovacao do token do system user: segredo nunca na URL (exceto `input_token`)."""

from __future__ import annotations

from pathlib import Path

import httpx
import respx

from scripts import probe_meta_token_renovacao as sonda
from src.meta_ads.client import META_GRAPH_BASE_URL

_TOKEN = "EAAvelhoTOKENvelho"
_NOVO = "EAAnovoTOKENnovo"
_SEGREDO = "segredoDOapp123"


def _arquivos(tmp_path: Path) -> tuple[Path, Path, Path]:
    tok = tmp_path / "token"
    tok.write_text(_TOKEN + "\n", encoding="utf-8")
    seg = tmp_path / "segredo"
    seg.write_text(_SEGREDO, encoding="utf-8")
    return tok, seg, tmp_path / "saida"


@respx.mock
def test_sonda_nunca_poe_segredo_na_query(tmp_path: Path, capsys: object) -> None:
    tok, seg, saida = _arquivos(tmp_path)
    respx.post(f"{META_GRAPH_BASE_URL}/oauth/access_token").mock(
        return_value=httpx.Response(200, json={"access_token": _NOVO, "expires_in": 5184000})
    )
    respx.get(f"{META_GRAPH_BASE_URL}/debug_token").mock(
        return_value=httpx.Response(
            200, json={"data": {"is_valid": True, "scopes": ["ads_read"], "expires_at": 1}}
        )
    )
    respx.post(f"{META_GRAPH_BASE_URL}/oauth/revoke").mock(
        return_value=httpx.Response(400, json={"error": {"code": 190, "message": "x"}})
    )

    rc = sonda.main(
        [
            "--token-file",
            str(tok),
            "--app-id",
            "1",
            "--app-secret-file",
            str(seg),
            "--saida",
            str(saida),
        ]
    )

    assert rc == 0
    assert saida.read_text(encoding="utf-8") == _NOVO
    chamadas = respx.calls
    assert len(chamadas) >= 4
    for chamada in chamadas:
        url = str(chamada.request.url)
        assert _SEGREDO not in url, url
        if chamada.request.url.path.endswith("/debug_token"):
            continue
        assert _TOKEN not in url and _NOVO not in url, url
    saida_texto = capsys.readouterr().out  # type: ignore[attr-defined]
    for valor in (_TOKEN, _NOVO, _SEGREDO):
        assert valor not in saida_texto
