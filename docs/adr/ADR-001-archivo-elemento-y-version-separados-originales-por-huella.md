# ADR-001 · Archivo, elemento y versión separados; originales por huella

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** el mismo archivo puede llegar varias veces, a varios espacios o como nueva versión; los originales no se borran (AC-04).
- **Decisión:** archivo (bytes por SHA-256, guardados una vez), elemento (identidad estable) y versión (estado que apunta a archivo o texto).
- **Descartadas:** un registro por archivo subido; identificar por nombre de archivo.
- **Consecuencias:** deduplicación exacta; ubicación física cambiable sin cambiar identidad; tabla de ubicaciones que mantener.
- **Origen:** DM-01, RF-01, RF-10.
