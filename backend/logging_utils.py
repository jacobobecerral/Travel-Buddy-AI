"""
Tracking de uso obligatorio (sesión 2): logs por llamada al modelo en logs.jsonl.

Cada entrada incluye:
  - ts             ISO timestamp con timezone
  - group_id       G1..G6 (variable de entorno GROUP_ID)
  - exercise_id    p. ej. "P12-S2"
  - request_id     UUID generado en el backend
  - deployment     "DeepSeek-V4-Flash" o null si mock
  - provider       "foundry" o "mock"
  - prompt_tokens, completion_tokens, total_tokens
  - latency_ms

El fichero es JSONL (una línea JSON por llamada) y se va apendeando.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
from typing import Optional


def _resolve_log_path() -> pathlib.Path:
    raw = os.getenv("LOG_PATH", "logs.jsonl")
    return pathlib.Path(raw).expanduser().resolve()


def log_call(
    *,
    request_id: str,
    provider: str,
    deployment: Optional[str],
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    latency_ms: int,
    exercise_id: str = "P12-S2",
) -> None:
    """Apenda una entrada al fichero de logs (JSONL). No lanza excepciones."""
    event = {
        "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "group_id": os.getenv("GROUP_ID", "G?"),
        "exercise_id": exercise_id,
        "request_id": request_id,
        "deployment": deployment,
        "provider": provider,
        "prompt_tokens": int(prompt_tokens or 0),
        "completion_tokens": int(completion_tokens or 0),
        "total_tokens": int(total_tokens or 0),
        "latency_ms": int(latency_ms or 0),
    }
    try:
        path = _resolve_log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        # Nunca rompemos la petición por culpa del log.
        import logging
        logging.getLogger("travel-buddy").exception("No se pudo escribir el log")


def summarize_logs(log_path: Optional[str] = None) -> dict:
    """Resumen agregado del fichero de logs (para README/checkpoint)."""
    path = pathlib.Path(log_path) if log_path else _resolve_log_path()
    if not path.exists():
        return {"calls": 0, "total_tokens": 0, "by_provider": {}}

    calls = 0
    total_tokens = 0
    by_provider: dict[str, dict[str, int]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        calls += 1
        total_tokens += int(ev.get("total_tokens") or 0)
        p = ev.get("provider", "?")
        bucket = by_provider.setdefault(p, {"calls": 0, "total_tokens": 0})
        bucket["calls"] += 1
        bucket["total_tokens"] += int(ev.get("total_tokens") or 0)
    return {"calls": calls, "total_tokens": total_tokens, "by_provider": by_provider}
