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


def _mocks_basicos(
    *, antigo_valido_depois: bool, novo_valido_depois_de_revogar: bool
) -> respx.Route:
    respx.post(f"{META_GRAPH_BASE_URL}/oauth/access_token").mock(
        return_value=httpx.Response(200, json={"access_token": _NOVO, "expires_in": 5184000})
    )
    estados = {_TOKEN: antigo_valido_depois, _NOVO: True}

    def debug(request: httpx.Request) -> httpx.Response:
        tok = request.url.params["input_token"]
        return httpx.Response(
            200, json={"data": {"is_valid": estados[tok], "scopes": [], "expires_at": 1}}
        )

    respx.get(f"{META_GRAPH_BASE_URL}/debug_token").mock(side_effect=debug)

    def revoke(request: httpx.Request) -> httpx.Response:
        corpo = dict(httpx.QueryParams(request.content.decode()))
        if corpo["revoke_token"] == _TOKEN:
            estados[_TOKEN] = False
            estados[_NOVO] = novo_valido_depois_de_revogar
            return httpx.Response(200, json={"success": True})
        return httpx.Response(400, json={"error": {"code": 190}})

    return respx.post(f"{META_GRAPH_BASE_URL}/oauth/revoke").mock(side_effect=revoke)


@respx.mock
def test_sonda_revoga_o_antigo_e_confere_o_novo(tmp_path: Path) -> None:
    """Revisao final C1: a primeira revogacao real nao pode acontecer em producao."""
    tok, seg, saida = _arquivos(tmp_path)
    rota = _mocks_basicos(antigo_valido_depois=True, novo_valido_depois_de_revogar=True)
    argv = [
        "--token-file",
        str(tok),
        "--app-id",
        "1",
        "--app-secret-file",
        str(seg),
        "--saida",
        str(saida),
    ]
    assert sonda.main(argv) == 0
    revogados = [
        dict(httpx.QueryParams(c.request.content.decode()))["revoke_token"] for c in rota.calls
    ]
    assert _TOKEN in revogados


@respx.mock
def test_sonda_sai_1_se_revogar_o_antigo_derruba_o_novo(tmp_path: Path) -> None:
    tok, seg, saida = _arquivos(tmp_path)
    _mocks_basicos(antigo_valido_depois=True, novo_valido_depois_de_revogar=False)
    argv = [
        "--token-file",
        str(tok),
        "--app-id",
        "1",
        "--app-secret-file",
        str(seg),
        "--saida",
        str(saida),
    ]
    assert sonda.main(argv) == 1


@respx.mock
def test_sonda_sai_1_se_a_troca_mata_o_antigo(tmp_path: Path) -> None:
    tok, seg, saida = _arquivos(tmp_path)
    _mocks_basicos(antigo_valido_depois=False, novo_valido_depois_de_revogar=True)
    argv = [
        "--token-file",
        str(tok),
        "--app-id",
        "1",
        "--app-secret-file",
        str(seg),
        "--saida",
        str(saida),
    ]
    assert sonda.main(argv) == 1
