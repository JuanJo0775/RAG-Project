# ADR-025 · Autenticación en dos pasos: obligatoria para la administración, opcional para usuarios

- **Estado:** Aceptado
- **Fecha:** 2026-12-11
- **Fuente:** SGI-AMP-002

- **Contexto:** ser administración es tener el id de Telegram configurado; si alguien usa ese Telegram abierto podría cambiar asignaciones, copias y usuarios.
- **Decisión:** el modo Control exige un código TOTP (app autenticadora) con alta fuera de Telegram, sesión de 15 minutos, borrado del mensaje del código, bloqueo de 24 h tras 5 fallos, confirmación en acciones delicadas y 10 códigos de respaldo. Los usuarios pueden activar un PIN de 6 dígitos o TOTP, pedido tras 12 h sin actividad y antes de acciones destructivas. PIN con scrypt; secretos TOTP cifrados con la clave maestra; TOTP con la biblioteca estándar.
- **Descartadas:** contraseña escrita en el chat (queda en el historial y en Telegram); sin segundo paso para la administración; segundo paso obligatorio para todos (fricción innecesaria hoy).
- **Consecuencias:** la administración necesita su app autenticadora y los códigos de respaldo guardados; perder ambos exige reactivar desde el servidor.
- **Origen:** AC-25, SGI-AMP-002.
