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
