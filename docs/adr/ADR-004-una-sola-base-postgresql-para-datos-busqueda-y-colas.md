# ADR-004 · Una sola base PostgreSQL para datos, búsqueda y colas

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** datos relacionales, atributos variables, búsqueda textual y semántica, colas persistentes, poca memoria, gratis en tres alojamientos.
- **Decisión:** PostgreSQL con JSON indexado, texto en español, pgvector y tablas de tareas con bloqueo de filas; Neon en la nube distribuida.
- **Descartadas:** Elasticsearch u OpenSearch; base vectorial aparte; SQLite; Spark SQL; servicio de colas aparte.
- **Consecuencias:** un solo sistema que respaldar; la base es la pieza crítica; en Neon vigilar 1 GB y 100 horas de cómputo al mes.
- **Origen:** DT-02, DT-04.
