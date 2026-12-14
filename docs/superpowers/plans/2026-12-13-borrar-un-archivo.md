# Plan: borrar un archivo, con papelera de 7 días

Cierra el hueco principal de gestión: hoy no se puede quitar un archivo enviado por error.

## Decisiones (de la persona, 2026-12-13)

- Borrar quita todo: original, texto y organización.
- Antes va 7 días a una papelera, de la que se recupera.
- Pide el PIN si hay uno. El dueño del espacio borra cualquier cosa; un invitado, solo lo que envió.

## Diseño

- `archivo.borrar_en`: fecha en que se purga; nula si está vivo.
- Lo oculto se decide en la base, no en cada consulta: una política restrictiva sobre `archivo` para
  el rol de la aplicación, y sobre `analisis`, `contenido`, `significado`, `version`, `elemento`,
  `afirmacion`, `relacion` y `mensaje_ligado` una que exige que su archivo se vea.
- Las colas de `sistema.py` (sin seguridad por filas) saltan lo borrado: análisis, organización,
  índice, informes y ajustes de copias.
- Volver a enviar lo mismo lo saca de la papelera.
- Purga: el mantenimiento borra primero los objetos de las nubes y después las filas; si una nube
  falla, no toca nada y reintenta (como ADR-026).
- Bot: 🗑 Borrar en la ficha, con confirmación; 📂 Espacios → ♻️ Papelera lista y recupera.

## Tareas, cada una con su prueba fallando primero

1. Migración y políticas. Prueba: con la aplicación no se ve nada del archivo borrado; restaurado, vuelve.
2. Borrar, restaurar y volver a enviar (repositorio). Prueba con PostgreSQL.
3. Colas que saltan lo borrado. Prueba por cola.
4. Purga con fallo de nube y sin él. Prueba con las cuentas falsas.
5. Pantallas: ficha, confirmación, PIN, permisos del invitado y papelera. Pruebas unitarias.
6. ADR-042, ayuda del bot y guion de aceptación.

## Vuelta atrás

La migración solo añade una columna y políticas; bajarla las quita. Lo ya purgado no vuelve: queda
en las instantáneas de la base y en el respaldo en disco, y la confirmación lo dice.
