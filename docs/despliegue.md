# Despliegue

Configurado el 06-dic-2026: Render + Neon (AC-22, ADR-018), ambos en plan gratuito y en Ohio.

| Parte | Cómo está |
| --- | --- |
| Servicio | Render, `rag-project`, Docker, rama `main`, plan Free |
| Dirección | https://rag-project-cu9n.onrender.com |
| Publicación | Automática en cada cambio de `main`, cuando el CI pasa |
| Señal de vida | `/salud` (no toca la base); `/salud/base` recuerda el resultado 15 min |
| Variables | `RAG_DATABASE_URL` (secreta, solo en Render), `RAG_MIGRAR_AL_ARRANCAR=1` |
| Base | Neon, proyecto `rag-project`, rama `production`, PostgreSQL 18, conexión directa |

## Activar la recepción por Telegram

Todo esto lo hace la persona en Render; ningún valor pasa por el repositorio ni por un chat.

1. **Archivo secreto** `rclone.conf`: en *Environment → Secret Files*, con el contenido de
   `secrets/rclone.conf`.
2. **Variables:** `RAG_TELEGRAM_TOKEN` (de BotFather), `RAG_ADMIN_TELEGRAM_ID`
   (`pwsh scripts/mi-id-telegram.ps1`, antes de activar el bot), `RAG_CLAVE_MAESTRA` (guardada
   también en el gestor de contraseñas y en papel) y `RAG_RCLONE_CONFIG=/etc/secrets/rclone.conf`.
3. Guardar y desplegar. Al arrancar, el servicio le indica a Telegram dónde entregar.
4. Enviar `/start` al bot (muestra los botones) y luego una foto: debe responder "✅ Guardado".

## Activar Control (la administración con código de app autenticadora)

Control exige un código de 6 dígitos (ADR-025). Se activa **una sola vez, en tu PC**, nunca en
Render ni en un chat:

1. Envía `/start` al bot desde tu cuenta de administración (así existe tu usuario).
2. En PowerShell, dentro del repositorio, pon las tres variables **solo en esa sesión** (no en
   archivos): `RAG_DATABASE_URL` (la de Neon), `RAG_CLAVE_MAESTRA` y `RAG_ADMIN_TELEGRAM_ID`.
3. Corre `uv run python -m rag totp-admin`. Muestra **una sola vez** el secreto, el enlace y
   **10 códigos de respaldo**. En la base solo queda el secreto sellado con la clave maestra y las
   huellas de los códigos.
4. Guarda los 10 códigos fuera de este equipo (gestor de contraseñas y papel).
5. En Google Authenticator: *Agregar código → Introducir clave de configuración*, con cuenta
   «RAG» y el secreto mostrado.
6. Cierra la ventana (así desaparecen las variables y lo mostrado) y en el bot toca
   `🛠 Control`: te pide el código y borra tu mensaje.

Para cambiar de teléfono o si pierdes la app: `uv run python -m rag totp-admin --reiniciar`
con las mismas variables. Cada código de respaldo sirve una vez. Cinco códigos incorrectos bloquean
Control 24 horas. La sesión de Control se cierra sola a los 15 minutos sin usarla.

## Suspender, revocar y borrar

Qué ve cada rol y cuándo se libera el espacio de las nubes:

| Acción | Quién | Qué pasa | Espacio de la nube |
|---|---|---|---|
| Suspender | Administración (Control → Usuarios) | La persona no recibe respuesta; sus datos quedan intactos. Reactivar la devuelve. | No se libera |
| Revocar | Administración | La persona sale y no vuelve; sus espacios quedan sin acceso, también para sus invitados, hasta depurarlos. | Se libera al depurar |
| Borrar un espacio | Su dueño (⚙️ Ajustes → 🗑 Borrar, escribiendo el nombre) | Va a la papelera 7 días; se recupera en ♻️ Papelera. Pasado el plazo, se borra para siempre. | Se libera al depurar (7 días) |
| Vaciar un espacio | Su dueño (🧹 Vaciar, escribiendo el nombre) | Se borran todos sus archivos al momento, también de las nubes; el espacio y sus personas se quedan. | Se libera en minutos |
| Cambiar copias | Su dueño (⚙️ Ajustes → 💾 Copias) | Pasar a doble repone una copia por archivo; pasar a simple borra la sobrante. | Sube o baja según el cambio |

