"""Lo recibido y su cola de tareas sobre PostgreSQL (SDD §7, ADR-020)."""

from dataclasses import asdict
from datetime import datetime
from typing import cast
from uuid import UUID, uuid7

import psycopg
from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.tarea import Tanda, Tarea


async def _tanda_abierta(c: psycopg.AsyncConnection, espacio_id: UUID, conversacion: str) -> UUID:
    """La tanda a la que se suma lo que llega: la de hace poco o la que aún se está guardando."""
    # Un álbum llega en paralelo: de a uno por conversación para que no abra varias.
    await c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (conversacion,))
    cursor = await c.execute(
        "UPDATE tanda SET actualizada = now() WHERE id = (SELECT id FROM tanda g"
        " WHERE g.conversacion = %s AND (g.actualizada > now() - interval '90 seconds'"
        " OR EXISTS (SELECT 1 FROM tarea t WHERE t.tanda_id = g.id"
        " AND t.estado IN ('pendiente', 'en_curso')))"
        " ORDER BY g.actualizada DESC LIMIT 1) RETURNING id",
        (conversacion,),
    )
    if fila := await cursor.fetchone():
        return cast(UUID, fila[0])
    await c.execute(
        "INSERT INTO tanda (id, espacio_id, conversacion) VALUES (%s, %s, %s)",
        (nueva := uuid7(), espacio_id, conversacion),
    )
    return nueva


class BandejaPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def registrar(
        self, persona: Persona, mensaje: Mensaje, por_conservar: tuple[Adjunto, ...]
    ) -> bool:
        recepcion_id = uuid7()
        async with en_espacio(self._url, persona.espacio_id) as c:
            nueva = await c.execute(
                "INSERT INTO recepcion (id, espacio_id, usuario_id, canal, conversacion,"
                " mensaje, texto, fecha) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (canal, conversacion, mensaje, fecha) DO NOTHING",
                (
                    recepcion_id,
                    persona.espacio_id,
                    persona.usuario_id,
                    mensaje.canal,
                    mensaje.conversacion,
                    mensaje.id,
                    mensaje.texto,
                    mensaje.fecha,
                ),
            )
            if not nueva.rowcount:
                return False
            if not por_conservar:
                return True
            tanda_id = await _tanda_abierta(c, persona.espacio_id, mensaje.conversacion)
            for adjunto in por_conservar:
                await c.execute(
                    "INSERT INTO tarea (id, espacio_id, recepcion_id, adjunto, tanda_id)"
                    " VALUES (%s, %s, %s, %s, %s)",
                    (uuid7(), persona.espacio_id, recepcion_id, Jsonb(asdict(adjunto)), tanda_id),
                )
        return True

    async def tomar(self, ahora: datetime) -> Tarea | None:
        fila = await sistema.tomar_tarea(self._url, ahora)
        if fila is None:
            return None
        tarea_id, espacio_id, conversacion, usuario_id, adjunto, intentos, tanda_id, copias = fila
        return Tarea(
            tarea_id,
            espacio_id,
            conversacion,
            f"usuario:{usuario_id}",
            Adjunto(**adjunto),
            intentos,
            tanda_id,
            copias,
        )

    async def terminar(self, tarea: Tarea, archivo_id: UUID) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tarea SET estado = 'hecha', archivo_id = %s, error = NULL,"
                " bloqueada_hasta = NULL WHERE id = %s",
                (archivo_id, tarea.id),
            )

    async def reintentar(self, tarea: Tarea, cuando: datetime, error: str) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tarea SET estado = 'reintentar', no_antes_de = %s, error = %s,"
                " bloqueada_hasta = NULL WHERE id = %s",
                (cuando, error, tarea.id),
            )

    async def tanda(self, tarea: Tarea, hecha: bool) -> Tanda:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            cursor = await c.execute("SELECT aviso FROM tanda WHERE id = %s", (tarea.tanda_id,))
            aviso = await cursor.fetchone()
            cursor = await c.execute(
                "SELECT id, adjunto ->> 'tipo', adjunto ->> 'nombre', estado FROM tarea"
                " WHERE tanda_id = %s OR id = %s ORDER BY id",
                (tarea.tanda_id, tarea.tanda_id),
            )
            filas = await cursor.fetchall()
        guardados, fallos, en_curso = [], [], 0
        for tarea_id, tipo, nombre, estado in filas:
            if estado == "hecha" or (hecha and tarea_id == tarea.id):
                guardados.append((tipo, nombre))
            elif estado == "reintentar":
                fallos.append(nombre)
            else:
                en_curso += 1
        return Tanda(aviso[0] if aviso else None, tuple(guardados), en_curso, tuple(fallos))

    async def anotar_aviso(self, tarea: Tarea, mensaje_id: str) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tanda SET aviso = %s WHERE id = %s", (mensaje_id, tarea.tanda_id)
            )

    async def proxima(self) -> datetime | None:
        return await sistema.proxima_tarea(self._url)
