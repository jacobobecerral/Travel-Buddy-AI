"""
Smoke runner: ejecuta los casos de tests/smoke.jsonl contra POST /predict
y comprueba el FORMATO de la respuesta (no la calidad del contenido).

Uso:
    python tests/run_smoke.py
    BACKEND_URL=http://127.0.0.1:8000 python tests/run_smoke.py
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import time

import requests

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
SMOKE_PATH = pathlib.Path(__file__).parent / "smoke.jsonl"


def check_ok(payload: dict) -> tuple[bool, str]:
    if not payload.get("ok"):
        return False, f"esperaba ok=true, obtuvo error {payload.get('error')}"
    if not isinstance(payload.get("output"), str) or not payload["output"].strip():
        return False, "output vacío o no-string"
    meta = payload.get("meta", {})
    for k in ("provider", "latency_ms", "request_id"):
        if k not in meta:
            return False, f"falta meta.{k}"
    return True, "OK"


def check_error(payload: dict, expected_code: str) -> tuple[bool, str]:
    if payload.get("ok"):
        return False, "esperaba ok=false, obtuvo respuesta válida"
    code = payload.get("error", {}).get("code")
    if code != expected_code:
        return False, f"esperaba error.code={expected_code}, obtuvo {code}"
    return True, "OK"


def main() -> int:
    if not SMOKE_PATH.exists():
        print(f"[ERROR] No existe {SMOKE_PATH}", file=sys.stderr)
        return 2

    cases = [json.loads(l) for l in SMOKE_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"Lanzando {len(cases)} smoke tests contra {BACKEND_URL}/predict\n")

    failed = 0
    for case in cases:
        cid = case["id"]
        req = case["request"]
        t0 = time.time()
        try:
            r = requests.post(f"{BACKEND_URL}/predict", json=req, timeout=45)
            payload = r.json()
        except Exception as exc:
            print(f"  [FAIL] x {cid}: excepción: {exc}")
            failed += 1
            continue
        dt = int((time.time() - t0) * 1000)

        if cid.startswith("smoke-03"):
            ok, why = check_error(payload, "INVALID_INPUT")
        else:
            ok, why = check_ok(payload)

        status = "PASS" if ok else "FAIL"
        marker = "OK" if ok else "X "
        print(f"  [{status}] {marker} {cid}  ({dt} ms)  {why}")
        if not ok:
            failed += 1

    print()
    if failed == 0:
        print(f"Todos los smokes pasaron ({len(cases)}/{len(cases)}).")
        return 0
    print(f"Smokes fallidos: {failed}/{len(cases)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
