# ADR-026 · Papelera de 7 días y depuración de espacios

- **Estado:** Aceptado
- **Fecha:** 2026-12-11
- **Fuente:** SGI-AMP-002, AC-15

- **Contexto:** borrar un espacio, vaciarlo o revocar a una persona debe liberar de verdad el espacio de las nubes, pero un borrado por error no puede ser irreversible al instante. Las nubes y la base no comparten transacción: si se borran las filas primero y falla una nube, el archivo queda huérfano sin que nadie sepa que existe.
- **Decisión:**
  - Borrar un espacio lo manda a una papelera de 7 días: nadie entra, el dueño puede recuperarlo, y el cupo de espacios y el tamaño asignado se siguen contando hasta la depuración. Confirmar pide escribir el nombre exacto.
  - Un trabajador de mantenimiento depura lo vencido: borra primero los objetos de las nubes y solo si todos se borraron elimina las filas (con los eventos del espacio, dentro de una depuración). Si una nube falla, no se toca nada y se reintenta. Borrar un objeto que ya no está no es un fallo.
  - «Vaciar este espacio» (dueño, escribiendo el nombre) es inmediato y sin papelera, también con un solo espacio; el espacio y sus personas se quedan y mientras tanto no recibe archivos.
  - Revocar a una persona deja sus espacios sin acceso, también para sus invitados, hasta depurarlos; suspender es reversible y no toca datos.
  - Cambiar entre una y dos copias por espacio encola un ajuste por archivo: reponer copia el objeto cifrado a otro proveedor y verifica su huella, sin descifrar; retirar borra el sobrante y conserva una.
- **Descartadas:** borrado inmediato (un error no tiene vuelta); traspasar la propiedad del espacio al revocar (no hay a quién, y mezcla datos de personas); borrar filas primero (deja objetos huérfanos).
- **Consecuencias:** el espacio de la nube vuelve a quedar libre hasta 7 días después de borrar; los eventos de un espacio depurado desaparecen con él (excepción acotada a la inmutabilidad de `evento`); hace falta el trabajador de mantenimiento corriendo.
- **Origen:** AC-15, RQF-61, RQF-63, RQF-65, SGI-AMP-002.
