"""
Contrato JSON estable de Travel-Buddy AI (sesión 2 - actualizado al enunciado
de Foundry/DeepSeek).

Forma de la petición:
    POST /predict
    {
      "input": "...",                              # prompt del usuario (string)
      "options": { "temperature": 0.2, "max_tokens": 600 }
    }

Forma de la respuesta OK:
    {
      "ok": true,
      "output": "...",                             # respuesta del modelo (string)
      "meta": {
        "provider": "foundry" | "mock",
        "deployment": "DeepSeek-V4-Flash" | null,
        "latency_ms": 1234,
        "prompt_tokens": 21,
        "completion_tokens": 10,
        "total_tokens": 31,
        "request_id": "uuid..."
      }
    }

Forma de la respuesta ERROR:
    {
      "ok": false,
      "error": { "code": "...", "message": "...", "details": {...} },
      "meta": { "request_id": "uuid...", "latency_ms": 12 }
    }
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------
class PredictOptions(BaseModel):
    # max_tokens tope blando: el profe limita a 600 en el wrapper de logging.
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=600, ge=16, le=600)


class PredictRequest(BaseModel):
    input: str = Field(..., min_length=1, max_length=8000)
    options: PredictOptions = Field(default_factory=PredictOptions)


# ---------------------------------------------------------------------------
# Response OK
# ---------------------------------------------------------------------------
class Meta(BaseModel):
    provider: str
    deployment: Optional[str] = None
    latency_ms: int
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    request_id: str


class PredictResponseOK(BaseModel):
    ok: bool = True
    output: str
    meta: Meta


# ---------------------------------------------------------------------------
# Response ERROR
# ---------------------------------------------------------------------------
class ErrorCode(str, Enum):
    INVALID_INPUT = "INVALID_INPUT"        # 400/422 - body mal formado o validación
    PROVIDER_ERROR = "PROVIDER_ERROR"      # 502 - Foundry/mock devolvió algo inesperado
    PROVIDER_TIMEOUT = "PROVIDER_TIMEOUT"  # 504 - timeout llamando al modelo
    INTERNAL_ERROR = "INTERNAL_ERROR"      # 500 - bug del backend


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class PredictResponseError(BaseModel):
    ok: bool = False
    error: ErrorBody
    meta: Dict[str, Any] = Field(default_factory=dict)
