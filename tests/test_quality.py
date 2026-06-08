"""
Suite de calidad — Práctica 12, sesión 3.

Ejecuta los 15 casos de `tests/cases.jsonl` contra `POST /predict` usando
el `TestClient` de FastAPI (no requiere arrancar el servidor a mano), mide
la métrica IVE (Índice de Viabilidad Económica) y la conformidad de formato,
y deja el detalle en `tests/results.csv`.

Comando para ejecutar:
    pytest -v tests/test_quality.py

Para tirar contra DeepSeek-V4-Flash en lugar del mock:
    Windows:  set LLM_PROVIDER=foundry & pytest -v tests/test_quality.py
    Linux/macOS:  LLM_PROVIDER=foundry pytest -v tests/test_quality.py
"""
from __future__ import annotations

import csv
import json
import pathlib

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.metric import check_format, compute_ive
from backend.prompt_builder import build_prompt


HERE = pathlib.Path(__file__).parent
CASES_PATH = HERE / "cases.jsonl"
RESULTS_CSV = HERE / "results.csv"


def _load_cases() -> list[dict]:
    return [json.loads(l) for l in CASES_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]


CASES = _load_cases()


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_predict_case(client: TestClient, case: dict):
    """
    Para cada caso:
      1. Construye el prompt como lo haría la UI (build_prompt compartido).
      2. Lo manda a POST /predict.
      3. Aserta que la respuesta es 200 + ok=true + tiene Total estimado.
      4. Calcula IVE y conformidad de formato, y los apenda a results.csv.

    Las aserciones DURAS son sobre el contrato (status, ok, Total estimado
    parseable). El valor de IVE OK/FAIL queda registrado en el CSV — el
    porcentaje agregado se reporta al final por conftest.pytest_sessionfinish.
    """
    presupuesto = case["presupuesto"]
    prompt = build_prompt(
        destino=case["destino"],
        dias=case["dias"],
        monto=presupuesto["monto"],
        divisa=presupuesto["divisa"],
        cobertura=presupuesto["cobertura"],
        intereses=case["intereses"],
    )

    resp = client.post(
        "/predict",
        json={"input": prompt, "options": {"temperature": 0.2, "max_tokens": 600}},
    )
    assert resp.status_code == 200, f"{case['id']}: HTTP {resp.status_code} — {resp.text[:200]}"
    payload = resp.json()
    assert payload["ok"], f"{case['id']}: ok=false → {payload.get('error')}"

    output = payload["output"]
    meta = payload["meta"]

    fmt = check_format(output, expected_dias=case["dias"])
    ive = compute_ive(
        output,
        presupuesto=float(presupuesto["monto"]),
        expected_dias=case["dias"],
    )

    # Apendamos la fila al CSV de resultados
    with RESULTS_CSV.open("a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow([
            case["id"], case["destino"], case["dias"],
            f"{presupuesto['monto']:.0f}", presupuesto["divisa"], presupuesto["cobertura"],
            "OK" if ive.ok else "FAIL",
            f"{ive.total:.2f}" if ive.total is not None else "",
            f"{ive.margen:.2f}" if ive.margen is not None else "",
            "OK" if fmt.ok else "FAIL",
            fmt.n_dias_encontrados,
            meta.get("latency_ms", ""),
            meta.get("total_tokens", ""),
            meta.get("provider", ""),
            (meta.get("request_id") or "")[:8],
        ])

    # Aserción dura: si no hay Total estimado, la respuesta es inservible para la métrica
    assert fmt.tiene_total, (
        f"{case['id']}: la respuesta no contiene 'Total estimado:'. "
        f"Output (primeros 200 chars): {output[:200]!r}"
    )
