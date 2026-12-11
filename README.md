# RAG-Project

Sistema genérico de gestión y aprovechamiento de información (SGI). Recibe por un canal de
mensajería fotos, documentos, notas y audios, conserva los originales, los organiza en dimensiones
que surgen de la propia información, responde citando las fuentes y genera Word, PDF, Excel y ZIP.

**Estado:** proyecto naciente. Están los cimientos (iteración I0 del plan): configuración, base con
aislamiento por espacio, registro e imagen. El sistema todavía no hace nada de lo anterior.

## Requisitos

- Python 3.14 o posterior
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL 16 o posterior (pgvector desde la iteración I4)

## Instalar, probar y ejecutar

```sh
uv sync
uv run python -m pytest          # pruebas y cobertura
uv run python -m ruff check .    # análisis
uv run python -m ruff format .   # formato
uv run python -m mypy            # tipos
```

Las pruebas de integración se saltan si no existe `RAG_DATABASE_URL` y corren siempre en GitHub.
En Windows, `scripts/crear-base-local.ps1` crea la base local y escribe `.env`; en otro caso, copia
`.env.example` como `.env` y complétalo. Después, con PostgreSQL encendido:

```sh
uv run --env-file .env python -m pytest       # incluye las de integración
uv run --env-file .env python -m rag migrar
uv run --env-file .env python -m rag          # http://127.0.0.1:8000/salud
```

La misma imagen sirve para cualquier alojamiento: `docker build -t rag .`. Cómo está publicado:
[docs/despliegue.md](docs/despliegue.md).

Se usa `python -m` porque el Control de aplicaciones de Windows puede bloquear los lanzadores
`.exe` del entorno virtual.

## Organización

```text
src/rag/
  dominio/        reglas puras, sin dependencias
  aplicacion/     casos de uso
  puertos/        interfaces que el núcleo exige
  adaptadores/    Telegram, PostgreSQL, almacenamiento, IA, documentos
  trabajadores/   tareas en cola
  config/         configuración por variables de entorno
tests/
docs/
```

## Documentación

| Documento | Contenido |
| --- | --- |
| [Visión y requisitos](docs/SGI-BASE-001_vision-requisitos.md) y [capítulos](docs/capitulos/) | Qué se construye y por qué |
| [Diseño detallado](docs/SGI-SDD-001_diseno-detallado.md) | Cómo |
| [Requisitos](docs/SGI-SRS-001_requisitos.md) | Funcionales y no funcionales |
| [Decisiones de arquitectura](docs/adr/README.md) | ADR-001 en adelante, un archivo por decisión |
| [Plan de implementación](docs/SGI-PLAN-001_plan-implementacion.md) | Iteraciones I0 a I7 |
| [Respaldo en disco](docs/respaldo.md) | Opcional: cómo prepararlo, respaldar y recuperar |

## Calidad y ramas

`dev` es la rama por defecto y `main` es producción. El trabajo entra a `dev` por PR, solo si
pasan formato, análisis, tipos, pruebas y la compuerta de SonarQube Cloud. Detalle en
[Niveles de calidad](docs/calidad.md).

## Licencia

[Apache-2.0](LICENSE).
