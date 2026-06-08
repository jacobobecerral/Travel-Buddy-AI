"""
Configuración compartida de la suite de tests (pytest).

Por defecto los tests:
  - usan el provider MOCK (LLM_PROVIDER=mock) para que sean reproducibles y
    no consuman tokens reales;
  - escriben los logs en `tests/test_logs.jsonl` (NO en el logs.jsonl real);
  - reportan como GROUP_ID="G4".

El usuario puede sobreescribir estos valores exportando variables de entorno
antes de lanzar pytest, por ejemplo:

    set LLM_PROVIDER=foundry & pytest -v tests/test_quality.py

para correr la suite contra DeepSeek-V4-Flash (con la API key del .env).
"""
from __future__ import annotations

import csv
import os
import pathlib


HERE = pathlib.Path(__file__).parent
RESULTS_CSV = HERE / "results.csv"
TEST_LOG = HERE / "test_logs.jsonl"

# Defaults — solo si el usuario no los ha exportado ya
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("GROUP_ID", "G4")
os.environ.setdefault("LOG_PATH", str(TEST_LOG))


def pytest_sessionstart(session):
    """Reinicializa results.csv al empezar la sesión."""
    with RESULTS_CSV.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow([
            "id", "destino", "dias", "presupuesto", "divisa", "cobertura",
            "ive_ok", "total_estimado", "margen", "formato_ok", "n_dias_md",
            "latency_ms", "tokens", "provider", "request_id",
        ])
    # Limpia el log de tests (no el de producción)
    if TEST_LOG.exists():
        try:
            TEST_LOG.unlink()
        except Exception:
            pass


def pytest_sessionfinish(session, exitstatus):
    """Imprime el resumen agregado de la métrica IVE al final."""
    if not RESULTS_CSV.exists():
        return
    rows = list(csv.DictReader(RESULTS_CSV.open(encoding="utf-8")))
    if not rows:
        return
    n = len(rows)
    n_ive = sum(1 for r in rows if r["ive_ok"] == "OK")
    n_fmt = sum(1 for r in rows if r["formato_ok"] == "OK")
    pct_ive = n_ive / n * 100
    pct_fmt = n_fmt / n * 100
    provider = rows[0].get("provider", "?")
    print()
    print("=" * 70)
    print(f"  Métrica IVE (Índice de Viabilidad Económica) — provider={provider}")
    print(f"  IVE     : {n_ive:>3}/{n} OK   ({pct_ive:5.1f} %)")
    print(f"  Formato : {n_fmt:>3}/{n} OK   ({pct_fmt:5.1f} %)")
    print(f"  Detalle : {RESULTS_CSV}")
    print("=" * 70)
