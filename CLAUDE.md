# CLAUDE.md — Gestor de Vida

App personal para gestionar tareas por áreas de vida (trabajo, casa, salud…), con ayudas de IA opcionales. Un único usuario, en local. Prototipo personal que pasará a uso diario, no un producto.

Lee también `PLAN.md`: define las fases. Trabaja solo en la fase activa y no adelantes funcionalidades de fases posteriores.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLModel, SQLite.
- **Frontend:** HTML + CSS + JavaScript sin frameworks ni build, servido por el propio FastAPI (mismo origen, sin CORS).
- **IA:** SDK oficial `anthropic`, solo desde `backend/ai.py`.
- **Calidad:** `pytest` para tests y `ruff` como linter y formateador.
- **Arranque:** `uvicorn backend.main:app --reload` (solo `localhost`; ver «Acceso desde el móvil»).

## Estructura

```
backend/
  main.py          # app FastAPI, monta routers y sirve frontend/
  db.py            # motor a partir de DATABASE_URL, sesión, PRAGMA foreign_keys
  models.py        # SQLModel: Area, Tarea
  ai.py            # ÚNICO punto de contacto con la API de Anthropic
  routers/         # tareas.py, areas.py, stats.py, ia.py, backup.py
frontend/
  index.html
  css/styles.css
  js/api.js        # todas las llamadas fetch a /api
  js/app.js        # renderizado y eventos
tests/             # pytest; conftest.py con fixture de BD en memoria
scripts/
  seed_demo.py     # datos de demostración (solo data/demo.db)
  eval_ia.py       # evaluación manual de prompts (no es parte de pytest)
data/              # bases de datos SQLite (en .gitignore)
```

## Configuración (`.env`, ver `.env.example`)

| Variable | Obligatoria | Uso |
| --- | --- | --- |
| `DATABASE_URL` | No (por defecto `sqlite:///data/gestor.db`) | Base de datos de la app |
| `ANTHROPIC_API_KEY` | No | Sin ella, las funciones de IA se desactivan |
| `ANTHROPIC_MODEL` | No | Modelo de Claude; cambiar de modelo es cambiar esta variable |
| `APP_PIN` | No | PIN para acceder a `/api` desde otros dispositivos |
| `TZ` | No (por defecto `Europe/Madrid`) | Zona horaria para mostrar fechas y calcular «hoy» y semanas |

## Modelo de datos

**Area:** `id`, `nombre`, `color`.

**Tarea:** `id`, `titulo`, `descripcion`, `area_id` (FK Area), `estado` (`pendiente` | `en_curso` | `hecha`), `prioridad` (1–3), `fecha_limite` (fecha, opcional), `parent_id` (FK Tarea, opcional), `creada_en` (datetime UTC), `completada_en` (datetime UTC, opcional).

**Revision:** `id`, `semana` (clave ISO única, p. ej. `2026-W49`), `creada_en` (UTC), `resumen`, `cifras` (JSON calculado en código), `propuestas` (JSON; cada una `pendiente` | `aplicada` | `descartada`). Una por semana; se incluye en exportar/importar.

- Índices en `area_id`, `estado`, `fecha_limite` y `parent_id`.
- **Subtareas: como máximo 1 nivel.** Una tarea con `parent_id` no puede tener subtareas ni descomponerse. La API lo valida (422).
- Borrar una tarea borra sus subtareas (cascada).
- **Estadísticas:** cuentan todas las tareas, padres y subtareas por igual.

## Reglas

1. **Solo la fase activa.** No añadas funcionalidades de fases posteriores ni dependencias no listadas sin preguntar.
2. **Tests con cada endpoint.** Cada endpoint nuevo llega con su test.
3. **La clave de API nunca sale del servidor.** Todas las llamadas a Anthropic pasan por `backend/ai.py`; el navegador nunca ve la clave.
4. **La IA propone, el usuario confirma.** Nada generado por la IA se guarda sin confirmación explícita.
5. **Funciona sin IA.** Sin `ANTHROPIC_API_KEY`, o si la API falla, el núcleo funciona y la interfaz muestra un aviso.
6. **Código y nombres en español** para el dominio (`tarea`, `area`), y en inglés lo técnico estándar.
7. **Un commit por fase** con el mensaje indicado en `PLAN.md`.
8. **Fuera de alcance:** calendario, email, login con usuarios, despliegue en internet.
9. **Base de datos aislada.** Los tests usan SQLite en memoria mediante una fixture de pytest (`conftest.py`) y nunca tocan `data/`. `scripts/seed_demo.py` solo escribe en `data/demo.db` y se niega a escribir en otra ruta.
10. **Cambio de esquema = exportar, borrar la BD, importar.** `create_all` no modifica tablas existentes. Antes de cambiar un modelo: `GET /api/export`, borrar el `.db`, arrancar y hacer `POST /api/import`. Alembic solo cuando se cambie el esquema más de una vez al mes con datos reales.
11. **Anti-XSS.** En el frontend, usar siempre `textContent` o `createElement`. Prohibido `innerHTML` (y `insertAdjacentHTML`, `outerHTML`) con datos del usuario, de la IA o de un JSON importado.
12. **Límites de la IA** (en `ai.py`):
    - Cliente `Anthropic(timeout=30, max_retries=2)`.
    - `max_tokens` definido como constante por función (captura, descomponer, hoy, revisión).
    - Texto de captura: 500 caracteres como máximo (validado en la API, 422).
    - A «¿Qué hago hoy?» y a la revisión semanal se envían como máximo 50 tareas, ordenadas por `fecha_limite` (las vacías al final) y después por prioridad.
13. **Fechas y semanas.**
    - Zona horaria `Europe/Madrid` (variable `TZ`).
    - Datetimes guardados en UTC; se muestran en hora local.
    - Semanas ISO, de lunes a domingo; «esta semana» se calcula en hora local.
    - A la IA se le pasan siempre la fecha de hoy y el día de la semana en hora local.
14. **Acceso desde el móvil.** Por defecto la app escucha solo en `127.0.0.1`. Solo se arranca con `--host 0.0.0.0` si `APP_PIN` está definido; en ese caso un middleware exige el PIN (cabecera `X-App-Pin`) en todas las rutas `/api` y responde 401 si falta o no coincide.
15. **Calidad al cerrar cada fase:** ejecutar `ruff check .`, `ruff format .` y `pytest`; los tres deben pasar antes del commit. Dependencias con versión fijada (`==`) en `requirements.txt`.
