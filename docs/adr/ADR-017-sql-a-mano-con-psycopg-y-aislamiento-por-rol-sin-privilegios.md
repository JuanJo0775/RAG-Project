# ADR-017 · SQL a mano con psycopg y aislamiento por rol sin privilegios

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** 512 MB; seguridad por filas y búsqueda híbrida piden control del SQL; en Neon el usuario dueño se salta la seguridad por filas.
- **Decisión:** psycopg con consultas parametrizadas y Alembic solo para migrar. Cada unidad de trabajo adopta el rol `rag_app` y fija el espacio en la transacción.
- **Descartadas:** ORM de SQLAlchemy; asyncpg con migrador propio; solo filtro en el código.
- **Consecuencias:** una sola cadena de conexión; el aislamiento depende de pasar siempre por la unidad de trabajo, y una inyección de SQL podría abandonar el rol, por eso nunca se arma SQL con datos.
- **Origen:** ADR-004, ADR-014, diseño de I0.
