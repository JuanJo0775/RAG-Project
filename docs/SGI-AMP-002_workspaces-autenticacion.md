# SGI-AMP-002 · Espacios de trabajo por usuario y autenticación en dos pasos

Estado: aprobado (11-dic-2026). Acuerdo AC-25; ADR-024 y ADR-025. Reemplaza en SGI-AMP-001 lo que se indica en la sección 7; lo demás de AMP-001 sigue vigente (reserva de cuota, verificación del tipo, avisos, copias, espacio activo).

## 1. Idea

Funciona como los espacios de trabajo de otras aplicaciones. La administración da a cada usuario una **asignación de nube**; el usuario la reparte en **espacios aislados** (privados o compartidos) para que la información no se mezcle: por ejemplo, trabajo en uno y estudio en otro. La administración ve cuánto tiene y usa cada usuario y cada espacio, nunca su contenido.

Uso actual: personal, pocas personas, nube limitada. El diseño ya sirve para ofrecerlo como servicio más adelante.

## 2. Registro de usuarios

| Vía | Cómo funciona | Estado inicial |
| --- | --- | --- |
| Invitación | La administración genera en Control un enlace de un uso (vence en 24 h). Quien lo usa entra aprobado. | Activa |
| Solicitud | Alguien sin invitación escribe al bot, da su nombre y un motivo breve; la administración recibe Aprobar / Negar. | Apagada; se activa en Control |

- Mientras una solicitud está pendiente no se puede hacer nada más. Se guarda solo el id de Telegram, el nombre y el motivo; se borra a los 7 días si no se resuelve. Es la única excepción a la regla de C07 de no guardar nada de desconocidos.
- Antes de aprobar, la administración ve usuarios activos, nube asignada en total y nube real libre.
- Límite de usuarios del sistema configurable en Control; al alcanzarlo no se emiten invitaciones ni se reciben solicitudes.
- Solicitudes limitadas a una por id de Telegram cada 7 días.

Estados del usuario: **pendiente**, **activo**, **suspendido** (no entra; datos intactos; reversible), **revocado** (sale; sus espacios se conservan sin acceso hasta depurarlos, AC-15).

## 3. Asignación de nube y espacios

### 3.1 Dos niveles

| Nivel | Lo fija | Valor por defecto |
| --- | --- | --- |
| Asignación del usuario | La administración | 5 GB |
| Tamaño de cada espacio | El usuario, dentro de su asignación | Al aprobar: un espacio privado con toda la asignación |

- **Cada espacio tiene un tamaño fijo** que el usuario le asigna. Los espacios están aislados entre sí: no comparten información ni nube.
- La suma de los tamaños de los espacios de un usuario no puede pasar su asignación.
- El usuario agranda o achica un espacio, nunca por debajo de lo que ya ocupa.
- El tamaño mide espacio físico: con 2 copias, un espacio gasta el doble (AMP-001 §3.3).
- Si la administración baja una asignación por debajo de lo repartido, nada se borra: el usuario no puede crear ni agrandar espacios hasta liberar.
- Borrar un espacio pasa por la depuración con confirmación (AC-15) y devuelve su tamaño a la asignación.

### 3.2 Límites por usuario (los fija la administración)

| Límite | Por defecto |
| --- | --- |
| Asignación de nube | 5 GB |
| Máximo de espacios | 2 |
| Máximo de personas por espacio compartido (incluido el dueño) | 3 |
| Tipos de archivo permitidos | Todos (sin video, AC-13) |
| Tamaño máximo por archivo | 50 MB, sin pasar el límite del canal |
| Puede elegir 2 copias | Sí |

El dueño puede restringir más los tipos y el tamaño dentro de cada espacio, nunca ampliarlos.

### 3.3 Espacios privados y compartidos

- Todo usuario activo crea sus espacios y es su **administrador de espacio**.
- **Compartir:** el dueño invita a usuarios **ya activos** en el sistema (no se entra al sistema por un espacio). Lo que suban los miembros cuenta en el tamaño de ese espacio, es decir, en la nube del dueño.
- **Quitar acceso:** el miembro pierde al instante ver, buscar y subir; sus botones viejos dejan de funcionar. Lo que subió se queda en el espacio con su autoría.
- Un miembro puede salir por su cuenta. El dueño no puede salir de su espacio; puede borrarlo.
- Un espacio privado puede pasar a compartido solo si el dueño lo confirma después de un aviso claro: el invitado verá **todo** lo que ya hay. Lo recomendado es crear otro espacio para compartir.
- `/espacio` cambia el espacio activo; cada aviso dice en qué espacio quedó lo enviado. Las búsquedas nunca cruzan espacios.

### 3.4 Lo que ve la administración

Por usuario: estado, asignación, espacios con tipo, tamaño, uso, copias y número de miembros. Total asignado frente a nube real, con advertencia si se pasa. Nunca el contenido de un espacio, ni los nombres de sus miembros más allá del conteo salvo en los espacios propios.

## 4. Autenticación en dos pasos

### 4.1 Administración: obligatoria

