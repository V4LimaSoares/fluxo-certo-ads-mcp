"""Job de rotação do token do system user Meta (spec 2026-12-05).

Roda a cada 6 h (Scheduler `v4-ads-mcp-meta-token-6h`). Cada rodada:
1. lê a versão mais recente habilitada de `meta-system-user-token`;
2. mede o token (`debug_token`): inválido, de outro app, sem validade ou com escopo
   além dos 4 → falha;
3. se a `latest` tem mais de 1 hora, aposenta as versões habilitadas mais antigas:
   revoga só o que é token válido, do mesmo app e com validade; o resto (placeholder,
   token sem validade, outro app) é só desabilitado, porque revogar não tem volta;
4. se faltam ≤ 30 dias, renova, testa o novo (`/me` + `debug_token`) e só então grava;
5. emite o batimento `meta_token_rodada` (alerta de ausência) e audita o que mudou.

Não usa `get_settings()`: `Settings` exige 8 secrets que a SA deste job não lê. Nenhum
valor de token ou segredo entra em log, audit ou exceção.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import asyncpg
import httpx
import structlog
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.db import connection
from src.jobs._audit import record_job_crash, record_job_run
from src.jobs._runner import executar_job
from src.jobs._secret_manager import (
    SecretManagerError,
    SecretManagerRest,
    VersaoDoSecret,
    token_gcp_adc,
)
from src.logging import configure_logging
from src.meta_ads import token_sistema

log = structlog.get_logger(__name__)

OPERACAO = "meta_token_rotacao"
SECRET = "meta-system-user-token"
LIMIAR_RENOVACAO = timedelta(days=30)
FOLGA_APOSENTAR = timedelta(hours=1)

Resultado = Literal["verificado", "renovado", "desligada", "falhou"]


class ConfigRotacao(BaseSettings):
    """Só o que este job lê. Os secrets da Meta chegam como env (montagem do job)."""

    model_config = SettingsConfigDict(
        extra="ignore", case_sensitive=False, str_strip_whitespace=True
    )

    database_url: str
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_habilitada: bool = True
    gcp_project_id: str
    log_level: str = "info"


class _RodadaError(Exception):
    """Motivo de falha da rodada, já sem valores sensíveis."""


def deve_renovar(expira_em: datetime, agora: datetime) -> bool:
    return expira_em - agora <= LIMIAR_RENOVACAO


def latest_madura(latest: VersaoDoSecret, agora: datetime) -> bool:
    return agora - latest.criada_em > FOLGA_APOSENTAR


def _batimento(resultado: Resultado, *, dias: int | None, aposentadas: int) -> None:
    log.info(
        "meta_token_rodada",
        resultado=resultado,
        dias_restantes=dias,
        versoes_aposentadas=aposentadas,
    )


async def _medir(
    http: httpx.AsyncClient, cfg: ConfigRotacao, token: str
) -> token_sistema.InfoDoToken:
    info = await token_sistema.inspecionar(
        http, token=token, app_id=cfg.meta_app_id, app_secret=cfg.meta_app_secret
    )
    problemas = token_sistema.violacoes(info, app_id=cfg.meta_app_id)
    if problemas:
        raise _RodadaError("; ".join(problemas))
    return info


async def _aposentar(
    *,
    cfg: ConfigRotacao,
    sm: SecretManagerRest,
    http: httpx.AsyncClient,
    latest: VersaoDoSecret,
    token_vigente: str,
    versoes: list[VersaoDoSecret],
) -> int:
    aposentadas = 0
    for v in versoes:
        if v.estado != "ENABLED" or v.numero >= latest.numero:
            continue
        valor = await sm.acessar(SECRET, str(v.numero))
        revogavel = False
        # Mesmo valor da `latest` (upload repetido): revogar derrubaria o token vigente.
        if valor and valor != token_vigente:
            try:
                info = await token_sistema.inspecionar(
                    http, token=valor, app_id=cfg.meta_app_id, app_secret=cfg.meta_app_secret
                )
                revogavel = (
                    info.valido and info.app_id == cfg.meta_app_id and info.expira_em is not None
                )
            except token_sistema.MetaTokenError:
                revogavel = False
        if revogavel:
            await token_sistema.revogar(
                http, token=valor, app_id=cfg.meta_app_id, app_secret=cfg.meta_app_secret
            )
        else:
            log.warning("meta_token_versao_desabilitada_sem_revogar", versao=v.numero)
        await sm.desabilitar(v)
        aposentadas += 1
    return aposentadas


async def rodada(
    *,
    cfg: ConfigRotacao,
    sm: SecretManagerRest,
    http: httpx.AsyncClient,
    conn: asyncpg.Connection,
    agora: datetime,
) -> int:
    dias: int | None = None
    aposentadas = 0
    renovou = False
    try:
        versoes = await sm.listar_versoes(SECRET)
        latest = next((v for v in versoes if v.estado == "ENABLED"), None)
        token = await sm.acessar(SECRET, str(latest.numero)) if latest else ""
        if not (cfg.meta_app_id and cfg.meta_app_secret and token and latest):
            if not cfg.meta_habilitada:
                log.warning("meta_token_nao_configurado_meta_desligada")
                _batimento("desligada", dias=None, aposentadas=0)
                return 0
            raise _RodadaError("token do system user, app id ou app secret não configurados")

        info = await _medir(http, cfg, token)
        assert info.expira_em is not None  # garantido por violacoes()
        dias = int((info.expira_em - agora).total_seconds() // 86400)

        if latest_madura(latest, agora):
            aposentadas = await _aposentar(
                cfg=cfg, sm=sm, http=http, latest=latest, token_vigente=token, versoes=versoes
            )

        if deve_renovar(info.expira_em, agora):
            novo = await token_sistema.renovar(
                http, token=token, app_id=cfg.meta_app_id, app_secret=cfg.meta_app_secret
            )
            if novo == token:
                # Gravado, seria revogado pela rodada seguinte como "versão antiga".
                raise _RodadaError("a renovação devolveu o mesmo token")
            await token_sistema.conferir_me(http, token=novo)
            info_novo = await _medir(http, cfg, novo)
            if info_novo.expira_em is None or info_novo.expira_em <= info.expira_em:
                # Sem isto o job renovaria a cada 6 h, sempre "renovado", sem alerta.
                raise _RodadaError("a renovação não estendeu o vencimento do token")
            await sm.adicionar_versao(SECRET, novo)
            renovou = True
            assert info_novo.expira_em is not None
            dias = int((info_novo.expira_em - agora).total_seconds() // 86400)
    except (_RodadaError, token_sistema.MetaTokenError, SecretManagerError) as e:
        motivo = str(e)
        log.error("meta_token_rotacao_falhou", motivo=motivo, renovou=renovou)
        _batimento("falhou", dias=dias, aposentadas=aposentadas)
        await record_job_run(
            conn,
            operation=OPERACAO,
            platform="meta",
            status="error",
            error_message=motivo,
            params_summary={"renovou": renovou, "versoes_aposentadas": aposentadas},
        )
        return 1

    _batimento("renovado" if renovou else "verificado", dias=dias, aposentadas=aposentadas)
    if renovou or aposentadas:
        resumo: dict[str, Any] = {
            "renovou": renovou,
            "versoes_aposentadas": aposentadas,
            "dias_restantes": dias,
        }
        await record_job_run(
            conn,
            operation=OPERACAO,
            platform="meta",
            status="success",
            target_count=int(renovou) + aposentadas,
            params_summary=resumo,
        )
    return 0


async def run() -> int:
    cfg = ConfigRotacao()  # type: ignore[call-arg]  # campos vem do ambiente
    configure_logging(level=cfg.log_level, json_output=True)

    async def _corpo() -> int:
        pool = connection.get_pool()
        async with httpx.AsyncClient() as http, pool.acquire() as conn:
            sm = SecretManagerRest(http, projeto=cfg.gcp_project_id, token_gcp=token_gcp_adc)
            return await rodada(cfg=cfg, sm=sm, http=http, conn=conn, agora=datetime.now(UTC))

    return await executar_job(
        operation=OPERACAO,
        platform="meta",
        database_url=cfg.database_url,
        corpo=_corpo,
        registrar_crash=record_job_crash,
    )


def main() -> int:
    return asyncio.run(run())


if __name__ == "__main__":
    sys.exit(main())
