# ADR-038 · El PIN de usuario protege leer y borrar, no recibir

- **Estado:** Aceptado
- **Fecha:** 2026-12-13
- **Fuente:** RQF-68; precisa ADR-025

- **Contexto:** ADR-025 deja a cada persona activar un PIN o TOTP. El riesgo es un Telegram abierto en manos ajenas.
- **Decisión:** solo PIN de 6 dígitos, con `/pin` y en el teclado del bot. Se pide tras 12 h sin usarlo y antes de quitar a alguien, borrar o vaciar un espacio y depurar. Cinco fallos bloquean 24 h todo menos recibir archivos. Lo quita la persona o la administración desde Control. Los chats conectados por MCP no lo piden: tienen su propia clave.
- **Descartadas:** TOTP para usuarios (exige un alta fuera de Telegram y hoy no hay demanda); frenar también los envíos (recibir no muestra nada guardado y no debe perder archivos).
- **Consecuencias:** tabla `pin`, que va en el respaldo. Con 6 dígitos, scrypt no resiste a quien tenga la base: la protege el cifrado del respaldo y el acceso a la base.
