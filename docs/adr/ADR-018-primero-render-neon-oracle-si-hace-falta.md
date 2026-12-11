# ADR-018 · Primero Render + Neon, Oracle si hace falta

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** Render y Neon no piden tarjeta y permiten empezar ya; Oracle depende de que el registro la acepte (P-01).
- **Decisión:** se despliega primero en Render + Neon y se pasa a Oracle si no alcanza. Reemplaza el orden de ADR-008; la imagen única y las tres opciones se mantienen.
- **Descartadas:** esperar a Oracle para empezar; el PC como primera opción.
- **Consecuencias:** en Render no hay servidor propio de Bot API (descargas de hasta 20 MB); hay que vigilar 1 GB y 100 horas de cómputo de Neon.
- **Origen:** AC-22, DO-02.
