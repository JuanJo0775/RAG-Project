# ADR-010 · Telegram tras un adaptador, con servidor propio de Bot API

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** uso desde el celular sin interfaz propia; archivos de más de 20 MB.
- **Decisión:** adaptador de mensajes normalizados; webhook con token secreto; servidor oficial de Bot API en Oracle y PC; Bot API pública en Render; ingreso por invitación.
- **Descartadas:** WhatsApp; interfaz web propia; consulta periódica.
- **Consecuencias:** sin límite de descarga con servidor propio; retención de 24 horas que fija la meta de recuperación; otro canal = otro adaptador.
- **Origen:** DK-01 a DK-05, DT-03, SD-07.
