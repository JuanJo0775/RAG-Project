# ADR-011 · Enrutador de IA multiproveedor con nivel gratuito primero

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** tope de USD 5; cupos gratuitos cambiantes; sensible fuera de niveles con revisión; prohibido sumar cupos con varias cuentas.
- **Decisión:** enrutador por tarea, cupo, tope y sensibilidad: Gemini Flash-Lite gratuito; DeepSeek o Qwen de respaldo; proveedor de pago con términos adecuados para lo sensible; modelo del usuario para informes; modelos en configuración y límites leídos en vivo.
- **Descartadas:** un solo proveedor; varias cuentas del mismo proveedor; modelos locales para todo.
- **Consecuencias:** costo controlado y tolerancia a recortes; más integración y pruebas por proveedor; calidad medida con el corpus.
- **Origen:** AC-20, DS-10, DT-06.
