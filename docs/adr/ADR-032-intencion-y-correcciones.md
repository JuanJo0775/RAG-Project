# ADR-032: La intención sale de la forma del mensaje; corregir es responder

**Fecha:** 2026-12-12. **Estado:** aceptada.

## Contexto

RQF-05 pide distinguir incorporar, consultar, responder, corregir e instruir; RQF-42, aplicar la
corrección al elemento del mensaje citado. La persona pidió que guardar y buscar se distingan.

## Decisión

No se le pregunta a la IA por la intención: en «Guardar» o con adjunto se incorpora; un botón o una
respuesta a una pregunta responde; responder a un mensaje sobre algo guardado corrige; una orden
instruye; el resto es una consulta. La IA solo traduce la corrección a cambios; aplicarlos es del
núcleo, con autor «usuario», evento con lo anterior y la frase guardada para los siguientes envíos.
En un espacio sensible, o sobre algo guardado cuando lo era, solo valen «título: …» y
«fecha: …»: lo escrito entonces no sale hacia la IA aunque luego se quite la marca.

## Consecuencias

- Es predecible y no gasta cupo en cada búsqueda.
- Para corregir hay que responder al mensaje: una corrección escrita suelta se trata como búsqueda.
