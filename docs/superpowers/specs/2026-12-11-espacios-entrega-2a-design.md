# Espacios, Entrega 2A: proteger y limpiar — diseño

Aprobado por la persona el 2026-12-11. Parte de `docs/SGI-AMP-002_workspaces-autenticacion.md`
(gobierna), ADR-023/024/025 y RQF-61, RQF-63, RQF-65. La Entrega 2B (solicitudes de acceso y
PIN/TOTP de usuarios) queda fuera y se diseña después.

## Intención

La Entrega 1 dejó usuarios, espacios, cuotas y Control. Falta poder **cortar el acceso** a alguien,
**limpiar** lo que ya no sirve y **cambiar la política de copias** de un espacio sin romper la
cuota. La administración sigue sin ver nunca el contenido de un espacio.

## Metas

1. Suspender, reactivar y revocar usuarios desde Control, con confirmación y evento.
2. Borrar un espacio con papelera de 7 días y depuración real de las nubes (AC-04, AC-15).
3. Cambiar entre 1 y 2 copias por espacio, con reposición o retiro por la cola (RQF-61).
4. Avisar al dueño cuando alguien entra con su enlace y a la administración cuando se usa una
   invitación de persona nueva.

5. Vaciar un espacio (pedido el mismo día): el dueño lo deja sin archivos, escribiendo el nombre,
   sin borrar el espacio ni sacar a sus miembros; es inmediato (sin papelera) y también depura las nubes.

## No metas

- Solicitudes de acceso, límite de usuarios del sistema, PIN/TOTP de usuarios (Entrega 2B).
- Traspasar un espacio a otro dueño al revocar (alternativa descartada: exige otra pantalla).
- Depurar de golpe a un usuario revocado: sus espacios se conservan hasta que se borren uno a uno.

## Decisiones (de la persona)

- **Papelera de 7 días** al borrar un espacio. No hay borrado inmediato.
- **Revocar bloquea también a los invitados** de los espacios compartidos de esa persona.

## Reglas

**Estados (RQF-63).** `suspendido`: no entra, sesión cerrada, datos intactos, sus espacios siguen
para los invitados. `revocado`: no entra; sus espacios quedan sin acceso para nadie (incluidos
invitados) hasta que se borren. Reactivar solo vale desde `suspendido`; un `revocado` no vuelve.
Todo cambio se registra como evento en el primer espacio del usuario afectado.

**Borrar espacio (RQF-65).** Solo el dueño; debe escribir el nombre exacto del espacio; no puede
borrar el único que tiene. El espacio pasa a `en_papelera` con fecha de borrado a 7 días: nadie
accede, no aparece en la lista salvo en «Papelera», y el dueño puede recuperarlo. Pasada la fecha, un
trabajador borra los objetos cifrados de las nubes (`CuentaDeAlmacen.borrar`), después las filas del
espacio, y solo entonces el tamaño vuelve a la asignación. Mientras está en papelera el tamaño sigue
contado. El SQL de depuración vive en `sistema.py` (ADR-020): `rag_app` no recibe permiso de borrado.

**Cambio de copias (RQF-61).** Se guarda `espacio.copias` (ya existe) y se encola una tarea de
reposición (1→2) o de retiro (2→1) por archivo. Reposición: sube la segunda copia a otra cuenta y
la verifica antes de contarla. Retiro: borra la copia sobrante y libera su espacio físico. La cuota se
mide en espacio físico (copias × tamaño) también durante la transición. El cambio avisa del doble de
espacio (1→2) o del riesgo de perder el archivo si una nube falla (2→1), y pide confirmación.

**Avisos.** Al dueño del espacio: «<nombre> entró a <espacio>». A la administración: «<nombre> usó
una invitación de persona nueva». Solo el nombre que la persona dio en Telegram.

## Enfoques considerados

- A. Una sola entrega con todo: descartada, PR enorme.
- **B. Dos entregas (elegida):** 2A protege y limpia lo que existe; 2B abre la puerta.
- C. Una pieza por PR: demasiado trámite para piezas pequeñas.

Dentro de 2A: borrar de inmediato tras confirmar (descartado: irreversible) frente a papelera de 7
días (elegido).

## Lo que queda al constructor

Nombres de columnas, el formato exacto de los avisos y la estructura de la migración 0007 (estado
del espacio, fecha de papelera). Todo se prueba con RQF/RNF nombrados (PA-01) y el ADR nuevo
(ADR-026) registra la papelera y la depuración.
