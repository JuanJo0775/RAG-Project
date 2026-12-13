# ADR-036: Depurar borra las copias y conserva la ficha, el texto y la organización

**Fecha:** 2026-12-13. **Estado:** aceptada. Concreta AC-15 y C02 §7.

## Contexto

Borrar originales es la única operación que no se puede deshacer. Debe liberar espacio de verdad,
dejar rastro y no perder lo que se entendió de cada archivo (RQF-46).

## Decisión

- La fila de `archivo` se queda, con `depurado_en`; se borran sus copias y sus objetos en la nube.
- El pedido queda escrito (`depurar_pedido`) y lo ejecuta el mantenimiento: primero las nubes y
  después las filas, como el vaciado de un espacio. Si una nube falla, queda pendiente.
- Solo lo pide quien administra el espacio, con la lista marcada y una confirmación con número y peso.
- No se depura lo que aún se está procesando. Reenviar un archivo en pleno borrado espera a que
  termine y lo guarda de nuevo.

## Consecuencias

- Las instantáneas de la base conservan el texto; un respaldo hecho en disco conserva su copia y la
  confirmación lo dice.
- «Empezar de cero también en el texto» se hace vaciando el espacio; no hay borrado de texto por
  archivo.
