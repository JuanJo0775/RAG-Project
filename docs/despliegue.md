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

La configuración de las cuentas se copia cifrada a la base y desde ahí se usa. Si se vuelve a
conectar una cuenta, basta con reemplazar el archivo secreto. Cuando Gmail pase a 15 GB, poner
`RAG_CUENTAS=rag-gmail:google:15,rag-mega:mega:20,rag-box:box:10:250` (hecho el 11-dic-2026).
Cada archivo se guarda una vez. La administración puede elegir doble copia en ⚙️ Ajustes; `RAG_COPIAS` es
solo el valor inicial (ADR-022).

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
