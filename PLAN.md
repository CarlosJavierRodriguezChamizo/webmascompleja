# PLAN.md — Gestor de Vida

Fases en orden. Cada una termina con un «Hecho cuando…» verificable, `ruff check .`, `ruff format .` y `pytest` en verde, y un commit.

---

## Fase 0 — Esqueleto

- Estructura de carpetas de `CLAUDE.md`.
- `requirements.txt` con versiones fijadas (`==`): fastapi, uvicorn, sqlmodel, python-dotenv, anthropic, pytest, httpx, ruff.
- `pyproject.toml` con la configuración de `ruff`.
- `.env.example` con `DATABASE_URL`, `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `APP_PIN`, `TZ`.
- `.gitignore` con `.env`, `data/*.db`, `__pycache__/`, `.venv/`.
- `GET /api/health` y `frontend/index.html` mínimo servido por FastAPI.
- `tests/conftest.py` con la fixture de SQLite en memoria y un test de `/api/health`.

**Hecho cuando:** `uvicorn backend.main:app` muestra la página en `localhost:8000`, `/api/health` responde `{"ok": true}` y ruff y pytest pasan.

**Prompt:** «Fase 0 de PLAN.md: crea el esqueleto siguiendo CLAUDE.md. No añadas modelos todavía.»

**Commit:** `feat: fase 0 — esqueleto del proyecto`

---

## Fase 1 — Modelo y API

- `backend/db.py`: motor a partir de `DATABASE_URL`; `PRAGMA foreign_keys=ON` en cada conexión (evento `connect`).
- Modelos `Area` y `Tarea` según `CLAUDE.md`, con índices en `area_id`, `estado`, `fecha_limite` y `parent_id`.
- CRUD `/api/areas` y `/api/tareas` (filtros por área y estado).
- Validación de subtareas de 1 nivel: crear una subtarea de una subtarea devuelve 422.
- Borrar una tarea borra sus subtareas.
- **Copia de seguridad:** `GET /api/export` (JSON con áreas y tareas) y `POST /api/import` (reemplaza el contenido, en una transacción).
- **PIN opcional:** middleware que, si `APP_PIN` está definido, exige `X-App-Pin` en `/api/*`.
- Tests: CRUD, validación de subtareas, **borrado en cascada**, ida y vuelta export → import, PIN (con y sin `APP_PIN`).

**Hecho cuando:** todos los endpoints responden en `/docs`, exportar e importar devuelve los mismos datos, borrar un padre no deja subtareas huérfanas y los tests no tocan `data/`.

**Prompt:** «Fase 1 de PLAN.md: modelos, CRUD, export/import, PIN y tests.»

**Commit:** `feat: fase 1 — modelo de datos, API, copia de seguridad y PIN`

---

## Fase 2 — Interfaz

- Lista de tareas agrupada por área, con filtros por estado.
- Crear, editar, completar y borrar tareas; mostrar subtareas bajo su padre (1 nivel).
- Botones «Exportar» e «Importar» en ajustes.
- Si la API responde 401, pedir el PIN, guardarlo en `localStorage` y enviarlo en `api.js`.
- Diseño responsive. Para probar en el móvil: DevTools en local; en un móvil real, solo con `APP_PIN` y `--host 0.0.0.0`.
- Todo el renderizado con `textContent` y `createElement` (regla anti-XSS).

**Hecho cuando:** se puede gestionar el día a día solo desde la interfaz, se ve bien a 375 px de ancho y una tarea titulada `<img src=x onerror=alert(1)>` se muestra como texto.

**Prompt:** «Fase 2 de PLAN.md: interfaz sin frameworks, siguiendo la regla anti-XSS.»

**Commit:** `feat: fase 2 — interfaz web`

---

## Fase 3 — Dashboard

- `GET /api/stats`: pendientes por área, vencidas, hechas esta semana (semana ISO en hora local) y racha.
- Las estadísticas cuentan todas las tareas, padres y subtareas.
- Vista de dashboard en el frontend.
- `scripts/seed_demo.py`: genera datos de demostración **solo en `data/demo.db`**; aborta si `DATABASE_URL` apunta a otra base de datos.
- Tests de `/api/stats`, incluido el límite de semana (tarea cerrada el domingo a las 23:30 hora de Madrid cuenta en esa semana).

**Hecho cuando:** con `DATABASE_URL=sqlite:///data/demo.db` y los datos de demostración, los números del dashboard coinciden con un recuento manual de la lista.

**Prompt:** «Fase 3 de PLAN.md: estadísticas y dashboard; seed_demo solo en demo.db.»

**Commit:** `feat: fase 3 — dashboard y datos de demostración`

---

## Fase 4 — IA: captura, descomposición y «¿Qué hago hoy?»

- `backend/ai.py`:
  - Cliente `Anthropic(timeout=30, max_retries=2)`; modelo desde `ANTHROPIC_MODEL`.
  - Constantes `max_tokens` por función.
  - Todo prompt incluye la fecha de hoy y el día de la semana en hora local.
  - Si no hay clave o la llamada falla, error controlado (la interfaz muestra un aviso).
- **Captura rápida** `POST /api/ia/captura`: texto libre (máx. 500 caracteres, si no 422) → propuesta de tarea (título, área, fecha, prioridad) que el usuario confirma o edita antes de guardar. «El sábado» se resuelve según la fecha que se pasa.
- **Descomponer** `POST /api/ia/descomponer/{id}`: propone subtareas; 422 si la tarea ya es una subtarea.
- **¿Qué hago hoy?** `POST /api/ia/hoy`: envía como máximo 50 pendientes, ordenadas por fecha límite y prioridad; devuelve una selección razonada.
- Tests con la IA simulada (mock): validaciones, límites, tope de 50 tareas y comportamiento sin clave.
- `scripts/eval_ia.py`: 12 frases de captura reales con su resultado esperado (título, área, fecha, prioridad); llama a la API real y muestra aciertos. Se ejecuta a mano al cambiar prompts o modelo; **no forma parte de pytest**.

**Hecho cuando:** cada función responde en menos de 10 s, nada se guarda sin confirmar, la app funciona sin clave y `eval_ia.py` acierta al menos 10 de 12.

**Prompt:** «Fase 4 de PLAN.md: ai.py con límites, tres funciones de IA, tests con mock y eval_ia.py.»

**Commit:** `feat: fase 4 — funciones de IA con confirmación`

---

## Fase 5 — Revisión semanal con IA

- `POST /api/ia/revision`: resumen de la semana ISO (hechas, pendientes, vencidas) y propuestas para la siguiente; como máximo 50 tareas, ordenadas por fecha límite y prioridad.
- La revisión se guarda una vez por semana (no se regenera en cada clic).
- Las propuestas de la IA se aplican solo tras confirmarlas.
- Volver a ejecutar `eval_ia.py` antes de cerrar la fase.

**Hecho cuando:** la revisión del domingo resume la semana correcta, se puede releer después y aplicar sus propuestas de una en una.

**Prompt:** «Fase 5 de PLAN.md: revisión semanal guardada, con confirmación.»

**Commit:** `feat: fase 5 — revisión semanal`

---

## Fase 6 — Pulido

- Atajos de teclado, estados vacíos y mensajes de error claros.
- Revisión de uso en el móvil (con `APP_PIN`).
- README con instalación, variables de `.env`, copia de seguridad y regla de cambio de esquema.

**Hecho cuando:** una persona nueva instala y usa la app siguiendo solo el README.

**Prompt:** «Fase 6 de PLAN.md: pulido y README.»

**Commit:** `chore: fase 6 — pulido y documentación`

---

## Cuando crezca (no planificado)

- Alembic: si el esquema cambia más de una vez al mes con datos reales.
- Paginación en `GET /api/tareas`: a partir de unas 1.000 tareas visibles.
- Login real, PostgreSQL y `user_id`: solo si se despliega en internet o la usa más de una persona.
