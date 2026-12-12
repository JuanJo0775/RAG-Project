# ADR-028 · Un espacio tiene como mínimo 500 MB

- **Estado:** Aceptado
- **Fecha:** 2026-12-11
- **Fuente:** petición de la persona al revisar la Entrega 2C

- **Contexto:** el reparto automático de ADR-027 dejaba bajar un espacio hasta 100 MB; con 5 GB de nube, un espacio tan pequeño casi no sirve.
- **Decisión:** ningún espacio se crea, se reduce ni queda tras un reparto con menos de 500 MB. Reemplaza el mínimo de 100 MB de ADR-027.
- **Descartadas:** mantener 100 MB; un mínimo configurable por la administración (todavía no hace falta).
- **Consecuencias:** los espacios ya creados con menos se quedan como están y no se les quita nada; con poca nube libre hay menos opciones de reparto.
- **Origen:** RQF-66.
