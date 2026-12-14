# ADR-048: El sistema arma el documento que pide un chat

**Fecha:** 2026-12-13. **Estado:** aceptada. Precisa ADR-012 y ADR-045.

## Contexto

Un chat conectado redacta bien, pero no puede pegar fotos: su entorno no tiene red para descargar los
originales. Además, buscaba solo por palabras juntas y no hallaba fotos cuyo nombre no dice nada.

## Decisión

La herramienta `crear_documento` recibe el contenido (secciones, párrafos, listas, tablas, qué
imágenes) y, aparte, el estilo. El servidor arma el Word o el PDF con las fotos pegadas y da un
enlace de 30 minutos, que se anula al quitar la clave. El informe se entrega en el chat, que es donde
se piden; al bot, que es sobre todo para guardar, solo llega si la persona lo pide. Solo usa archivos
que ese chat ya puede leer: lo sensible queda fuera. No cambia nada de lo guardado.

La búsqueda de un chat suma lo exacto, lo que quiere decir lo mismo (lo que se ve en una foto entra
en su significado) y lo que tiene alguna de las palabras. La del bot no cambia.

## Alternativas

- Que el chat descargue las fotos: su entorno no tiene red.
- Mandar las fotos dentro de la respuesta: gastan el contexto y el chat no siempre puede insertarlas.

## Consecuencias

- El documento es igual en cualquier chat y lleva las evidencias.
- Los enlaces viven en la memoria del proceso (los cinco últimos); si se pierden, se pide de nuevo.
- El PDF usa las tres letras de base: la pedida se aproxima. En Word es la pedida.
