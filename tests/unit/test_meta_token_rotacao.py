"""Job de rotação do token do system user Meta (spec 2026-12-05)."""

from __future__ import annotations

import ast
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from structlog.testing import capture_logs

from src.jobs import meta_token_rotacao as job
from src.jobs._secret_manager import VersaoDoSecret
from src.meta_ads import token_sistema as ts

AGORA = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
APP = "1522411803012799"
ATUAL = "EAAtokenATUAL"
ANTERIOR = "EAAtokenANTERIOR"
NOVO = "EAAtokenNOVO"


class FakeSM:
    def __init__(self, versoes: list[tuple[str, timedelta, str]]) -> None:
        """versoes: (valor, idade, estado), da mais antiga para a mais nova."""
        self.itens: list[tuple[VersaoDoSecret, str]] = []
        for n, (valor, idade, estado) in enumerate(versoes, start=1):
            v = VersaoDoSecret(f"projects/p/secrets/s/versions/{n}", n, AGORA - idade, estado)  # type: ignore[arg-type]
            self.itens.append((v, valor))
        self.gravados: list[str] = []
        self.desabilitadas: list[int] = []

    async def listar_versoes(self, secret: str) -> list[VersaoDoSecret]:
        return sorted((v for v, _ in self.itens), key=lambda v: v.numero, reverse=True)

    async def acessar(self, secret: str, versao: str = "latest") -> str:
        if versao == "latest":
            habilitadas = [(v, s) for v, s in self.itens if v.estado == "ENABLED"]
            return max(habilitadas, key=lambda x: x[0].numero)[1] if habilitadas else ""
        return next(s for v, s in self.itens if str(v.numero) == versao)

    async def adicionar_versao(self, secret: str, valor: str) -> VersaoDoSecret:
        n = len(self.itens) + 1
        v = VersaoDoSecret(f"projects/p/secrets/s/versions/{n}", n, AGORA, "ENABLED")
        self.itens.append((v, valor))
        self.gravados.append(valor)
        return v

    async def desabilitar(self, versao: VersaoDoSecret) -> None:
        self.desabilitadas.append(versao.numero)
        self.itens = [
            (replace(v, estado="DISABLED") if v.numero == versao.numero else v, s)
            for v, s in self.itens
        ]


def _info(
    dias: float | None, *, valido: bool = True, escopos: frozenset[str] | None = None
) -> ts.InfoDoToken:
    return ts.InfoDoToken(
        valido=valido,
        app_id=APP,
        expira_em=None if dias is None else AGORA + timedelta(days=dias),
        escopos=ts.ESCOPOS_ESPERADOS if escopos is None else escopos,
    )


