# Respaldo opcional en un disco físico

Aprobado el 08-dic-2026: opcional, nunca obligatorio. Cambia C02 (tercera copia, fuera de línea).

- `respaldar <disco>`: baja cada original **tal como está cifrado**, comprueba su huella y lo deja en
  `originales/`; solo baja lo que falta. Guarda además toda la base, cifrada, en `base/`.
- `restaurar <disco> <salida>`: sobre una base vacía recrea los datos y deja los originales
  descifrados en `<salida>`, sin necesitar las nubes.
- La clave maestra no va en el disco: sin ella el respaldo no se abre.
- La base se exporta con `COPY` y el esquema sale de las migraciones: no hace falta `pg_dump`.
- Las cuentas se abren con la configuración vigente guardada en la base, para no invalidar el
  permiso que usa el servicio publicado.
