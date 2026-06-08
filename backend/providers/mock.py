"""
Provider mock: devuelve un itinerario plausible SIN llamar a Foundry.

El formato es idéntico al que devolverá Foundry (texto markdown), pero los
tokens se ponen a 0 para que en logs.jsonl quede claro que es una llamada
simulada. Esto es lo que pide el "Plan B" del enunciado.
"""
from __future__ import annotations

import random
import re
import time

from .base import Provider, ProviderResult


def _extraer(campo: str, texto: str, default: str = "—") -> str:
    """Intenta sacar un valor del prompt construido por la UI (formato Markdown-bullets)."""
    m = re.search(rf"-\s*\*\*{campo}\*\*:\s*(.+)", texto, flags=re.IGNORECASE)
    return m.group(1).strip() if m else default


def _mock_itinerario(prompt: str) -> str:
    destino = _extraer("Destino", prompt)
    dias_raw = _extraer("Duración", prompt, "3 días")
    intereses = _extraer("Intereses", prompt)
    presupuesto_raw = _extraer("Presupuesto", prompt, "1.000 EUR")

    try:
        dias = int(re.search(r"\d+", dias_raw).group(0))
    except Exception:
        dias = 3
    dias = max(1, min(dias, 14))

    actividades_pool = [
        ("Recorrido por el casco antiguo", 0, "cultura", 2),
        ("Visita al templo / catedral emblemático", 8, "cultura", 1.5),
        ("Mirador panorámico", 5, "ocio", 1.0),
        ("Mercado / bazar local", 10, "gastronomia", 1.5),
        ("Museo principal de la ciudad", 15, "cultura", 2.0),
        ("Barrio histórico", 0, "cultura", 1.5),
        ("Ruta de tapas o street food", 22, "gastronomia", 2.0),
        ("Parque urbano emblemático", 0, "naturaleza", 1.5),
        ("Comida en restaurante local", 18, "gastronomia", 1.0),
    ]
    rng = random.Random(f"{destino}|{dias}|{intereses}")
    lines = [
        f"## Itinerario para **{destino}** — {dias} día(s)",
        f"_Presupuesto: {presupuesto_raw} · Intereses: {intereses}_",
        "",
        "> ℹ️ Respuesta generada por el provider **mock** (no se ha llamado a DeepSeek).",
        "",
    ]
    total = 0.0
    for d in range(1, dias + 1):
        elegidos = rng.sample(actividades_pool, k=3)
        lines.append(f"### Día {d}")
        for nombre, coste, tipo, dur in elegidos:
            lines.append(f"- {nombre} — **{coste:.2f} €** _({tipo} · {dur}h)_")
            total += coste
        lines.append("")
    lines.append(f"**Total estimado:** {total:.2f} €")
    return "\n".join(lines)


class MockProvider(Provider):
    name = "mock"

    def generate(self, user_input: str, *, temperature: float, max_tokens: int) -> ProviderResult:
        # latencia simulada para que el campo latency_ms sea verosímil
        time.sleep(random.uniform(0.05, 0.20))
        return ProviderResult(
            text=_mock_itinerario(user_input),
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            deployment=None,
        )
