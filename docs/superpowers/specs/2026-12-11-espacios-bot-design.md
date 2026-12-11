# Espacios con política en el bot (primera entrega)

Estado: **propuesto** (11-dic-2026). Base: SGI-AMP-001, ADR-023. Cambios pedidos por la persona el 11-dic
sobre AMP: ver «Qué cambia respecto a AMP».

## Intención

Dos personas usan el sistema: la administración (JuanJo) y Alba. Cada una con su espacio, aislado, con
cuota y política que fija la administración. Alba empieza en privado y puede abrirlo a otra persona.

## Qué cambia respecto a AMP (se registra como ADR-024)

1. **Privado → compartido por invitación.** El dueño de un privado puede invitar; el espacio pasa a
   compartido al entrar la segunda persona (hasta el máximo de miembros). AMP lo permitía solo en los
   compartidos creados por la administración. El invitado ve **todo** el espacio, también lo anterior, y
   se le dice al dueño antes de invitar.
2. **La administración invita a una persona nueva y eso crea su privado** (la invitación es la
   aprobación; `/pedir_privado` queda para cuando haya compartidos).
3. **Dos modos para la administración:** control y «mi espacio». Es la misma persona y la misma cuenta.

## Dos modos de la administración

| | 👤 Mi espacio | 🛠 Control |
| --- | --- | --- |
| Para qué | Usar el bot como cualquiera: enviar y ver sus archivos | Gobernar el sistema |
| Menú | El de dueño de espacio + `🛠 Control` | `🏠 Espacios` `➕ Persona` `☁️ Nubes` `👤 Mi espacio` |
| Archivos enviados | Se guardan en su espacio | No se guardan: se le dice que cambie a «Mi espacio» |

El modo se guarda por conversación y empieza en «Mi espacio». Ser administración del sistema es **ser el
número de `RAG_ADMIN_TELEGRAM_ID`**; ser administrador de un espacio es otra cosa (rol en el espacio).
Un dueño de espacio como Alba nunca ve el modo control.

## Quién ve qué

| | Administración (control) | Dueño de su espacio | Miembro invitado |
| --- | --- | --- | --- |
| Contenido de un espacio ajeno | **Nunca** | Nunca | Nunca |
| Nombre, dueño, miembros, uso y cuota de cada espacio | Sí | Solo el suyo | Uso del suyo |
| Cambiar cuota, copias, tipos, sensible, máximo de miembros | Sí, de cualquiera, también el suyo | No | No |
| Invitar y quitar miembros de su espacio | Sí | Sí | No |
| Propósito del espacio | Sí | Sí | No |
| Nubes: uso real y avisos 70/85 % | Sí | No | No |

## Política por espacio (valores de AMP §3.1)

Cuota física 5 GB (tamaño × copias), copias 1 o 2, tipos (todos), tamaño máximo 50 MB sin pasar del límite
del canal (20 MB hoy), sensible, máximo de miembros 5. Se aplica así:

- **Al recibir** (tipo declarado, tamaño, cuota): se rechaza con motivo y uso, sin afectar el resto del
  mensaje; si cabe, se **reserva** la cuota de forma atómica.
- **Al terminar de descargar**: tipo real **por los primeros bytes del contenido** (tabla propia de
  formatos habituales, sin librería nueva; mi decisión) y tamaño real; si no cumple, se libera la reserva.
- **Al conservar**: la reserva pasa a uso confirmado. Un fallo la libera.
- Avisos únicos al 80 % y 95 %. Bajar la cuota bajo el uso no borra nada. Cada cambio queda como evento.
- Pasar de 1 a 2 copias pone en cola las segundas copias si cabe en la cuota; si no, avisa y no cambia.
  Pasar a 1 retira las segundas copias por la cola, con aviso del riesgo.

## Pantallas nuevas

- **🏠 Espacios (control):** lista con dueño, miembros, `uso / cuota`; al tocar uno, su política con
  botones `Cuota`, `Copias`, `Tipos`, `Sensible`, `Máx. miembros`.
- **➕ Persona (control):** enlace de un uso que, al canjearse, crea su usuario y su espacio privado con la
  política por defecto. Aviso a la administración al entrar.
- **☁️ Nubes (control):** uso y libre por cuenta, suma de cuotas frente a capacidad, advertencia si se pasa.
- **👥 Mi espacio (dueño):** miembros, `Invitar`, `Quitar`. **📊 Estado:** `uso / cuota` y lo pendiente.

## Datos (migración 0006)

`espacio`: dueño, cuota, tipos, tamaño máximo, máximo de miembros (copias y sensible ya existen).
`uso_espacio`, `reserva_cuota` (con vencimiento), `modo` por conversación, `invitacion` con el tipo
(persona nueva | a un espacio) y el espacio de destino. El espacio que ya existe pasa a ser el de la
administración, con la política por defecto y sus 2 archivos de prueba. Las tablas sin espacio se leen por
`sistema.py` (ADR-020); lo demás por `en_espacio`.

## Fuera de esta entrega

`/espacio` para cambiar de espacio (nadie tiene dos todavía), `/pedir_privado`, compartidos creados por la
administración, tope de IA por espacio, y la IA misma.

## Riesgos que se prueban

- Un dueño o miembro tocando botones del modo control, con datos de otro espacio (prueba con dos espacios).
- Cuota con envíos en paralelo (álbum): nunca se pasa de la cuota.
- Quitar a alguien corta sus botones viejos. Rechazar un archivo no rechaza el mensaje entero.
