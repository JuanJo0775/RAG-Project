# ADR-042: Borrar un archivo, con papelera de 7 días

**Fecha:** 2026-12-13. **Estado:** aceptada. Precisa ADR-036: depurar quita el original y conserva lo
entendido; borrar lo quita todo.

## Contexto

No se podía quitar un archivo enviado por error: solo depurar su original o vaciar el espacio.

## Decisión

- Borrar manda el archivo a una papelera de 7 días; después se borran primero los objetos de las
  nubes y luego sus filas. Si una nube falla, no se toca nada y se reintenta.
- Lo oculto lo decide la base, con políticas restrictivas sobre `archivo`, `elemento` y lo que
  depende de ellos, así ninguna consulta de la aplicación tiene que acordarse. Marcar, listar,
  recuperar y purgar los hace el rol del sistema, porque la aplicación ya no ve lo borrado.
- El dueño del espacio borra cualquier cosa; un invitado, solo lo que envió. Pide el PIN si hay uno.
- Volver a enviar lo mismo lo saca de la papelera.
- Lo que el archivo borrado había reemplazado o contradicho vuelve a valer; al recuperarlo, se
  deshace.

## Consecuencias

- Mientras está en la papelera sigue ocupando espacio.
- Queda el rastro de que hubo un borrado (`evento`), y lo ya escrito en un informe entregado.
- Lo purgado puede seguir un tiempo en las instantáneas de la base y en un respaldo en disco; la
  confirmación lo dice.
