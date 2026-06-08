"""
Travel-Buddy AI - Backend FastAPI (sesión 2 con Foundry/DeepSeek).

Endpoints:
    POST /predict   -> genera un itinerario llamando al provider activo
    GET  /health    -> sanity check (provider, deployment)
    GET  /summary   -> resumen agregado de logs.jsonl (útil para el checkpoint)

Variables de entorno (ver .env.example):
    LLM_PROVIDER                  mock | foundry
    GROUP_ID                      G1..G6
    AZURE_OPENAI_BASE_URL         https://cursoai-resource.services.ai.azure.com/openai/v1
    AZURE_OPENAI_DEPLOYMENT_NAME  DeepSeek-V4-Flash
    AZURE_OPENAI_API_KEY          (secreto)
    LOG_PATH                      logs.jsonl (por defecto)
"""
from __future__ import annotations

import logging
import os
import time
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .logging_utils import log_call, summarize_logs
from .providers import get_provider
from .providers.base import ProviderError, ProviderTimeout
from .schemas import (
    ErrorBody,
    ErrorCode,
    Meta,
    PredictRequest,
    PredictResponseError,
    PredictResponseOK,
)

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("travel-buddy")

app = FastAPI(
    title="Travel-Buddy AI",
    version="0.3.0",
    description="Planificador de viajes vía Azure AI Foundry (DeepSeek-V4-Flash).",
)

_provider = get_provider()
log.info("Provider activo: %s", _provider.name)
log.info("GROUP_ID=%s LOG_PATH=%s", os.getenv("GROUP_ID", "G?"), os.getenv("LOG_PATH", "logs.jsonl"))


def _error_response(
    code: ErrorCode,
    message: str,
    *,
    status: int,
    request_id: str,
    started: float,
    details: dict | None = None,
) -> JSONResponse:
    body = PredictResponseError(
        error=ErrorBody(code=code, message=message, details=details or {}),
        meta={"request_id": request_id, "latency_ms": int((time.time() - started) * 1000)},
    )
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"))


@app.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "provider": _provider.name,
        "deployment": os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "DeepSeek-V4-Flash"),
        "group_id": os.getenv("GROUP_ID", "G?"),
    }


@app.get("/summary")
def summary() -> dict:
    return summarize_logs()


@app.post("/predict")
async def predict(request: Request) -> JSONResponse:
    started = time.time()
    request_id = str(uuid.uuid4())

    # 1) Parsear body
    try:
        raw = await request.json()
    except Exception as exc:
        return _error_response(
            ErrorCode.INVALID_INPUT, "El body de la petición debe ser JSON válido.",
            status=400, request_id=request_id, started=started,
            details={"hint": str(exc)},
        )

    # 2) Validar esquema
    try:
        req = PredictRequest.model_validate(raw)
    except ValidationError as exc:
        return _error_response(
            ErrorCode.INVALID_INPUT, "La petición no cumple el esquema esperado.",
            status=422, request_id=request_id, started=started,
            details={"errors": exc.errors()},
        )

    # 3) Llamar al provider
    try:
        result = _provider.generate(
            req.input,
            temperature=req.options.temperature,
            max_tokens=req.options.max_tokens,
        )
    except ProviderTimeout as exc:
        log.warning("[%s] timeout: %s", request_id, exc)
        return _error_response(
            ErrorCode.PROVIDER_TIMEOUT,
            "El modelo tardó demasiado en responder. Vuelve a intentarlo.",
            status=504, request_id=request_id, started=started,
        )
    except ProviderError as exc:
        log.warning("[%s] provider error: %s", request_id, exc)
        return _error_response(
            ErrorCode.PROVIDER_ERROR,
            "El servicio de IA devolvió una respuesta inesperada.",
            status=502, request_id=request_id, started=started,
            details={"reason": str(exc)},
        )
    except Exception as exc:
        log.exception("[%s] internal error", request_id)
        return _error_response(
            ErrorCode.INTERNAL_ERROR, "Error interno del servidor.",
            status=500, request_id=request_id, started=started,
            details={"reason": str(exc)},
        )

    latency_ms = int((time.time() - started) * 1000)

    # 4) Logear (obligatorio por enunciado)
    log_call(
        request_id=request_id,
        provider=_provider.name,
        deployment=result.deployment,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        latency_ms=latency_ms,
    )

    # 5) Devolver respuesta OK
    response = PredictResponseOK(
        output=result.text,
        meta=Meta(
            provider=_provider.name,
            deployment=result.deployment,
            latency_ms=latency_ms,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            total_tokens=result.total_tokens,
            request_id=request_id,
        ),
    )
    log.info(
        "[%s] OK provider=%s tokens=%d latency=%dms",
        request_id, _provider.name, result.total_tokens, latency_ms,
    )
    return JSONResponse(status_code=200, content=response.model_dump(mode="json"))