class Graph:
    """Substitui as chamadas de `token_sistema` por respostas por token."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, infos: dict[str, ts.InfoDoToken]) -> None:
        self.infos = infos
        self.revogados: list[str] = []
        self.renovar = AsyncMock(return_value=NOVO)
        self.conferir_me = AsyncMock(return_value=None)

        async def inspecionar(http: Any, *, token: str, **_: Any) -> ts.InfoDoToken:
            return self.infos.get(token, _info(None, valido=False))

        async def revogar(http: Any, *, token: str, **_: Any) -> str:
            self.revogados.append(token)
            return "revogado"

        monkeypatch.setattr(ts, "inspecionar", inspecionar)
        monkeypatch.setattr(ts, "revogar", revogar)
        monkeypatch.setattr(ts, "renovar", self.renovar)
        monkeypatch.setattr(ts, "conferir_me", self.conferir_me)


@pytest.fixture
def audit(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    m = AsyncMock(return_value=1)
    monkeypatch.setattr(job, "record_job_run", m)
    return m


def _cfg(**kw: Any) -> job.ConfigRotacao:
    base: dict[str, Any] = {
        "database_url": "postgresql://x",
        "meta_app_id": APP,
        "meta_app_secret": "segredo",
        "meta_habilitada": True,
        "gcp_project_id": "p",
    }
    base.update(kw)
    return job.ConfigRotacao(**base)


async def _rodar(
    sm: FakeSM, cfg: job.ConfigRotacao | None = None
) -> tuple[int, list[dict[str, Any]]]:
    with capture_logs() as logs:
        rc = await job.rodada(
            cfg=cfg or _cfg(), sm=sm, http=MagicMock(), conn=MagicMock(), agora=AGORA
        )  # type: ignore[arg-type]
    return rc, logs


def _batimento(logs: list[dict[str, Any]]) -> dict[str, Any]:
    eventos = [e for e in logs if e["event"] == "meta_token_rodada"]
    assert len(eventos) == 1, logs
    return eventos[0]


def test_limiares() -> None:
    assert job.deve_renovar(AGORA + timedelta(days=30), AGORA)
    assert not job.deve_renovar(AGORA + timedelta(days=30, seconds=1), AGORA)
    v = VersaoDoSecret("n/1", 1, AGORA - timedelta(hours=1, seconds=1), "ENABLED")
    assert job.latest_madura(v, AGORA)
    assert not job.latest_madura(replace(v, criada_em=AGORA - timedelta(minutes=59)), AGORA)


@pytest.mark.asyncio
async def test_token_com_40_dias_so_verifica(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    Graph(monkeypatch, {ATUAL: _info(40)})
    sm = FakeSM([(ATUAL, timedelta(days=20), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 0
    assert sm.gravados == [] and sm.desabilitadas == []
    b = _batimento(logs)
    assert b["resultado"] == "verificado" and b["dias_restantes"] == 40
    audit.assert_not_awaited()


@pytest.mark.asyncio
async def test_token_com_30_dias_renova_testa_e_grava(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    g = Graph(monkeypatch, {ATUAL: _info(30), NOVO: _info(60)})
    sm = FakeSM([(ATUAL, timedelta(days=30), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 0
    assert sm.gravados == [NOVO]
    g.conferir_me.assert_awaited_once()
    assert _batimento(logs)["resultado"] == "renovado"
    audit.assert_awaited_once()
    kw = audit.await_args.kwargs
    assert kw["operation"] == "meta_token_rotacao" and kw["platform"] == "meta"
    assert kw["status"] == "success"
    assert NOVO not in str(kw) and ATUAL not in str(kw)


@pytest.mark.asyncio
async def test_renovado_que_falha_no_me_nao_grava(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    g = Graph(monkeypatch, {ATUAL: _info(10), NOVO: _info(60)})
    g.conferir_me.side_effect = ts.MetaTokenError("Meta: conferir /me falhou (HTTP 401)")
    sm = FakeSM([(ATUAL, timedelta(days=50), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 1
    assert sm.gravados == []
    assert _batimento(logs)["resultado"] == "falhou"
    assert audit.await_args.kwargs["status"] == "error"


@pytest.mark.asyncio
async def test_renovado_com_violacao_nao_grava(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    Graph(monkeypatch, {ATUAL: _info(10), NOVO: _info(None)})
    sm = FakeSM([(ATUAL, timedelta(days=50), "ENABLED")])
    rc, _ = await _rodar(sm)
    assert rc == 1 and sm.gravados == []


@pytest.mark.asyncio
async def test_retry_logo_apos_renovar_nao_revoga(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    g = Graph(monkeypatch, {ANTERIOR: _info(29), ATUAL: _info(60)})
    sm = FakeSM(
        [(ANTERIOR, timedelta(days=31), "ENABLED"), (ATUAL, timedelta(seconds=30), "ENABLED")]
    )
    rc, _ = await _rodar(sm)
    assert rc == 0
    assert g.revogados == [] and sm.desabilitadas == []


@pytest.mark.asyncio
async def test_latest_madura_revoga_a_anterior_e_desabilita(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    g = Graph(monkeypatch, {ANTERIOR: _info(29), ATUAL: _info(59)})
    sm = FakeSM([(ANTERIOR, timedelta(days=31), "ENABLED"), (ATUAL, timedelta(days=1), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 0
    assert g.revogados == [ANTERIOR] and sm.desabilitadas == [1]
    assert _batimento(logs)["versoes_aposentadas"] == 1
    assert audit.await_args.kwargs["status"] == "success"


@pytest.mark.asyncio
async def test_placeholder_e_token_sem_validade_so_desabilitam(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    sem_validade = "EAAnaoexpira"
    g = Graph(monkeypatch, {sem_validade: _info(None), ATUAL: _info(59)})
    sm = FakeSM(
        [
            (" ", timedelta(days=11), "ENABLED"),
            (sem_validade, timedelta(days=10), "ENABLED"),
            (ATUAL, timedelta(days=1), "ENABLED"),
        ]
    )
    rc, logs = await _rodar(sm)
    assert rc == 0
    assert g.revogados == []
    assert sorted(sm.desabilitadas) == [1, 2]
    avisos = [e for e in logs if e["event"] == "meta_token_versao_desabilitada_sem_revogar"]
    assert len(avisos) == 2


@pytest.mark.asyncio
async def test_versao_ja_desabilitada_e_ignorada(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    g = Graph(monkeypatch, {ANTERIOR: _info(29), ATUAL: _info(59)})
    sm = FakeSM([(ANTERIOR, timedelta(days=31), "DISABLED"), (ATUAL, timedelta(days=1), "ENABLED")])
    rc, _ = await _rodar(sm)
    assert rc == 0 and g.revogados == [] and sm.desabilitadas == []


@pytest.mark.asyncio
async def test_violacao_de_escopo_sai_1(monkeypatch: pytest.MonkeyPatch, audit: AsyncMock) -> None:
    Graph(monkeypatch, {ATUAL: _info(40, escopos=ts.ESCOPOS_ESPERADOS | {"escopo_fora_do_medido"})})
    sm = FakeSM([(ATUAL, timedelta(days=20), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 1
    assert _batimento(logs)["resultado"] == "falhou"
    assert "escopo_fora_do_medido" in audit.await_args.kwargs["error_message"]


@pytest.mark.asyncio
async def test_meta_desligada_sem_token_sai_0_com_batimento(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    Graph(monkeypatch, {})
    sm = FakeSM([(" ", timedelta(days=10), "ENABLED")])
    rc, logs = await _rodar(sm, _cfg(meta_habilitada=False, meta_app_secret=""))
    assert rc == 0
    b = _batimento(logs)
    assert b["resultado"] == "desligada" and b["dias_restantes"] is None
    audit.assert_not_awaited()


@pytest.mark.asyncio
async def test_meta_ligada_sem_token_sai_1(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    Graph(monkeypatch, {})
    sm = FakeSM([(" ", timedelta(days=10), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 1
    assert _batimento(logs)["resultado"] == "falhou"
    assert audit.await_args.kwargs["status"] == "error"


@pytest.mark.asyncio
async def test_nenhum_log_contem_o_token(monkeypatch: pytest.MonkeyPatch, audit: AsyncMock) -> None:
    Graph(monkeypatch, {ANTERIOR: _info(29), ATUAL: _info(20), NOVO: _info(60)})
    sm = FakeSM([(ANTERIOR, timedelta(days=40), "ENABLED"), (ATUAL, timedelta(days=40), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 0
    texto = repr(logs) + repr(audit.await_args_list)
    for valor in (ANTERIOR, ATUAL, NOVO, "segredo"):
        assert valor not in texto


def test_run_nao_usa_get_settings() -> None:
    arv = ast.parse(Path(job.__file__).read_text(encoding="utf-8"))
    nomes = {n.id for n in ast.walk(arv) if isinstance(n, ast.Name)} | {
        a.name for n in ast.walk(arv) if isinstance(n, ast.ImportFrom) for a in n.names
    }
    assert "get_settings" not in nomes


@pytest.mark.asyncio
async def test_versao_antiga_com_o_mesmo_valor_da_latest_nao_e_revogada(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    """Revisao final C1: v2 == v3 (upload repetido). Revogar v2 revogaria o token vigente."""
    g = Graph(monkeypatch, {ATUAL: _info(59)})
    sm = FakeSM([(ATUAL, timedelta(days=2), "ENABLED"), (ATUAL, timedelta(days=1), "ENABLED")])
    rc, _ = await _rodar(sm)
    assert rc == 0
    assert g.revogados == []
    assert sm.desabilitadas == [1]


@pytest.mark.asyncio
async def test_renovacao_que_devolve_o_mesmo_token_falha_sem_gravar(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    """Revisao final C1: gravar o mesmo valor faria a rodada seguinte revoga-lo."""
    g = Graph(monkeypatch, {ATUAL: _info(10)})
    g.renovar.return_value = ATUAL
    sm = FakeSM([(ATUAL, timedelta(days=50), "ENABLED")])
    rc, _ = await _rodar(sm)
    assert rc == 1 and sm.gravados == []


@pytest.mark.asyncio
async def test_renovacao_que_nao_estende_o_vencimento_falha_sem_gravar(
    monkeypatch: pytest.MonkeyPatch, audit: AsyncMock
) -> None:
    """Revisao final I1: sem isto o job renovaria a cada 6 h, sem alerta, para sempre."""
    Graph(monkeypatch, {ATUAL: _info(10), NOVO: _info(10)})
    sm = FakeSM([(ATUAL, timedelta(days=50), "ENABLED")])
    rc, logs = await _rodar(sm)
    assert rc == 1 and sm.gravados == []
    assert _batimento(logs)["resultado"] == "falhou"
