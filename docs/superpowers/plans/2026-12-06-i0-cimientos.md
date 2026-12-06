# I0 · Cimientos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans.

**Goal:** una imagen que arranca en 512 MB, con configuración, registro, migraciones y aislamiento por espacio.

**Architecture:** puertos y adaptadores (ADR-009). PostgreSQL con psycopg y SQL a mano; Alembic solo migra.

**Tech Stack:** Python 3.14, psycopg 3, Alembic, Starlette, Uvicorn, pytest, httpx.

**Spec:** docs/superpowers/specs/2026-12-06-i0-cimientos-design.md

## Global Constraints

- Dependencias nuevas: solo psycopg (binary), alembic, starlette, uvicorn; httpx en desarrollo.
- Dependencias hacia adentro (RNF-41). Núcleo bajo 512 MB (RNF-12). Complejidad ≤ 15.
- Nombres en español; cada prueba de un requisito lo nombra.
- Variables: RAG_DATABASE_URL, RAG_HOST (127.0.0.1), PORT (8000), RAG_NIVEL_LOG (INFO), RAG_MIGRAR_AL_ARRANCAR (0).

## Review Focus

- Sin espacio fijado, o con una conexión reutilizada, se ven cero filas y no hay error (Task 3).
- `/salud` responde sin tocar la base (Task 4).
- Ni la URL de la base ni el texto de una excepción llegan al registro (Tasks 1 y 2).
- `PORT=abc` falla nombrando la variable (Task 1).
- Migrar dos veces seguidas no cambia nada (Task 3).

---

### Task 1: Python 3.14, dependencias y configuración
**Files:** `pyproject.toml`, `src/rag/config/ajustes.py`, `tests/unit/test_ajustes.py`
**Produces:** `Ajustes(database_url: str | None, host: str, puerto: int, nivel_log: str, migrar_al_arrancar: bool)`, `cargar(entorno: Mapping[str, str]) -> Ajustes`, `ErrorDeConfiguracion`.
- [ ] Pruebas: valores por defecto; lectura de cada variable; `PORT=abc` y `PORT=70000` lanzan `ErrorDeConfiguracion` que menciona `PORT`; `repr` no contiene la URL (RNF-28).
- [ ] Verlas fallar, implementar, verlas pasar; commit.

### Task 2: registro y reloj
**Files:** `src/rag/adaptadores/registro.py`, `src/rag/puertos/reloj.py`, `src/rag/adaptadores/reloj.py`, `tests/unit/test_registro.py`, `tests/unit/test_reloj.py`
**Produces:** `FormateadorJson(logging.Formatter)`, `configurar_registro(nivel: str) -> None`, `Reloj.ahora() -> datetime`, `RelojSistema`.
- [ ] Pruebas: salida JSON con fecha, nivel, origen y evento; solo pasan los extra `espacio_id`, `tarea`, `duracion_ms`; de una excepción salen tipo y líneas, no su texto (RNF-32); el reloj da hora UTC con zona.
- [ ] Rojo, verde, commit.

### Task 3: esquema, migraciones y aislamiento
**Files:** `src/rag/adaptadores/postgres/{__init__,conexion,migrar}.py`, `.../migraciones/{env.py,versions/0001_contexto.py}`, `tests/integracion/{conftest,test_aislamiento}.py`
**Produces:** `en_espacio(database_url: str, espacio_id: UUID) -> AsyncContextManager[AsyncConnection]`, `base_disponible(database_url: str) -> bool`, `migrar(database_url: str, revision: str = "head")`, `revertir(database_url: str, revision: str = "base")`.
- [ ] Pruebas sobre una base temporal propia (saltan sin `RAG_DATABASE_URL`, salvo en CI, donde fallan): dos espacios sin fuga al leer, escribir ni actualizar (RNF-27); sin espacio, cero filas; `evento` no admite UPDATE, DELETE ni TRUNCATE, tampoco como dueño; migrar dos veces; revertir y volver a migrar.
- [ ] Rojo, verde, commit.

### Task 4: web y arranque
**Files:** `src/rag/adaptadores/web.py`, `src/rag/__main__.py`, `tests/unit/{test_web,test_arranque}.py`, `.env.example`
**Produces:** `crear_app(comprobar_base: Callable[[], Awaitable[bool]]) -> Starlette`, `main(argv: Sequence[str] | None = None) -> int` con `servir` (por defecto) y `migrar`.
- [ ] Pruebas: `/salud` 200 sin llamar a `comprobar_base`; `/salud/base` 200 o 503; `migrar` sin URL sale con 2 y lo dice; `servir` pasa host y puerto al servidor, sin registro de accesos.
- [ ] Rojo, verde, commit.

### Task 5: imagen, CI y documentos
**Files:** `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `README.md`, `docs/calidad.md`, `sonar-project.properties`
- [ ] Imagen sin privilegios con `uv sync --no-dev`. Job `imagen`: construye amd64 y arm64, arranca con `--memory=512m` contra PostgreSQL, consulta `/salud` y `/salud/base` e imprime la memoria usada (RNF-12).
- [ ] Job `calidad` con servicio PostgreSQL y `--cov-fail-under=80`.
- [ ] PR a `dev`; con todo en verde, fusionar y exigir `imagen` en las dos ramas.