Un borrado de nubes que falla (nube caída) no se pierde ni borra nada a medias: se reintenta
solo cada pocos minutos. Para comprobar que no queda nada, mira las carpetas de las nubes
después de la depuración; las filas del espacio ya no existen en la base.

## Cómo se ve el bot

- Los mensajes usan negrita y barras de uso (🟩, o 🟥 desde el 90 %). Al tocar un botón, el bot cambia ese mismo mensaje.
- **Primera vez:** quien entra con una invitación recibe una introducción y pone nombre a su primer espacio, que tiene toda su nube. Al crear otro que no cabe, el bot enseña cómo quedaría cada uno y pide confirmar; nada guardado se borra.
- **Limpiar chat:** `/limpiar`. Telegram solo deja borrar mensajes de las últimas 48 horas; lo más antiguo se queda. No borra archivos.
- **Código de Control:** se marca en el teclado de botones (el chat solo muestra círculos). Para un código de respaldo, «Usar código de respaldo» y escribirlo; el bot borra el mensaje.
- El nombre, la descripción y la lista de órdenes del bot se actualizan solos al arrancar.

## Límites de Render gratis (decisión del 11-dic-2026)

- **Archivos de hasta 20 MB:** es el máximo que Telegram deja bajar a un bot; por eso ningún
  usuario puede tener un tope de archivo por encima de 20 MB, aunque Control ofrezca 50 MB.
- Duerme tras 15 minutos sin tráfico y despierta en ~1 minuto: si hace falta, un monitor externo
  que consulte `/salud` cada 10 minutos lo mantiene despierto.
- Si hacen falta archivos más grandes, OCR o transcripción local, se pasa a una máquina propia.

**Koofr** se conecta desde el bot (Control → Nubes), sin tocar Render (ADR-049).
**Telegram** se enlaza igual, con un canal privado y un código; solo guarda segundas copias (ADR-050).
**Google Drive, Box y MEGA** también (ADR-052): en una instalación nueva se puede omitir
`RAG_RCLONE_CONFIG` y conectar todas desde el bot.

La configuración de las cuentas se copia cifrada a la base y desde ahí se usa. Si se vuelve a
conectar una cuenta, basta con reemplazar el archivo secreto. Cuando Gmail pase a 15 GB, poner
`RAG_CUENTAS=rag-gmail:google:15,rag-mega:mega:20,rag-box:box:10:250` (hecho el 11-dic-2026).
Cada archivo se guarda una vez. La administración puede elegir doble copia en ⚙️ Ajustes; `RAG_COPIAS` es
solo el valor inicial (ADR-022).

**IA (Gemini):** `RAG_GEMINI_API_KEY_TRANSCRIBIR` y `RAG_GEMINI_API_KEY_ORGANIZAR` en Render (secretas).
Sin la primera no se analiza ni organiza nada y lo recibido queda en cola; sin la segunda se usa la
primera. `RAG_CONTEXTO_MINUTOS` (5) es la espera sin envíos antes de organizar. `RAG_IA_MODELO` y `RAG_IA_VERIFICADOR` cambian los modelos (ADR-029). `RAG_IA_TOPE_USD` (5) es el gasto máximo de IA al mes (ADR-037). Las dos
claves deben ser de proyectos propios, sin sumar cuentas para multiplicar el cupo (ADR-011).

**Páginas públicas:** `/` y `/privacidad` (`src/rag/adaptadores/paginas.py`). Si cambia lo que el
sistema hace con los datos, se actualizan antes de publicar el cambio.

**Google Drive:** proyecto `rag-almacen` en Google Cloud, credencial de escritorio propia, permiso
`drive.file`, en producción desde el 07-dic-2026. El secreto vive solo en la configuración de rclone.

**Publicar:** PR de `dev` a `main` (merge commit).

**Volver atrás:** en Render, *Rollback* a un despliegue anterior. Una migración no se revierte sola:
si el cambio incluyó una, hay que revertirla antes.

**Límites a vigilar:** Render Free se duerme tras 15 minutos sin visitas y la primera respuesta
tarda; Neon da 1 GB y horas de cómputo limitadas al mes.

**Si cambia la contraseña de Neon:** copiar la nueva cadena de conexión en Render. Nunca al
repositorio ni a un chat.
