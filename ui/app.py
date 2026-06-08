"""
Travel-Buddy AI - UI Gradio (vertical slice, sesión 2 con Foundry/DeepSeek).

Una pantalla, un formulario, una salida, un área de error.
La UI sigue siendo estructurada (campos), pero internamente construye un
prompt textual que se envía como `input` al backend, respetando el contrato
genérico del enunciado del profesor.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Tuple

# Hacemos accesible el paquete `backend` cuando se lanza esta UI con
# `python ui/app.py` (sin esto, Python solo mira dentro de ui/).
# pytest no lo necesita porque añade rootdir al sys.path por su cuenta.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import gradio as gr
import requests
from dotenv import load_dotenv

from backend.prompt_builder import build_prompt

load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT_S = 60

DIVISA_SIMBOLO = {"EUR": "€", "USD": "$", "GBP": "£", "JPY": "¥"}


def _build_prompt_from_csv(
    destino: str, dias: int, monto: float, divisa: str, cobertura: str, intereses_csv: str
) -> str:
    intereses = [s.strip() for s in (intereses_csv or "").split(",") if s.strip()]
    return build_prompt(destino, dias, monto, divisa, cobertura, intereses)


def _format_meta(meta: dict) -> str:
    parts = [
        f"provider: `{meta.get('provider', '?')}`",
        f"deployment: `{meta.get('deployment') or '—'}`",
        f"latencia: {meta.get('latency_ms', 0)} ms",
        f"tokens: {meta.get('prompt_tokens', 0)} in / {meta.get('completion_tokens', 0)} out (total {meta.get('total_tokens', 0)})",
        f"request_id: `{str(meta.get('request_id', ''))[:8]}…`",
    ]
    return "  ·  ".join(parts)


def planificar(
    destino: str,
    dias: int,
    presupuesto_monto: float,
    divisa: str,
    cobertura: str,
    intereses_csv: str,
) -> Tuple[str, dict, str]:
    """Devuelve (salida_markdown, payload_dict, mensaje_error)."""
    if not destino or not destino.strip():
        return "", {}, "El destino no puede estar vacío."

    prompt = _build_prompt_from_csv(destino, dias, presupuesto_monto, divisa, cobertura, intereses_csv)
    body = {"input": prompt, "options": {"temperature": 0.2, "max_tokens": 600}}

    try:
        resp = requests.post(f"{BACKEND_URL}/predict", json=body, timeout=TIMEOUT_S)
    except requests.Timeout:
        return "", {}, f"El backend ({BACKEND_URL}) no respondió en {TIMEOUT_S} s."
    except requests.RequestException as exc:
        return "", {}, f"No se pudo contactar con el backend en {BACKEND_URL}. ({exc})"

    try:
        payload = resp.json()
    except ValueError:
        return "", {}, f"El backend devolvió una respuesta no-JSON (status {resp.status_code})."

    if payload.get("ok"):
        out = payload["output"]
        meta = payload.get("meta", {})
        salida = f"{out}\n\n---\n<sub>{_format_meta(meta)}</sub>"
        return salida, payload, ""

    err = payload.get("error", {})
    code = err.get("code", "DESCONOCIDO")
    msg = err.get("message", "Ha ocurrido un error.")
    return "", payload, f"**[{code}]** {msg}"


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="Travel-Buddy AI") as demo:
        gr.Markdown(
            "# 🧳 Travel-Buddy AI\n"
            "_Vertical slice (sesión 2) — UI → backend `POST /predict` → "
            "Foundry / DeepSeek (o mock)._  \n"
            "Rellena el formulario y pulsa **Planificar viaje**."
        )

        with gr.Row():
            with gr.Column(scale=1):
                destino = gr.Textbox(label="Destino", value="Tokio y Kioto",
                                     placeholder="p. ej. Tokio y Kioto")
                dias = gr.Slider(label="Duración (días)", minimum=1, maximum=14, step=1, value=5)
                with gr.Row():
                    presupuesto_monto = gr.Number(
                        label="Presupuesto (monto)", value=1000, precision=2, minimum=1
                    )
                    divisa = gr.Radio(
                        label="Divisa", choices=["EUR", "USD", "GBP", "JPY"], value="EUR"
                    )
                cobertura = gr.Radio(
                    label="¿Qué cubre el presupuesto?",
                    choices=[
                        ("Solo actividades", "solo_actividades"),
                        ("Actividades + comidas", "actividades_y_comidas"),
                        ("Todo incluido (act. + comidas + alojamiento + transporte interno)", "todo_incluido"),
                    ],
                    value="actividades_y_comidas",
                )
                intereses = gr.Textbox(
                    label="Intereses (separados por coma)",
                    value="anime, cultura",
                    placeholder="anime, cultura, gastronomía",
                )
                btn = gr.Button("Planificar viaje", variant="primary")

            with gr.Column(scale=1):
                with gr.Tab("Itinerario"):
                    salida = gr.Markdown(value="_La salida del modelo aparecerá aquí._")
                with gr.Tab("Respuesta cruda (JSON)"):
                    json_out = gr.JSON(label="Respuesta del backend")
                error_box = gr.Markdown(visible=False)

        def _wrapped(*args):
            md, payload, err = planificar(*args)
            return (
                md or "_(sin salida)_",
                payload or {},
                gr.update(value=f"❌ {err}", visible=True) if err else gr.update(visible=False),
            )

        btn.click(
            fn=_wrapped,
            inputs=[destino, dias, presupuesto_monto, divisa, cobertura, intereses],
            outputs=[salida, json_out, error_box],
        )

        gr.Markdown(
            "---\n"
            "<sub>Backend en `BACKEND_URL` (por defecto http://127.0.0.1:8000). "
            "Provider controlado por `LLM_PROVIDER` (`mock` | `foundry`).</sub>"
        )
    return demo


if __name__ == "__main__":
    demo = build_ui()
    # `theme` cambió de sitio varias veces entre Gradio 4.x, 5.x y 6.x.
    # Lo omitimos: usa el tema por defecto (claro/oscuro según el sistema).
    demo.launch(server_name="127.0.0.1", server_port=7860)