- Para entrar al modo Control se pide un código de una app autenticadora (TOTP, RFC 6238, compatible con Google Authenticator).
- **Alta fuera de Telegram:** el secreto se genera con un comando en el servidor que muestra el código QR en la terminal, para que nunca pase por el chat. En el mismo paso se generan 10 códigos de respaldo de un uso para imprimir.
- El bot borra el mensaje con el código apenas lo recibe.
- La sesión de Control dura 15 minutos sin actividad; después se vuelve a "Mi espacio".
- 5 códigos fallidos bloquean el modo Control 24 horas y avisan a la administración.
- Acciones delicadas en Control piden confirmación: bajar una asignación, permitir 1 copia, aprobar usuarios, revocar.
- Recomendación fuera del sistema: verificación en dos pasos de la cuenta de Telegram de la administración.

### 4.2 Usuarios: opcional

- Cada usuario puede activar, desde su menú, un **PIN de 6 dígitos** o un **código de app autenticadora**.
- Con el segundo paso activo, el bot pide el PIN o el código al volver tras 12 horas sin actividad (configurable) y antes de borrar un espacio o quitar miembros.
- Alta de la app autenticadora por el bot: se envía el QR y se borra en cuanto el usuario confirma su primer código.
- 5 intentos fallidos bloquean al usuario 1 hora y avisan a la administración.
- Si lo olvida, la administración desactiva su segundo paso tras confirmar su identidad por otro medio.

### 4.3 Cómo se guarda

- PIN con derivación lenta (scrypt de la biblioteca estándar) y sal propia; nunca en claro.
- Secretos TOTP cifrados con la clave maestra.
- Códigos de respaldo guardados como huella; cada uno sirve una vez.
- TOTP implementado con la biblioteca estándar (hmac), sin dependencia nueva.

## 5. Datos

| Tabla | Cambio |
| --- | --- |
| usuario | estado, asignacion_bytes, max_espacios, max_personas_compartido, tipos, tamano_max, permite_2_copias |
| espacio | dueño, tipo (privado o compartido), tamano_bytes; tipos y tamaño máximo propios (solo más restrictivos) |
| membresia | rol (dueño o miembro), alta, baja |
| solicitud_acceso (nueva) | id de Telegram, nombre, motivo, fecha, estado, quién resolvió, borrar_en |
| invitacion | Tipo: persona nueva (de la administración) o a un espacio (del dueño, solo para usuarios activos) |
| segundo_factor (nueva) | usuario, tipo (pin o totp), secreto cifrado o huella, códigos de respaldo, intentos, bloqueado_hasta |
| sesion_canal | espacio activo, modo (mi espacio o control), control_hasta, desbloqueado_hasta |
| configuracion_sistema | límites por defecto, límite de usuarios, solicitudes activas, inactividad del segundo paso |

Tablas sin espacio por `sistema.py` (ADR-020); lo demás por `en_espacio` (ADR-017).

## 6. Requisitos

| Id | Requisito (el sistema debe…) | Prio. | Verif. |
| --- | --- | --- | --- |
| RQF-62 | Registrar usuarios por invitación de la administración y, si está activa, por solicitud aprobada | P1 | E, S |
| RQF-63 | Manejar los estados pendiente, activo, suspendido y revocado | P1 | I, S |
| RQF-64 | Dar a cada usuario una asignación de nube y límites fijados por la administración | P1 | E |
| RQF-65 | Permitir al usuario crear, redimensionar y borrar espacios dentro de su asignación y su máximo | P1 | I, E |
| RQF-66 | Permitir al dueño invitar a usuarios activos a un compartido dentro del máximo, y quitarlos con corte inmediato | P1 | I, S |
| RQF-67 | Pedir código de app autenticadora para entrar a Control, con sesión de 15 min, borrado del mensaje, bloqueo tras 5 fallos y códigos de respaldo | P1 | S |
| RQF-68 | Ofrecer a los usuarios PIN o app autenticadora opcionales, con bloqueo tras 5 fallos | P2 | S |
| RQF-69 | Mostrar a la administración asignado frente a nube real por usuario y en total | P1 | E |
| RNF-48 | Miembros quitados que conservan algún acceso | 0 | S |
| RNF-49 | Secretos de segundo paso guardados en claro o enviados por el chat sin borrarse | 0 | S |
| RNF-50 | Entradas al modo Control sin código válido | 0 | S |

## 7. Qué reemplaza de SGI-AMP-001 y del diseño de `feat/espacios`

| Antes | Ahora |
| --- | --- |
| AMP-001: cuota por espacio fijada por la administración | Asignación por usuario fijada por la administración; tamaño de cada espacio fijado por el usuario |
| AMP-001: compartidos solo los crea la administración; privado solo a pedido | Cada usuario crea sus espacios; el primer privado se crea al aprobarlo |
| AMP-001: el administrador de un compartido invita personas nuevas | El dueño solo invita usuarios ya activos; personas nuevas solo por la administración o por solicitud aprobada |
| AMP-001 RQF-51, RQF-52, RQF-58 | Reemplazados por RQF-62 a RQF-66 y RQF-69 |
| `feat/espacios`: el privado pasa a compartido al invitar | Solo con confirmación explícita y aviso; lo recomendado es crear otro espacio |
| `feat/espacios`: `/espacio` fuera de la entrega | Dentro: con 2 espacios por defecto hace falta |
| `feat/espacios`: Control sin autenticación adicional | Control con código de app autenticadora obligatorio |
