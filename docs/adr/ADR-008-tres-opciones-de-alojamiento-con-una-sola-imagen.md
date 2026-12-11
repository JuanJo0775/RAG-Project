# ADR-008 · Tres opciones de alojamiento con una sola imagen

- **Estado:** Aceptado; el orden de alojamiento queda reemplazado por ADR-018
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** costo cero; Oracle pide tarjeta; la nube sin tarjeta tiene pocos recursos; el PC depende del hogar.
- **Decisión:** el mismo núcleo en contenedor en Oracle Always Free (principal), Render + Neon (sin tarjeta) o el PC; servidor de pago como último recurso; configuración por variables.
- **Descartadas:** Google Cloud e2-micro; Koyeb; Render sin base externa; Supabase como base.
- **Consecuencias:** núcleo en 512 MB sin disco propio; en Render sin servidor propio de Bot API (20 MB); pruebas en el perfil más pobre.
- **Origen:** DO-02, C10 sección 1.
