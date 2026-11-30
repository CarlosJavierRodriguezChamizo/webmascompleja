# Gestor de Vida

App personal para organizar tareas por áreas de vida (trabajo, casa, salud…), con un dashboard semanal y ayudas de IA opcionales. Funciona en tu ordenador, para una sola persona, sin cuentas ni nube.

- **Tareas** con área, prioridad, fecha límite y subtareas (un nivel).
- **Dashboard**: abiertas, vencidas, hechas esta semana, racha y desglose por área.
- **IA opcional** (Claude): captura rápida en lenguaje natural, descomponer una tarea, «¿Qué hago hoy?» y revisión semanal. **La IA solo propone; nada se guarda sin tu confirmación.**
- **Copia de seguridad** en JSON (exportar e importar).

Stack: Python 3.12+, FastAPI, SQLModel, SQLite y HTML/CSS/JS sin frameworks ni build.

---

## 1. Instalación

Necesitas **Python 3.12 o superior** y **git**. Compruébalo:

```bash
python3 --version
```

Si no lo tienes (macOS): `brew install python@3.12`.

Descarga el proyecto, crea el entorno virtual e instala las dependencias:

```bash
git clone https://github.com/CarlosJavierRodriguezChamizo/webmascompleja.git
cd webmascompleja
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

> En Windows, activa el entorno con `.venv\Scripts\activate`.

## 2. Arrancar

Cada vez que abras una terminal nueva, entra en la carpeta y activa el entorno:

```bash
cd webmascompleja
source .venv/bin/activate
```

Después arranca la app:

```bash
python -m backend.servir
```

Abre **http://localhost:8000**. Para pararla: `Ctrl + C`.

La primera vez la app te pedirá crear un área. La base de datos se crea sola en `data/gestor.db`.

### Problemas frecuentes

| Mensaje | Solución |
| --- | --- |
| `command not found: python` | En macOS usa `python3` para crear el entorno; dentro del entorno activado ya funciona `python`. |
| `command not found: uvicorn` | No has activado el entorno: `source .venv/bin/activate`. |
| `No such file or directory: 'requirements.txt'` | No estás en la carpeta del proyecto: `cd webmascompleja`. |
| `Address already in use` | Ya hay otra copia corriendo. Ciérrala o usa `python -m backend.servir --puerto 8001`. |

## 3. Configuración (`.env`)

Todas las variables son opcionales.

| Variable | Por defecto | Para qué sirve |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///data/gestor.db` | Base de datos que usa la app. |
| `ANTHROPIC_API_KEY` | *(vacía)* | Activa las funciones de IA. Sin ella, la app funciona igual pero sin IA. |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | Modelo de Claude. `claude-sonnet-5-5` cuesta la mitad. |
| `APP_PIN` | *(vacía)* | PIN para usar la app desde el móvil (ver sección 6). |
| `TZ` | `Europe/Madrid` | Zona horaria para «hoy» y las semanas (lunes a domingo). |

**Nunca subas `.env` a git ni pegues tu clave en un chat.** `.env` ya está en `.gitignore`. Si una clave se expone, revócala en la consola de Anthropic y crea otra.

## 4. Uso

- **Nueva tarea**: escribe el título, elige área, prioridad y fecha, y pulsa «Añadir».
- **Subtareas**: botón **＋** en una tarea principal. Solo hay un nivel.
- **Editar / borrar**: botones **✎** y **✕**. Borrar una tarea borra también sus subtareas.
- **Filtros**: Todas, Pendientes, En curso, Hechas.
- **Dashboard**: cifras de la semana actual (semana ISO, de lunes a domingo). Las estadísticas cuentan tareas principales y subtareas.

### Funciones de IA (con `ANTHROPIC_API_KEY`)

