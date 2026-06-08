# Travel-Buddy AI

**Autor:** Jacobo Becerra Louro · **Licencia:** MIT · **Repo:** https://github.com/jacobobecerral/Travel-Buddy-AI

Planificador de viajes basado en IA generativa. Una persona introduce
destino, días, presupuesto e intereses, y la app devuelve un itinerario
estructurado en Markdown.

Proyecto académico desarrollado por **Jacobo Becerra Louro** para la
Práctica 12 del módulo de Programación de IA (3ª evaluación, curso 2025-2026).
Trabajo individual — Grupo G4.

**Estado actual (sesión 3 — Calidad + tests):** vertical slice estable
con `LLM_PROVIDER=mock` por defecto y `LLM_PROVIDER=foundry` para
Azure AI Foundry → DeepSeek-V4-Flash. Métrica IVE definida y medida
sobre 15 casos automatizados con `pytest`.

---

## Arquitectura

```
  Usuario
     |
     v
 [ UI Gradio ]  --HTTP POST /predict-->  [ FastAPI backend ]  -->  [ Provider ]
  ui/app.py                              backend/app.py            mock      (por defecto)
                                                                   foundry   (DeepSeek-V4-Flash)
                                                                       |
                                                                       v
                                                                  logs.jsonl (JSONL)
```

---

## Instalación (Windows)

Requiere Python 3.10+.

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

## Variables de entorno

Edita `.env` (NO se sube al repo: está en `.gitignore`).

| Variable                       | Valor                                                            | Notas                                                  |
| ------------------------------ | ---------------------------------------------------------------- | ------------------------------------------------------ |
| `LLM_PROVIDER`                 | `mock` \| `foundry`                                              | `mock` no requiere credenciales                        |
| `GROUP_ID`                     | `G1`..`G6`                                                       | **Obligatorio** para `logs.jsonl`                      |
| `BACKEND_URL`                  | `http://127.0.0.1:8000`                                          | Lo lee la UI                                           |
| `LOG_PATH`                     | `logs.jsonl`                                                     | Ruta del fichero JSONL de uso                          |
| `AZURE_OPENAI_BASE_URL`        | `https://cursoai-resource.services.ai.azure.com/openai/v1`       | Lo usa el SDK de OpenAI                                |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | `DeepSeek-V4-Flash`                                              | **Tal cual**                                           |
| `AZURE_OPENAI_API_KEY`         | _(secreto)_                                                      | Nunca commitear                                        |

---

## Cómo ejecutarlo

En **dos terminales** distintas (CMD/PowerShell):

```bat
:: Terminal 1 — backend
uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

```bat
:: Terminal 2 — UI
python ui\app.py
:: abre http://127.0.0.1:7860 en el navegador
```

Sanity check:

```bat
curl http://127.0.0.1:8000/health
:: {"ok":true,"provider":"mock","deployment":"DeepSeek-V4-Flash","group_id":"G4"}
```

---

## Contrato `POST /predict`

### Request

```json
{
  "input": "Planifícame este viaje:\n- Destino: Tokio y Kioto\n- Duración: 5 días\n...",
  "options": { "temperature": 0.2, "max_tokens": 600 }
}
```

### Response OK (200)

```json
{
  "ok": true,
  "output": "## Itinerario para Tokio y Kioto — 5 día(s)\n### Día 1: ...\n- ...",
  "meta": {
    "provider": "foundry",
    "deployment": "DeepSeek-V4-Flash",
    "latency_ms": 1834,
    "prompt_tokens": 142,
    "completion_tokens": 384,
    "total_tokens": 526,
    "request_id": "0d2c5d12-..."
  }
}
```

### Response ERROR (4xx/5xx)

```json
{
  "ok": false,
  "error": {
    "code": "INVALID_INPUT",
    "message": "La petición no cumple el esquema esperado.",
    "details": { "errors": [ ... ] }
  },
  "meta": { "request_id": "...", "latency_ms": 12 }
}
```

Códigos: `INVALID_INPUT` (400/422) · `PROVIDER_ERROR` (502) · `PROVIDER_TIMEOUT` (504) · `INTERNAL_ERROR` (500).

---

## Calidad — Métrica IVE (sesión 3)

**IVE = Índice de Viabilidad Económica**: porcentaje de respuestas en las
que el itinerario generado respeta el presupuesto del usuario.

Para cada respuesta:
1. Se valida el formato (N encabezados `### Día N` + línea `**Total estimado:** X`).
2. Se extrae el número del "Total estimado".
3. **OK** si `total_estimado <= presupuesto`; **FAIL** si excede, no se puede parsear, o el formato es inválido.

