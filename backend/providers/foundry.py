"""
Provider de Azure AI Foundry → DeepSeek-V4-Flash.

Usa el SDK oficial de OpenAI apuntado a la base_url de Foundry,
exactamente como pide el enunciado del profesor.

Variables de entorno necesarias:
    AZURE_OPENAI_ENDPOINT          (informativo, no se usa directamente)
    AZURE_OPENAI_BASE_URL          https://cursoai-resource.services.ai.azure.com/openai/v1
    AZURE_OPENAI_DEPLOYMENT_NAME   DeepSeek-V4-Flash
    AZURE_OPENAI_API_KEY           (secreto, en .env)
"""
from __future__ import annotations

import logging
import os
import time

from .base import Provider, ProviderError, ProviderResult, ProviderTimeout


log = logging.getLogger("travel-buddy.foundry")

# Política de reintentos (S4 — fiabilidad):
# 1 reintento solo en caso de timeout/conexión transitoria, con backoff de 1 s.
# NO se reintentan errores 4xx (auth, validación, etc.): no son transitorios.
RETRY_ATTEMPTS = 1
RETRY_BACKOFF_S = 1.0
TIMEOUT_S = 30


SYSTEM_PROMPT = """Eres un planificador de viajes meticuloso y CONCISO.
Cuando el usuario te pase los datos de un viaje (destino, días, presupuesto,
cobertura del presupuesto e intereses), devuelves un itinerario en Markdown.

Reglas de FORMATO (estrictas — la respuesta no debe pasar de ~500 tokens):
- Encabezado por día: "### Día N: tema corto" (sin descripciones largas).
- Máximo 3 actividades por día, una por línea, formato:
    "- Nombre concreto — COSTE DIVISA (categoría)"
- Nada de párrafos introductorios, ni "Mañana/Mediodía/Tarde", ni emojis.
- Cierra con "**Total estimado:** X DIVISA" en la última línea.

Reglas de CONTENIDO (inquebrantables):
- Usa solo lugares REALES y conocidos del destino.
- El total estimado debe ser <= al presupuesto siempre que sea razonable.
  Si no es posible, lo dejas excedido y lo indicas al final.
- Respeta la cobertura: "solo actividades" no suma alojamiento ni comidas;
  "actividades + comidas" no suma alojamiento; "todo incluido" prorratea todo.
- Usa siempre la divisa que el usuario indique en su petición.
"""


class FoundryProvider(Provider):
    name = "foundry"

    def __init__(self) -> None:
        self.base_url = os.getenv("AZURE_OPENAI_BASE_URL", "").strip()
        self.api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
        self.deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "DeepSeek-V4-Flash").strip()
        if not (self.base_url and self.api_key and self.deployment):
            raise ProviderError(
                "Foundry no está configurado: faltan AZURE_OPENAI_BASE_URL, "
                "AZURE_OPENAI_API_KEY o AZURE_OPENAI_DEPLOYMENT_NAME en el entorno."
            )

        # Importamos perezosamente para que el mock siga funcionando sin el SDK.
        from openai import OpenAI  # type: ignore

        self._client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            default_headers={"api-key": self.api_key},
        )

    def generate(self, user_input: str, *, temperature: float, max_tokens: int) -> ProviderResult:
        from openai import APITimeoutError, APIConnectionError  # type: ignore

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_input},
        ]
        last_transient_error: Exception | None = None

        for attempt in range(RETRY_ATTEMPTS + 1):  # 1 intento + 1 reintento = 2 totales
            try:
                resp = self._client.chat.completions.create(
                    model=self.deployment,
                    messages=messages,
                    # Tope obligatorio: el enunciado limita a max 600.
                    max_tokens=min(int(max_tokens), 600),
                    temperature=float(temperature),
                    timeout=TIMEOUT_S,
                )
                break  # éxito → salimos del bucle
            except (APITimeoutError, APIConnectionError) as exc:
                # Errores transitorios → backoff y reintento si quedan intentos
                last_transient_error = exc
                if attempt < RETRY_ATTEMPTS:
                    log.warning("Foundry transient error (intento %d/%d): %s. Reintentando en %ss...",
                                attempt + 1, RETRY_ATTEMPTS + 1, exc, RETRY_BACKOFF_S)
                    time.sleep(RETRY_BACKOFF_S)
                    continue
                # Sin más reintentos → propagamos
                if isinstance(exc, APITimeoutError):
                    raise ProviderTimeout(str(exc)) from exc
                raise ProviderError(f"No se pudo conectar con Foundry: {exc}") from exc
            except Exception as exc:
                # Errores no transitorios (auth, validación, etc.) → NO se reintentan
                raise ProviderError(str(exc)) from exc

        try:
            text = resp.choices[0].message.content or ""
        except Exception as exc:
            raise ProviderError(f"Respuesta de Foundry sin contenido: {exc}") from exc

        usage = getattr(resp, "usage", None)
        return ProviderResult(
            text=text,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
            total_tokens=getattr(usage, "total_tokens", 0) if usage else 0,
            deployment=self.deployment,
        )
