# ADR-033: El índice de significado es derivado y pgvector es opcional

**Fecha:** 2026-12-12. **Estado:** aceptada.

## Contexto

RQF-25 pide encontrar aunque se pida con otras palabras (ADR-005: pgvector). El PostgreSQL local no
tiene la extensión y compilarla en Windows exige herramientas y permisos de administrador; la
persona eligió no instalarla.

## Decisión

- La tabla `significado` se deriva de lo ya analizado: no va en el respaldo y se rehace sola.
- La migración añade la columna de vectores solo si la base ofrece `vector`; sin ella la búsqueda
  sigue por palabras. El CI usa la imagen oficial de PostgreSQL con pgvector, y Neon ya la ofrece.
- Vectores de 768 posiciones de `gemini-embedding-001`, sin índice aproximado: con el volumen de un
  espacio basta recorrer.
- Solo se indexa lo organizado que no sea sensible (DS-10).
- Cuenta como parecido desde 0,65 y a menos de 0,05 del mejor.

## Consecuencias

- En local, las pruebas del índice se saltan; en el CI son obligatorias.
- Una base que gane pgvector después de la migración 0015 necesita añadir la columna a mano.
- El umbral salió de una muestra pequeña y ficticia: hay que revisarlo con el uso.
