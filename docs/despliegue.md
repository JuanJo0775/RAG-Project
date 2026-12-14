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

## Instalar de cero

Todo esto lo hace la persona en su alojamiento; ningún valor pasa por el repositorio ni por un
chat. El orden importa:

1. **Crear el bot:** en Telegram, abre @BotFather, envía `/newbot`, ponle nombre y guarda el token.
2. **Tu identificador:** `pwsh scripts/mi-id-telegram.ps1`, antes de activar el bot.
3. **Base de datos:** un PostgreSQL con pgvector (por ejemplo, Neon).
4. **Variables** del servicio:
   - `RAG_DATABASE_URL` y `RAG_MIGRAR_AL_ARRANCAR=1`.
   - `RAG_TELEGRAM_TOKEN` y `RAG_ADMIN_TELEGRAM_ID`.
   - `RAG_CLAVE_MAESTRA` (32 bytes en base64; guárdala también en el gestor de contraseñas y en
     papel: sin ella no se abre nada de lo guardado).
   - `RAG_URL_PUBLICA`, la dirección `https://` del servicio. Sin ella no hay botones para
     conectar nubes. En Render se toma sola.
   - `RAG_GEMINI_API_KEY_TRANSCRIBIR` (opcional; sin ella no se organiza ni se busca por lo que
     dice cada archivo).
5. **Desplegar.** Al arrancar, el servicio le indica a Telegram dónde entregar.
6. Envía `/start` al bot.
7. **Activa Control** (sección siguiente).
8. En el bot: 🛠 Control → ☁️ Nubes → conecta al menos una nube.
9. Envía una foto: debe responder "✅ Guardado". Lo que hayas enviado antes de conectar la nube
   se guarda entonces.

**Instalación que ya usaba `rclone.conf`:** no quites `RAG_RCLONE_CONFIG` ni el archivo secreto
(*Environment → Secret Files*) sin haber vuelto a conectar esas cuentas desde el bot: los archivos
guardados en ellas quedarían sin cuenta.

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

- **Desconectar una nube** borra los respaldos de la base que haya en ella y no retira el permiso
  que se le dio: eso se hace en la web del proveedor.
- **Archivos grandes:** sin más configuración el tope es 20 MB, lo que Telegram deja bajar a un
  bot. Con `RAG_TELEGRAM_API_ID` y `RAG_TELEGRAM_API_HASH` sube a 200 MB (ADR-053). Se sacan una
  sola vez en https://my.telegram.org → *API development tools*, con el número de cualquiera de
  tus cuentas; se pegan en Render como secretas, nunca en un chat ni en el repositorio.
- Las copias en el canal de Telegram siguen siendo de hasta 20 MB.
- Cada archivo grande gasta tráfico de salida de Render (se sube a la nube) y ocupa su disco
  temporal mientras se guarda.
- Duerme tras 15 minutos sin tráfico y despierta en ~1 minuto: si hace falta, un monitor externo
  que consulte `/salud` cada 10 minutos lo mantiene despierto.
- Si hacen falta archivos de más de 200 MB o transcripción local, se pasa a una máquina propia.

**Koofr** se conecta desde el bot (Control → Nubes), sin tocar Render (ADR-049).
**Telegram** se enlaza igual, con un canal privado y un código; solo guarda segundas copias (ADR-050).
**Google Drive, Box y MEGA** también (ADR-052): en una instalación nueva se puede omitir
`RAG_RCLONE_CONFIG` y conectar todas desde el bot.
Si Box no deja crear la aplicación, su página también acepta el permiso que imprime
`rclone authorize "box"` en un computador (en el repositorio:
`.herramientas\rclone.exe authorize box`, tras `scripts/instalar-rclone.ps1`).

La configuración de las cuentas se copia cifrada a la base y desde ahí se usa. Si una cuenta deja
de dejar entrar (contraseña o permiso vencidos), se arregla en el bot con «🔑 Volver a entrar»: se
comprueba que sea la misma cuenta y los archivos se quedan donde están. Cuando Gmail pase a 15 GB, poner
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
