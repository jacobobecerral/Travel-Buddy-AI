"""
Construcción del prompt textual a partir de los campos estructurados de la UI.

Compartido entre `ui/app.py` y la suite de tests (`tests/test_quality.py`),
para que el contenido del campo `input` que recibe `POST /predict` sea
exactamente el mismo en producción y en tests.
"""
from __future__ import annotations

from typing import Iterable, List


COBERTURA_LABEL = {
    "solo_actividades": "solo actividades (entradas, tours, ocio)",
    "actividades_y_comidas": "actividades + comidas",
    "todo_incluido": "todo incluido (actividades + comidas + alojamiento + transporte interno)",
}


def build_prompt(
    destino: str,
    dias: int,
    monto: float,
    divisa: str,
    cobertura: str,
    intereses: Iterable[str],
) -> str:
    intereses_clean: List[str] = [s.strip() for s in intereses if s and s.strip()]
    return (
        "Planifícame este viaje:\n\n"
        f"- **Destino**: {destino.strip()}\n"
        f"- **Duración**: {int(dias)} días\n"
        f"- **Presupuesto**: {float(monto):.0f} {divisa} "
        f"(cobertura: {COBERTURA_LABEL.get(cobertura, cobertura)})\n"
        f"- **Intereses**: {', '.join(intereses_clean) or '—'}\n\n"
        "Devuelve un itinerario en Markdown con un encabezado por día y los "
        "costes en la misma divisa que el presupuesto. Cierra con el total estimado."
    )