Métrica secundaria (control de formato) reportada aparte para no enmascarar el IVE.

### Ejecutar la suite

```bat
pytest -v tests/test_quality.py
```

- Lee 15 casos de `tests/cases.jsonl` (id, destino, días, presupuesto, divisa, cobertura, intereses).
- Usa el `TestClient` de FastAPI: no requiere arrancar `uvicorn` aparte.
- Por defecto usa `LLM_PROVIDER=mock` (reproducible, sin consumir tokens).
- Para tirar contra Foundry: `set LLM_PROVIDER=foundry & pytest -v tests/test_quality.py`.
- Genera `tests/results.csv` con una fila por caso e imprime un resumen al final.

Resultado actual (con mock, sandbox):

```
======================================================================
  Métrica IVE (Índice de Viabilidad Económica) — provider=mock
  IVE     :  15/15 OK   (100.0 %)
  Formato :  15/15 OK   (100.0 %)
======================================================================
```

---

## Logs (`logs.jsonl`)

Cada llamada que llega al provider se apenda como **una línea JSON**:

```json
{"ts":"2026-05-29T15:34:21+00:00","group_id":"G4","exercise_id":"P12-S2",
 "request_id":"0d2c5d12-...","deployment":"DeepSeek-V4-Flash","provider":"foundry",
 "prompt_tokens":142,"completion_tokens":384,"total_tokens":526,"latency_ms":1834}
```

Resumen agregado: `curl http://127.0.0.1:8000/summary`.

---

## Smoke tests (humo)

Para validar rápido sin pytest, con el backend corriendo:

```bat
python tests\run_smoke.py
```

---

## Operación y coste (sesión 4)

Medidos contra Azure AI Foundry / DeepSeek-V4-Flash con la suite de 15 casos
de `tests/test_quality.py` (concurrencia = 1, secuencial).

| Métrica            | Valor                                    |
| ------------------ | ---------------------------------------- |
| N peticiones       | 25                                       |
| Latencia p50       | 3.97 s                                   |
| Latencia p95       | 9.88 s                                   |
| Latencia media     | 5.49 s                                   |
| Tokens por request | 617 (media; total 15.423 en 25 reqs)     |
| Coste por request  | 0,1851 €  (= 617 × 0,0003 €/token)       |
| **Coste / 1k req** | **≈ 185,08 €**                           |

**Fiabilidad** (medidas implementadas):
- Timeout de 30 s en el SDK de OpenAI + 45 s en la UI (cliente Gradio).
- 1 reintento automático con backoff de 1 s en errores transitorios
  (`APITimeoutError`, `APIConnectionError`). Errores 4xx no se reintentan.
- Tope `max_tokens=600` impuesto por el enunciado (también acota el coste).
- Validación Pydantic en `POST /predict` que rechaza inputs malformados antes
  de llegar al modelo (coste cero en errores de entrada).
- Errores estructurados consistentes: `INVALID_INPUT / PROVIDER_ERROR /
  PROVIDER_TIMEOUT / INTERNAL_ERROR` con código + mensaje entendible + detalles.
- Logging por petición en `logs.jsonl` con `request_id`, latencia y tokens.

---

## Roadmap

- **S3 (27/05) ✅** Calidad + tests: 15 casos, métrica IVE, errores estructurados.
- **S4 (04/06) ✅** Operación + coste: p50/p95, €/1k requests, reintentos.
- **Final (11/06)** Demo + informe + UX pulida.

---

## Autor

**Jacobo Becerra Louro**
Grupo G4 · Programación de IA (3ª evaluación, curso 2025-2026)
Práctica 12 — Travel-Buddy AI (trabajo individual)

Repo: https://github.com/jacobobecerral/Travel-Buddy-AI
Licencia: MIT (ver fichero `LICENSE`)

Si reutilizas este proyecto o partes de él, una mención al autor es suficiente.
