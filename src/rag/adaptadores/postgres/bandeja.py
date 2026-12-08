"""Lo recibido y su cola de tareas sobre PostgreSQL (SDD §7, ADR-020)."""

from dataclasses import asdict
from datetime import datetime
from uuid import UUID, uuid7

from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.tarea import Tarea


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
            for adjunto in por_conservar:
                await c.execute(
                    "INSERT INTO tarea (id, espacio_id, recepcion_id, adjunto)"
                    " VALUES (%s, %s, %s, %s)",
                    (uuid7(), persona.espacio_id, recepcion_id, Jsonb(asdict(adjunto))),
                )
        return True

    async def tomar(self, ahora: datetime) -> Tarea | None:
        fila = await sistema.tomar_tarea(self._url, ahora)
        if fila is None:
            return None
        tarea_id, espacio_id, conversacion, usuario_id, adjunto, intentos = fila
        return Tarea(
            tarea_id,
            espacio_id,
            conversacion,
            f"usuario:{usuario_id}",
            Adjunto(**adjunto),
            intentos,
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

    async def proxima(self) -> datetime | None:
        return await sistema.proxima_tarea(self._url)
