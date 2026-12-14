# ADR-050: Un canal privado de Telegram guarda segundas copias

**Fecha:** 2026-12-14. **Estado:** aceptada. Precisa ADR-006 y ADR-022.

## Contexto

La nube gratuita es poca para la doble copia. La cuenta de Telegram donde se creó el bot guarda
archivos sin un tope de gigas publicado, pero no está pensada ni garantizada como almacén.

## Decisión

La administración enlaza un canal privado: pone al bot como administrador y publica en el canal un
código de un solo uso que da Control → Nubes. El sistema sube, baja, compara y borra un archivo de
prueba antes de usarlo. Los objetos suben ya cifrados, como a cualquier nube.

- Telegram **solo guarda segundas copias**: nunca la única, ni el respaldo de la base.
- Solo recibe objetos de hasta 20 MB, que es lo que un bot puede bajar.
- Su espacio no se suma a la capacidad que se reparte entre usuarios.
- En qué mensaje quedó cada objeto se anota en `objeto_telegram`, que va en el respaldo.

## Alternativas

- Mensajes guardados: exige iniciar sesión como la persona; el servidor tendría todos sus chats.
- Como primera copia: perder la cuenta o el canal perdería archivos.
- MTProto o un servidor propio del API de bots: admite 2 GB, pero pide claves nuevas, una
  dependencia y más memoria de la que da el alojamiento.

## Consecuencias

- Quien borre mensajes del canal destruye copias; la revisión de integridad las repone desde la otra.
- Si Telegram ya no deja borrar un mensaje, se le reemplaza el contenido por uno vacío.
- Fuera del servicio (respaldo a disco) los archivos se toman de la copia en la nube.
