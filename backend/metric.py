"""
Métrica principal del proyecto — IVE (Índice de Viabilidad Económica).

Qué mide:
    El porcentaje de respuestas del modelo en las que el itinerario generado
    respeta el presupuesto declarado por el usuario.

Cómo se calcula:
    Para cada respuesta de POST /predict:
      1. Se hace una "comprobación de formato" sobre el texto Markdown:
         - debe contener N encabezados "### Día N" (uno por cada día pedido)
         - debe contener una línea "**Total estimado:** X DIVISA"
      2. Si el formato es OK, se extrae el número del Total estimado.
      3. Se compara con el presupuesto declarado en la petición.

Resultado por caso:
    OK   -> total_estimado <= presupuesto, formato válido.
    FAIL -> total_estimado > presupuesto, o la respuesta no tiene
            Total estimado parseable, o falta algún encabezado de día.

Resultado agregado del proyecto:
    IVE = (#OK / #casos_totales) * 100

Métrica secundaria de control (Conformidad de formato):
    % de respuestas que cumplen el formato estructural exigido. Se reporta
    aparte para que el IVE no se enmascare por culpa de respuestas
    sintácticamente rotas.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


_TOTAL_PATTERNS = [
    # **Total estimado:** 132.00 €  /  **Total estimado**: 132 EUR  /  Total estimado: 132,50
    r"\*{0,2}\s*Total\s+estimado\s*\*{0,2}\s*[:：]\s*\*{0,2}\s*([\d.,]+)",
]


def _normalize_number(raw: str) -> str:
    """Convierte un número en notación europea o anglo a punto decimal estándar.

    Ejemplos:
        "132"      -> "132"
        "132.00"   -> "132.00"
        "132,50"   -> "132.50"
        "1.000"    -> "1000"
        "1,000"    -> "1000"
        "1.234,56" -> "1234.56"
        "1,234.56" -> "1234.56"
    """
    has_comma = "," in raw
    has_dot = "." in raw
    if has_comma and has_dot:
        # Formato mixto: el último separador es el decimal
        if raw.rfind(",") > raw.rfind("."):
            return raw.replace(".", "").replace(",", ".")
        return raw.replace(",", "")
    if has_comma:
        parts = raw.split(",")
        # 1-2 dígitos tras la coma => decimal; si no, separador de miles
        if len(parts) == 2 and 1 <= len(parts[-1]) <= 2:
            return raw.replace(",", ".")
        return raw.replace(",", "")
    if has_dot:
        parts = raw.split(".")
        # Si el último grupo tiene 3 dígitos exactos y hay 2+ grupos => miles
        if len(parts) >= 2 and all(len(p) == 3 for p in parts[1:]):
            return raw.replace(".", "")
    return raw


def extract_total_estimado(text: str) -> Optional[float]:
    """Devuelve el Total estimado parseado del texto, o None si no se encuentra."""
    for pat in _TOTAL_PATTERNS:
        m = re.search(pat, text, re.IGNORECASE)
        if not m:
            continue
        try:
            return float(_normalize_number(m.group(1)))
        except ValueError:
            continue
    return None


@dataclass
class FormatCheck:
    n_dias_encontrados: int
    expected_dias: int
    tiene_total: bool

    @property
    def ok(self) -> bool:
        return self.n_dias_encontrados >= self.expected_dias and self.tiene_total


def check_format(text: str, expected_dias: int) -> FormatCheck:
    n_dias = len(re.findall(r"^\s*#{2,3}\s*Día\s+\d+", text, re.MULTILINE | re.IGNORECASE))
    if n_dias == 0:
        # Fallback: contar "Día N" sin ### (por si el modelo se sale del formato)
        n_dias = len(re.findall(r"\bDía\s+\d+\b", text, re.IGNORECASE))
    tiene_total = re.search(r"Total\s+estimado", text, re.IGNORECASE) is not None
    return FormatCheck(n_dias_encontrados=n_dias, expected_dias=expected_dias, tiene_total=tiene_total)


@dataclass
class IVEResult:
    ok: bool
    total: Optional[float]
    presupuesto: float
    margen: Optional[float]  # presupuesto - total (positivo = sobra, negativo = excede)
    reason: str


def compute_ive(text: str, presupuesto: float, expected_dias: int) -> IVEResult:
    fmt = check_format(text, expected_dias)
    if not fmt.tiene_total:
        return IVEResult(False, None, presupuesto, None, "sin línea 'Total estimado:'")
    total = extract_total_estimado(text)
    if total is None:
        return IVEResult(False, None, presupuesto, None, "número no parseable")
    margen = presupuesto - total
    if total <= presupuesto:
        return IVEResult(True, total, presupuesto, margen, f"OK (margen +{margen:.2f})")
    return IVEResult(False, total, presupuesto, margen, f"excede en {-margen:.2f}")
