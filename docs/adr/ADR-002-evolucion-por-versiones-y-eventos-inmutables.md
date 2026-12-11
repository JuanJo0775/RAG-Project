# ADR-002 · Evolución por versiones y eventos inmutables

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** la información cambia en el mundo y también se registra mal; hay que responder qué sabía el sistema y qué estaba vigente en una fecha.
- **Decisión:** nada se sobrescribe. Modificación = versión nueva; corrección = evento con valor anterior; sustitución, ampliación y contradicción = relaciones. Tres tiempos. Eventos de solo inserción.
- **Descartadas:** actualizar en el lugar con historial aparte; bitácora sin semántica de vigencia.
- **Consecuencias:** consultas en el tiempo y trazabilidad completas; más tablas y consultas más elaboradas.
- **Origen:** DM-05, DM-07, AC-05, RF-07.
