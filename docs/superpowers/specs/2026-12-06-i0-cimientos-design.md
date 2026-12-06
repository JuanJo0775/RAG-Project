# I0 · Cimientos: diseño

Estado: aprobado (06-dic-2026). Iteración I0 de SGI-PLAN-001. Requisitos: RNF-12, RNF-27, RNF-28, RNF-32, RNF-36 a RNF-41.

## Intención

Dejar lo que todas las iteraciones usan: una imagen que arranca en 512 MB, configuración y secretos,
base con migraciones y aislamiento por espacio, reloj y registro. Sin Telegram, IA ni almacén.

## Enfoques considerados

| Opción | A favor | En contra |
| --- | --- | --- |
| **A. psycopg + SQL a mano; Alembic solo para migrar** (elegida) | Ligera; control de la seguridad por filas y de la búsqueda híbrida | Consultas escritas a mano |
| B. SQLAlchemy ORM + Alembic | Menos código repetido | Más memoria y capas |
| C. asyncpg + migrador propio | La más rápida | Un migrador que mantener |

## Decisiones

- Python 3.14: `uuid.uuid7` en la biblioteca estándar (SD-01).
- Starlette y Uvicorn. `/salud` no toca la base (para no gastar horas de Neon, ADR-004); `/salud/base` sí.
- Configuración por variables de entorno y registro en JSON con la biblioteca estándar. El registro
  nunca lleva mensajes de excepción ni datos fuera de una lista de campos permitidos (RNF-32).
- Tablas: solo `espacio`, `usuario`, `membresia` y `evento`. Las demás llegan en su iteración.
- Aislamiento: cada unidad de trabajo adopta el rol sin privilegios `rag_app` (`SET LOCAL ROLE`) y
  fija `rag.espacio_id`; las políticas de fila filtran por él. Sin espacio fijado no se ve nada.
- `evento` es de solo inserción: sin permiso de cambio para `rag_app` y con disparador para cualquiera.
- `usuario` es identidad global, sin seguridad por filas: un usuario puede estar en varios espacios.
- Imagen sin privilegios, para x86 y Arm, construida y probada en GitHub Actions.
- Alojamiento: primero Render + Neon (ADR-018). Su configuración es un trabajo aparte, fuera de I0.

## No es parte de I0

Telegram, usuarios e invitaciones, almacén y cifrado (I1), colas (I2), pgvector (I4), despliegue.

## Pendiente para I1

`archivo` se deduplica entre espacios (C01, caso 14) y a la vez todo registro lleva espacio (ADR-014);
y buscar los espacios de un usuario cruza la seguridad por filas de `membresia`.
