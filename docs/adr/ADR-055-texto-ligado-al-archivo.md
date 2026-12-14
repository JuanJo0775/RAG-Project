# ADR-055: lo que se dice de un archivo queda con él

- **Fecha:** 14-dic-2026
- **Estado:** aceptada

## Contexto

Responder a un archivo solo servía para corregirlo: si el texto lo describía, se perdía, y guardando
quedaba como una nota suelta. Una nota escrita justo después de una foto tampoco quedaba con ella.

## Decisión

- La descripción se guarda **junto al envío del archivo**, donde ya va el pie de foto: sin tablas
  nuevas, se borra con el archivo y el organizador ya la lee. Tope de 8 000 caracteres.
- **Responder** a un archivo, o a un mensaje del bot sobre él: si pide un cambio, se corrige como
  antes; si no, se guarda como descripción. Sin IA o si la IA falla, también: nada se pierde.
- **Sin responder:** al organizar un envío, la IA dice de qué archivos anteriores habla cada nota.
  La nota se conserva y su texto se copia junto al archivo. En espacios sensibles no hay IA ni liga.
- Lo dicho se ve en la ficha, sirve para buscar y lo leen los informes y las IA externas (nunca lo
  sensible).
- El envío queda **reservado** si el texto se escribe con el espacio sensible o habla de algún
  archivo sensible (`recepcion.reservado`, migración 0029). Lo reservado no va a ninguna IA aunque
  luego se quite la marca, ni viaja al mover el archivo. Se reserva todo el texto de ese envío, pie
  original incluido. Lo recibido con el espacio sensible entra ya reservado, y la migración reserva
  lo que hoy es sensible; lo que fue sensible y ya no lo es no se puede saber.

## Consecuencias

- Una descripción no se puede editar ni quitar sola: se va con el archivo.
- Una respuesta que era una búsqueda queda como descripción; el bot lo dice en el momento.
- El índice por significado no se rehace al añadir una descripción; la búsqueda por palabras sí
  la encuentra.
