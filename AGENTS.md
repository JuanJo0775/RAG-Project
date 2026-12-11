<!-- harness:start -->
## Engineering harness

- Start every task with the `harness-start` skill: it loads `.harness/profile.json` and sets the
  change level.
- Guides for context, ADRs, QA, review, docs and design decisions (grill): `.harness/guides/index.md`; open only what you need.
- Test, lint, format, typecheck and build commands come from the profile. Do not invent one the
  profile marks as unknown; ask.
- A task is not done until `node .harness/bin/harness.mjs verify` passes (skill `harness-verify`).
- Never read, print or commit secrets: `.env*` (except `.env.example`), keys, certificates and
  `secrets/` folders. Use the example file or run the command that needs them without showing them.
- Propose changes to this file and to agent configuration; do not make them on your own.
<!-- harness:end -->

## Reglas del proyecto

### Comandos

- Usa `uv run python -m <herramienta>` (`pytest`, `ruff check .`, `ruff format .`, `mypy`). Los
  lanzadores `.exe` del entorno virtual pueden estar bloqueados por Windows.
- Dependencias solo con `uv add`, y preguntando antes.

### Organización

- Código en `src/rag/`: `dominio`, `aplicacion`, `puertos`, `adaptadores`, `trabajadores`, `config`.
  Las dependencias apuntan hacia adentro (RNF-41); `tests/unit/test_arquitectura.py` lo comprueba.
- Un solo repositorio, un proceso y una imagen (ADR-008, ADR-009).
- Nombres del dominio en español, según `docs/context/glossary.md`.
- Cada prueba de un requisito nombra su identificador, RQF-xx o RNF-xx (PA-01).
- Las decisiones nuevas se agregan como un archivo nuevo en `docs/adr/` (`ADR-0NN-titulo.md`, siguiente número libre) y una fila en `docs/adr/README.md`. Es el único registro de ADR.

### Ramas

- `dev` es la rama por defecto; `main` es producción. Nunca se hace commit directo en ellas.
- Cada trabajo sale de `dev` en una rama `tipo/descripcion` y vuelve por PR a `dev` (squash) solo
  con las comprobaciones en verde. A `main` se llega con un PR desde `dev` (merge commit), cuando
  la persona lo pida.
- Niveles y metas de calidad: `docs/calidad.md`.

### PostgreSQL

- Se usa el PostgreSQL local del equipo, encendido solo mientras se necesita: `pg encender` antes,
  `pg apagar` al terminar, también si algo falla. Comandos en `Utilidades\bases-de-datos`.
- No instalar otro PostgreSQL ni Docker para esto sin preguntar.
- La conexión sale de `RAG_DATABASE_URL`; las credenciales nunca van al repositorio.
- Los datos de un espacio se tocan solo dentro de `en_espacio` (ADR-017); nunca se arma SQL con
  datos.
- Sin `RAG_DATABASE_URL` las pruebas de integración se saltan en local; en el CI son obligatorias.
- Desarrollo y pruebas usan la base local (`scripts/crear-base-local.ps1`); Neon es solo para lo
  publicado.
- La búsqueda semántica necesita `pgvector`, que el PostgreSQL local aún no tiene: pedir permiso
  antes de instalarlo.

### Datos

- El repositorio es público: sin datos reales ni personales. El corpus de prueba es ficticio (PA-04).

### Procesos

- Al terminar, no dejar procesos ni servicios encendidos.
