"""O Procfile como o buildpack do Google o lê, e os `/cnb/process/*` que dependem dele.

O buildpack (`pkg/entrypoint/procfile.go`, GoogleCloudPlatform/buildpacks) usa
`(?m)^(\\w+):\\s*(.+)$`: tipo com hífen NÃO casa e a linha some em silêncio. O build
passa, a imagem sai sem o process e o job morre com "Application exec likely failed"
(medido em 08/12/2026 com `meta-token`: exit 1 sem uma linha de log).
"""

from __future__ import annotations

import re
from pathlib import Path

from scripts.infra import bootstrap_projeto as bp

_RAIZ = Path(__file__).resolve().parents[2]
# Cópia literal da regex do buildpack.
_PROCESSO_RE = re.compile(r"(?m)^(\w+):\s*(.+)$")
_REFERENCIA_RE = re.compile(r"/cnb/process/([A-Za-z0-9_.-]+)")


def _tipos_lidos_pelo_buildpack() -> set[str]:
    return {m.group(1) for m in _PROCESSO_RE.finditer((_RAIZ / "Procfile").read_text("utf-8"))}


def test_nenhuma_linha_do_procfile_e_descartada_pelo_buildpack() -> None:
    linhas = [ln for ln in (_RAIZ / "Procfile").read_text("utf-8").splitlines() if ln.strip()]
    descartadas = [ln for ln in linhas if not _PROCESSO_RE.match(ln)]
    assert descartadas == []


def test_todo_cnb_process_do_deploy_existe_no_procfile() -> None:
    deploy = (_RAIZ / ".github/workflows/deploy.yml").read_text("utf-8")
    referenciados = set(_REFERENCIA_RE.findall(deploy))
    assert referenciados  # o deploy invoca processes; se zerar, o guard ficou cego
    assert referenciados - _tipos_lidos_pelo_buildpack() == set()


def test_todo_cnb_process_do_bootstrap_existe_no_procfile() -> None:
    cmds = bp.montar_comandos(project_id="p", region="southamerica-east1", alert_email="a@b.c")
    referenciados = {m for c in cmds for arg in c.criacao for m in _REFERENCIA_RE.findall(arg)}
    assert referenciados
    assert referenciados - _tipos_lidos_pelo_buildpack() == set()
