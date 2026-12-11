# Espacios de trabajo en el bot (implementación de AMP-002)

Estado: **propuesto** (11-dic-2026). **Manda SGI-AMP-002** (ADR-024, ADR-025); este documento solo dice cómo
se construye y en qué orden. Reemplaza mi borrador anterior de la misma fecha (cuota por espacio fijada por la
administración, privado que pasa a compartido al invitar, Control sin segundo paso).

## Intención

Quien administra da a cada persona una nube; cada persona la reparte en espacios aislados. Hoy: JuanJo
(administración, con su espacio de pruebas) y Alba (usuaria). La administración nunca ve contenido ajeno y
entra a Control solo con un código de app autenticadora.

## Entregas

AMP-002 es grande y su seguridad va unida: Control no puede salir sin su segundo paso (RNF-50). Se divide así.

### Entrega 1: espacios, cuota y Control con segundo paso

1. **Datos (migración 0006):** usuario (estado, asignación, límites), espacio (dueño, tipo, tamaño, tipos y
   tamaño máximo propios), membresía (rol dueño o miembro, alta, baja), invitación con tipo (persona nueva o a
   un espacio), sesión del canal (espacio activo, modo, `control_hasta`), segundo factor (TOTP de la
   administración y códigos de respaldo), configuración del sistema (límites por defecto), reserva de cuota y
   uso por espacio.
2. **Cuota:** al recibir se comprueba tipo declarado, tamaño y cabida (tamaño × copias) y se **reserva** de forma
   atómica; al terminar de descargar se verifica el tipo real y el tamaño real; al conservar la reserva pasa a
   uso. Un fallo la libera. Avisos únicos al 80 % y 95 %. Tipo real: primeros bytes; Word, Excel y PowerPoint
   por el índice interno del ZIP (`zipfile` de la biblioteca estándar, sin dependencia nueva).
3. **Espacios del usuario:** crear, redimensionar y `/espacio` para cambiar de activo; cada aviso dice en qué
   espacio quedó. El primer privado nace con toda la asignación. Dos espacios y tres personas por compartido
   por defecto. Compartir solo con **confirmación tras aviso** (el invitado verá todo lo anterior; se
   recomienda un espacio nuevo) y solo a usuarios ya activos. Quitar corta al instante los botones viejos; un
   miembro puede salir.
4. **Control con segundo paso:** menú `🛠 Control` solo para el número de `RAG_ADMIN_TELEGRAM_ID`. Pide el
   código TOTP, borra el mensaje, sesión de 15 minutos, bloqueo de 24 h tras 5 fallos con aviso, 10 códigos de
   respaldo de un uso y un código no se acepta dos veces. Dentro: `👥 Usuarios` (asignación, espacios, uso,
   miembros solo como número), `➕ Invitar persona` (enlace de un uso; al canjearse crea usuario y su privado),
   `☁️ Nubes` (asignado frente a nube real) y límites por usuario. Confirmación en bajar una asignación,
   permitir 1 copia e invitar.
5. **Lo que ya existe se acomoda:** las copias, el propósito y «sensible» salen de ⚙️ Ajustes del dueño: copias y
   límites los fija Control, el propósito sigue siendo del dueño. El espacio actual pasa a ser el privado de la
   administración, con su asignación de 5 GB y sus 2 archivos de prueba.

### Entrega 2

Solicitudes de acceso (apagadas por defecto), suspender y revocar con todo su flujo, PIN o TOTP opcional de los
usuarios, borrar un espacio con depuración, límite de usuarios del sistema y bloqueo de usuarios con aviso.

### Fuera

Tope de IA por espacio y la IA misma.

## Alta del segundo paso de la administración

AMP-002 pide un comando en el servidor. En Render gratis no hay terminal, así que **el comando corre en tu PC**
apuntando a la base de producción (`uv run python -m rag totp-admin`), con la cadena de conexión y la clave
maestra en variables de tu sesión; yo no las veo ni las escribo. Imprime la clave de la app y los 10 códigos de
respaldo **una sola vez**. El código QR en terminal pide una biblioteca; mi propuesta es no instalarla ahora:
Google Authenticator acepta «Introducir clave de configuración». Si prefieres el QR, lo pregunto antes de
instalar nada.

## Riesgos que se prueban

- Un usuario o miembro tocando botones o datos de Control o de otro espacio (pruebas con tres usuarios).
- Envíos en paralelo (álbum): nunca se pasa del tamaño del espacio ni de la asignación.
- Código TOTP repetido, mensaje del código no borrado, bloqueo y sesión vencida a mitad de una acción.
- Quitar a alguien corta botones viejos y deja lo que subió con su autoría.
- Bajar el tamaño bajo el uso no borra nada ni deja agrandar.
- Rechazar un archivo no rechaza el resto del mensaje.

## Observaciones sobre AMP-002 (para decidir, no cambian lo aprobado)

1. **Excepción a C07 §5:** las solicitudes guardan datos de desconocidos. Hay que actualizar C07 y C08 cuando
   se haga la entrega 2.
2. **Administración como usuario:** AMP-002 no dice cuánta nube tiene la administración. Propongo la misma
   asignación por defecto (5 GB), que ella misma puede subir.
3. **Quitar a un miembro y su cuota:** lo que subió sigue contando en la nube del dueño. Se dice en el aviso.
