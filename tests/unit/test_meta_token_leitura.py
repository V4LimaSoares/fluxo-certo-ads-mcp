"""Leitura do token do system user Meta por arquivo (volume `:latest`), com cache de 60 s."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from structlog.testing import capture_logs

from src.meta_ads import token as tk
from tests.unit import _guard_harness as gh


class _Relogio:
    def __init__(self) -> None:
        self.agora = 1000.0

    def __call__(self) -> float:
        return self.agora


@pytest.fixture
def relogio(monkeypatch: pytest.MonkeyPatch) -> Iterator[_Relogio]:
    r = _Relogio()
    monkeypatch.setattr(tk, "_relogio", r)
    tk._limpar_cache()
    yield r
    tk._limpar_cache()


def _settings(monkeypatch: pytest.MonkeyPatch, *, env: str = "", arquivo: str = "") -> None:
    s = SimpleNamespace(meta_system_user_token=env, meta_system_user_token_file=arquivo)
    monkeypatch.setattr(tk, "get_settings", lambda: s)


def test_sem_arquivo_configurado_usa_a_env(monkeypatch: pytest.MonkeyPatch, relogio: Any) -> None:
    _settings(monkeypatch, env="abc")
    assert tk.token_do_system_user() == "abc"


def test_le_o_arquivo_e_tira_espaco(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, relogio: Any
) -> None:
    f = tmp_path / "token"
    f.write_text("tok\n", encoding="utf-8")
    _settings(monkeypatch, env="da-env", arquivo=str(f))
    assert tk.token_do_system_user() == "tok"


def test_cache_de_60s_e_releitura_depois(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, relogio: _Relogio
) -> None:
    f = tmp_path / "token"
    f.write_text("a", encoding="utf-8")
    _settings(monkeypatch, arquivo=str(f))
    assert tk.token_do_system_user() == "a"
    f.write_text("b", encoding="utf-8")
    relogio.agora += 59
    assert tk.token_do_system_user() == "a"
    relogio.agora += 2
    assert tk.token_do_system_user() == "b"


def test_arquivo_ausente_vira_vazio_sem_excecao(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, relogio: Any
) -> None:
    _settings(monkeypatch, env="da-env", arquivo=str(tmp_path / "nao-existe"))
    with capture_logs() as logs:
        assert tk.token_do_system_user() == ""
    assert any(
        e["event"] == "meta_token_arquivo_ilegivel" and e["log_level"] == "warning" for e in logs
    )


def test_placeholder_espaco_vira_vazio(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, relogio: Any
) -> None:
    f = tmp_path / "token"
    f.write_text(" ", encoding="utf-8")
    _settings(monkeypatch, arquivo=str(f))
    assert tk.token_do_system_user() == ""


_PERMITIDOS = {"src/config.py", "src/meta_ads/token.py"}


def _leitores_do_campo_cru() -> list[str]:
    achados: list[str] = []
    for caminho in gh.fontes_py():
        if gh.rel(caminho) in _PERMITIDOS:
            continue
        for no in ast.walk(gh.arvore(caminho)):
            if isinstance(no, ast.Attribute) and no.attr == "meta_system_user_token":
                achados.append(f"{gh.rel(caminho)}:{no.lineno}")
    return achados


def test_ninguem_le_o_campo_cru_fora_do_modulo() -> None:
    assert _leitores_do_campo_cru() == []
