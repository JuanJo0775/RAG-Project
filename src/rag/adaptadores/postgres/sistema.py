"""Lo que se consulta antes de saber el espacio, y tablas sin espacio (ADR-020).

Usa la conexión dueña, que no está sujeta a la seguridad por filas: cada consulta nueva aquí se
revisa como un cambio de seguridad.
"""

from datetime import datetime, timedelta
from typing import Any, LiteralString
from uuid import UUID

import psycopg

BLOQUEO_DE_TAREA = timedelta(minutes=15)  # si el proceso cae, otro la retoma después


async def _todas(url: str, consulta: LiteralString) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        return await (await c.execute(consulta)).fetchall()


async def _una(
    url: str, consulta: LiteralString, datos: tuple[object, ...]
) -> tuple[Any, ...] | None:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(consulta, datos)
        return await cursor.fetchone() if cursor.description else None


async def persona(url: str, canal: str, remitente: str) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "SELECT u.id, m.espacio_id, m.rol FROM usuario u"
        " JOIN membresia m ON m.usuario_id = u.id"
        " WHERE u.canal = %s AND u.id_en_canal = %s AND u.estado = 'activo'"
        " ORDER BY m.rol = 'administrador' DESC LIMIT 1",
        (canal, remitente),
    )


async def espacio_de_invitacion(url: str, huella: str) -> UUID | None:
    fila = await _una(url, "SELECT espacio_id FROM invitacion WHERE huella = %s", (huella,))
    return fila[0] if fila else None


async def bloqueado(url: str, canal: str, remitente: str, ahora: datetime) -> bool:
    fila = await _una(
        url,
        "SELECT 1 FROM intento WHERE canal = %s AND id_en_canal = %s AND bloqueado_hasta > %s",
        (canal, remitente, ahora),
    )
    return fila is not None


async def anotar_desconocido(url: str, canal: str, remitente: str, ahora: datetime) -> None:
    await _una(
        url,
        "INSERT INTO intento (canal, id_en_canal, ultimo) VALUES (%s, %s, %s)"
        " ON CONFLICT (canal, id_en_canal) DO UPDATE SET ultimo = EXCLUDED.ultimo",
        (canal, remitente, ahora),
    )


async def anotar_fallo(url: str, canal: str, remitente: str, ahora: datetime) -> bool:
    fila = await _una(
        url,
        "INSERT INTO intento AS i (canal, id_en_canal, ultimo, fallos) VALUES (%s, %s, %s, 1)"
        " ON CONFLICT (canal, id_en_canal) DO UPDATE SET ultimo = EXCLUDED.ultimo,"
        " fallos = CASE WHEN i.fallos >= 4 THEN 0 ELSE i.fallos + 1 END,"
        " bloqueado_hasta = CASE WHEN i.fallos >= 4 THEN %s ELSE i.bloqueado_hasta END"
        " RETURNING fallos = 0",
        (canal, remitente, ahora, ahora + timedelta(hours=24)),
    )
    return bool(fila and fila[0])


async def tomar_tarea(url: str, ahora: datetime) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "WITH elegida AS (SELECT id FROM tarea WHERE"
        " (estado IN ('pendiente', 'reintentar') AND no_antes_de <= %s)"
        " OR (estado = 'en_curso' AND bloqueada_hasta <= %s)"
        " ORDER BY no_antes_de, id FOR UPDATE SKIP LOCKED LIMIT 1)"
        " UPDATE tarea t SET estado = 'en_curso', intentos = t.intentos + 1,"
        " bloqueada_hasta = %s FROM elegida, recepcion r, espacio e"
        " LEFT JOIN usuario u ON u.id = e.dueno_id"
        " WHERE t.id = elegida.id AND r.id = t.recepcion_id AND e.id = t.espacio_id"
        " RETURNING t.id, t.espacio_id, r.conversacion, r.usuario_id, t.adjunto, t.intentos,"
        " coalesce(t.tanda_id, t.id), t.copias,"
        " least(coalesce(e.tamano_max, 52428800), coalesce(u.tamano_max, 52428800))",
        (ahora, ahora, ahora + BLOQUEO_DE_TAREA),
    )


async def proxima_tarea(url: str) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(CASE WHEN estado = 'en_curso' THEN bloqueada_hasta ELSE no_antes_de END)"
        " FROM tarea WHERE estado NOT IN ('hecha', 'rechazada')",
        (),
    )
    return fila[0] if fila else None


async def leer_credencial(url: str, nombre: str) -> tuple[Any, ...] | None:
    return await _una(url, "SELECT contenido, semilla FROM credencial WHERE nombre = %s", (nombre,))


async def guardar_credencial(url: str, nombre: str, contenido: bytes, semilla: str) -> None:
    await _una(
        url,
        "INSERT INTO credencial (nombre, contenido, semilla) VALUES (%s, %s, %s)"
        " ON CONFLICT (nombre) DO UPDATE SET contenido = EXCLUDED.contenido,"
        " semilla = EXCLUDED.semilla, actualizada_en = now()",
        (nombre, contenido, semilla),
    )


async def copias_a_respaldar(url: str) -> list[tuple[Any, ...]]:
    """Solo para el respaldo que corre la persona dueña: todas las copias, de todo espacio."""
    return await _todas(
        url,
        "SELECT archivo_id, cuenta, objeto, huella_cifrada FROM copia"
        " ORDER BY archivo_id, verificada_en",
    )


async def originales_conservados(url: str) -> list[tuple[Any, ...]]:
    """Solo para restaurar: cada original con el nombre con que llegó."""
    return await _todas(
        url,
        "SELECT a.espacio_id, a.id, (SELECT t.adjunto ->> 'nombre' FROM tarea t"
        " WHERE t.archivo_id = a.id LIMIT 1) FROM archivo a WHERE a.conservado ORDER BY a.id",
    )
