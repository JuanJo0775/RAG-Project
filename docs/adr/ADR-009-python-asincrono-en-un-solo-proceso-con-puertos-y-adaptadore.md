# ADR-009 · Python asíncrono en un solo proceso con puertos y adaptadores

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** trabajo de espera de red; mejor ecosistema de documentos e IA; mantenimiento por una persona.
- **Decisión:** Python asíncrono, un proceso; dominio sin dependencias; adaptadores tras puertos.
- **Descartadas:** TypeScript; Go; Rust como lenguaje principal; microservicios.
- **Consecuencias:** cabe en 512 MB; tecnologías reemplazables; un punto lento puede reescribirse (Rust con PyO3) o separarse.
- **Origen:** DT-01, SD-09.
