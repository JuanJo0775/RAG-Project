# ADR-041 · Lo que se corrige seguido se pregunta antes de aplicarlo

- **Estado:** Aceptado
- **Fecha:** 2026-12-13
- **Fuente:** RQF-22; DC-07; AC-19

- **Contexto:** el sistema aplica solo la fecha y los temas; si falla seguido, corregir cansa.
- **Decisión:** por espacio y por tipo (fecha, temas). Si más de 6 de los últimos 30 elementos se corrigieron, queda anotado en `politica` que ese tipo se pregunta: a lo sumo una pregunta por envío y ninguna si el envío ya pregunta otra cosa. Lo que la persona dijo no se pregunta. Volver a aplicarlo solo se hace con un botón de la pregunta y la cuenta empieza de cero.
- **Descartadas:** calcularlo cada vez sin guardarlo (volvería atrás solo); preguntar por cada elemento (rompe la mínima interrupción).
- **Consecuencias:** solo cuentan las correcciones hechas desde ahora, que anotan qué se enmendó.
