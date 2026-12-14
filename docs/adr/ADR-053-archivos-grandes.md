# ADR-053: Archivos de más de 20 MB por MTProto, y cómo los entiende la IA

**Fecha:** 2026-12-14. **Estado:** aceptada. Precisa ADR-011 y ADR-050.

## Contexto

El servicio de bots de Telegram solo deja bajar 20 MB y subir 50 MB. Quien usa el sistema quiere
enviar documentos y audios más grandes, y que la IA los organice igual que los demás. El pedido a
la IA con el archivo dentro admite unos 20 MB.

## Decisión

- Con `RAG_TELEGRAM_API_ID` y `RAG_TELEGRAM_API_HASH`, lo que pasa de 20 MB se baja con Telethon
  (MTProto) usando el mismo bot, y lo que pasa de 50 MB se devuelve igual. Los avisos y botones
  siguen por el webhook. Sin esas variables nada cambia.
- Tope de 200 MB: cabe en el objeto más grande que admite la nube más estrecha (Box, 250 MB).
- PDF grande: el texto se saca en el servicio con pypdf y la IA solo resume. Si es escaneado, se
  parte en hasta 15 tramos de menos de 20 MB.
- Audio o imagen grande: se sube con la Files API de Gemini, se lee y se borra.
- Word o presentación que pesan por sus imágenes: se lee solo el texto, sin cargarlas. Un Excel
  mantiene el tope de 20 MB descomprimido: su lector abre lo que diga el índice del archivo.
- `pyaes`, que Telethon exige, no publica paquete armado: es la única que se compila.

## Alternativas

- **Servidor propio de la API de bots:** sube el límite sin Telethon, pero es otro proceso que no
  cabe en el plan gratuito (ADR-008).
- **Enlace de subida en una página:** no depende de Telegram, pero deja de ser «enviar al chat».
- **Pyrogram:** pide la misma `pyaes` y está menos mantenida.

## Consecuencias

- Telethon está en modo de mantenimiento: si Telegram cambia el protocolo, hay que sustituirlo.
- Un audio largo puede no caber en la respuesta del modelo: entonces se conserva sin transcribir.
- Dentro de un ZIP, lo que pase de 20 MB sigue sin leerse con IA.
- Los archivos de más de 20 MB no tienen segunda copia en el canal de Telegram.