| Función | Qué hace | Cómo se confirma |
| --- | --- | --- |
| Captura rápida | Convierte una frase («llamar al fontanero el sábado, urgente») en una tarea. Máx. 500 caracteres. | Rellena el formulario; pulsas «Añadir». |
| Descomponer (✨) | Propone de 2 a 7 subtareas. | Marcas las que quieres y pulsas «Crear seleccionadas». |
| ¿Qué hago hoy? | Elige de 1 a 5 tareas con un motivo. | Solo informa; no cambia nada. |
| Revisión semanal | Resume la semana y propone cambios. Se guarda una vez por semana. | «Aplicar» o «Descartar», propuesta a propuesta. |

A la IA se envían como máximo 50 tareas abiertas (las más urgentes) y cada llamada tiene un límite de 30 segundos.

### Atajos de teclado

| Tecla | Acción |
| --- | --- |
| `N` | Nueva tarea |
| `C` | Captura rápida con IA |
| `1` / `2` | Ir a Tareas / Dashboard |
| `T` `P` `E` `H` | Filtrar: todas, pendientes, en curso, hechas |
| `A` | Abrir o cerrar Ajustes |
| `?` | Ver los atajos |
| `Esc` | Cerrar una ventana |

## 5. Copia de seguridad

En **Ajustes → Copia de seguridad**:

- **Exportar JSON** descarga todo (áreas, tareas y revisiones) en `gestor-AAAA-MM-DD.json`.
- **Importar JSON** **reemplaza todos los datos** por los del archivo. Si el archivo no es coherente, no se cambia nada.

Haz una exportación de vez en cuando y guárdala fuera del ordenador.

### Antes de cambiar el esquema de datos

`SQLModel` crea tablas pero **no modifica las existentes**. Si cambias un modelo en `backend/models.py` (añadir o cambiar un campo):

1. Exporta el JSON desde Ajustes.
2. Para la app y borra `data/gestor.db`.
3. Arranca la app (se crea la base de datos nueva).
4. Importa el JSON.

Añadir una tabla nueva no requiere este paso.

## 6. Usar la app desde el móvil

Por defecto la app solo es accesible desde tu ordenador. Para abrirla desde el móvil **en la misma wifi**:

1. Define un PIN en `.env`, por ejemplo `APP_PIN=4829`.
2. Arranca en modo red:

   ```bash
   python -m backend.servir --red
   ```

   La terminal muestra la dirección, por ejemplo `http://192.168.1.34:8000`.
3. Ábrela en el móvil e introduce el PIN cuando te lo pida. El navegador lo recuerda.

Sin `APP_PIN`, el modo red se niega a arrancar: cualquiera en tu wifi podría ver y borrar tus tareas y gastar tus créditos de API. No la expongas a internet: no tiene usuarios ni HTTPS.

## 7. Datos de demostración

Para probar la app sin tocar tus datos reales:

```bash
python -m scripts.seed_demo --reset
DATABASE_URL=sqlite:///data/demo.db python -m backend.servir
```

`seed_demo.py` solo escribe en `data/demo.db` y se niega a hacerlo en otra base de datos.

## 8. Desarrollo

```bash
ruff check .        # linter
ruff format .       # formateo
pytest              # tests (usan SQLite en memoria; nunca tocan data/)
python -m backend.servir --recargar   # recarga al cambiar el código
```

Al cerrar cada fase, los tres primeros deben pasar. La API está documentada en **http://localhost:8000/docs**.

Para evaluar los prompts de IA con la API real (gasta créditos; no forma parte de `pytest`):

```bash
python -m scripts.eval_ia
```

Objetivo: al menos 10 aciertos de 12.

### Estructura

```
backend/    API FastAPI (main.py, models.py, ai.py, routers/)
frontend/   index.html, css/, js/ (api.js y app.js)
tests/      pytest
scripts/    seed_demo.py y eval_ia.py
data/       bases de datos SQLite (no se suben a git)
```

Las reglas del proyecto están en `CLAUDE.md` y las fases en `PLAN.md`.
