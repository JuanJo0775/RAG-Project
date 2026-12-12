"""Responder, deshacer y recordar, cada espacio dentro de en_espacio (ADR-017)."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

import psycopg
from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.busqueda import llano
from rag.dominio.organizacion import Entidad, clave
from rag.dominio.persona import Persona
from rag.puertos.organizacion import Pregunta
from rag.puertos.preguntas import Organizacion, Recordatorio

_PREGUNTAS = (
    "SELECT p.id, p.dicho, n.id, n.nombre, n.dimension_id, n.clase, p.elementos, p.conversacion"
    " FROM pregunta p JOIN entidad n ON n.id = p.entidad_id"
)


def _pregunta(fila: tuple[Any, ...]) -> Pregunta:
    return Pregunta(fila[0], fila[1], Entidad(*fila[2:6]), tuple(fila[6]))


class PreguntasPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def abiertas(self, persona: Persona) -> list[Pregunta]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                _PREGUNTAS + " WHERE p.estado = 'abierta' ORDER BY p.creada, p.id"
            )
            return [_pregunta(f) for f in await cursor.fetchall()]

    async def responder(self, persona: Persona, pregunta_id: UUID, si: bool) -> Pregunta | None:
        espacio = persona.espacio_id
        async with en_espacio(self._url, espacio) as c:
            await _bloquear(c, espacio)
            cursor = await c.execute(
                "UPDATE pregunta SET estado = %s WHERE id = %s AND estado = 'abierta' RETURNING id",
                ("si" if si else "no", pregunta_id),
            )
            if not await cursor.fetchone():
                return None
            cursor = await c.execute(_PREGUNTAS + " WHERE p.id = %s", (pregunta_id,))
            fila = await cursor.fetchone()
            assert fila is not None  # noqa: S101 - la acaba de marcar
            pregunta = _pregunta(fila)
            if si:
                await _es_lo_mismo(c, pregunta)
            else:
                await _es_otra_cosa(c, espacio, pregunta)
        return pregunta

    async def ultima(self, persona: Persona) -> Organizacion | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT c.id FROM contexto c WHERE c.usuario_id = %s AND c.estado = 'hecha'"
                " AND EXISTS (SELECT 1 FROM elemento e WHERE e.contexto_id = c.id)"
                " ORDER BY c.abierto DESC, c.id DESC LIMIT 1",
                (persona.usuario_id,),
            )
            if not (fila := await cursor.fetchone()):
                return None
            cursor = await c.execute(
                "SELECT titulo FROM elemento WHERE contexto_id = %s ORDER BY creado, id",
                (fila[0],),
            )
            return Organizacion(fila[0], tuple(f[0] for f in await cursor.fetchall()))

    async def deshacer(self, persona: Persona, contexto_id: UUID) -> int:
        espacio = persona.espacio_id
        async with en_espacio(self._url, espacio) as c:
            await _bloquear(c, espacio)
            cursor = await c.execute(
                "UPDATE contexto SET estado = 'deshecha'"
                " WHERE id = %s AND usuario_id = %s AND estado = 'hecha' RETURNING id",
                (contexto_id, persona.usuario_id),
            )
            if not await cursor.fetchone():
                return 0
            await c.execute(
                "UPDATE relacion SET estado = 'rechazada', autor = 'usuario'"
                " WHERE contexto_id = %s",
                (contexto_id,),
            )
            await c.execute(
                "UPDATE pregunta SET estado = 'descartada'"
                " WHERE contexto_id = %s AND estado = 'abierta'",
                (contexto_id,),
            )
            cursor = await c.execute(
                "SELECT e.id, e.titulo, e.fecha::text, e.fecha_origen, t.adjunto ->> 'nombre',"
                " (r.fecha AT TIME ZONE 'America/Bogota')::date"
                " FROM elemento e JOIN version v ON v.elemento_id = e.id AND v.numero = 1"
                " JOIN LATERAL (SELECT recepcion_id, adjunto FROM tarea"
                " WHERE archivo_id = v.archivo_id ORDER BY id LIMIT 1) t ON true"
                " JOIN recepcion r ON r.id = t.recepcion_id WHERE e.contexto_id = %s",
                (contexto_id,),
            )
            elementos = await cursor.fetchall()
            for elemento, titulo, fecha, origen, nombre, enviado in elementos:
                await c.execute(
                    "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo,"
                    " objetivo_id, antes, operacion) VALUES (%s, %s, now(), %s,"
                    " 'deshacer_organizacion', 'elemento', %s, %s, %s)",
                    (
                        uuid7(),
                        espacio,
                        f"usuario:{persona.usuario_id}",
                        elemento,
                        Jsonb({"titulo": titulo, "fecha": fecha, "fecha_origen": origen}),
                        f"deshacer:{contexto_id}",
                    ),
                )
                await c.execute(
                    "UPDATE elemento SET titulo = %s, titulo_origen = 'nombre', fecha = %s,"
                    " precision = 'dia', fecha_origen = 'envio', llano = %s WHERE id = %s",
                    (nombre, enviado, llano(nombre), elemento),
                )
        return len(elementos)

    async def por_recordar(self, ahora: datetime) -> list[Recordatorio]:
        recordatorios = []
        for espacio_id in await sistema.espacios_por_recordar(self._url, ahora):
            async with en_espacio(self._url, espacio_id) as c:
                cursor = await c.execute(
                    "UPDATE pregunta SET recordada = true WHERE estado = 'abierta'"
                    " AND NOT recordada AND creada <= %s - interval '7 days' RETURNING id",
                    (ahora,),
                )
                marcadas = [f[0] for f in await cursor.fetchall()]
                cursor = await c.execute(
                    _PREGUNTAS + " WHERE p.id = ANY (%s) ORDER BY p.creada, p.id", (marcadas,)
                )
                recordatorios += [Recordatorio(f[7], _pregunta(f)) for f in await cursor.fetchall()]
        return recordatorios

    async def proximo_recordatorio(self) -> datetime | None:
        return await sistema.proximo_recordatorio(self._url)


async def _bloquear(c: psycopg.AsyncConnection, espacio_id: UUID) -> None:
    """El mismo turno que al organizar: nadie crea la entidad por el otro lado."""
    await c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"org:{espacio_id}",))


async def _es_lo_mismo(c: psycopg.AsyncConnection, pregunta: Pregunta) -> None:
    await c.execute(
        "UPDATE entidad SET alias = array_append(alias, %s),"
        " llano_alias = llano_alias || ' | ' || %s WHERE id = %s AND NOT %s = ANY (alias)",
        (pregunta.dicho, clave(pregunta.dicho), pregunta.entidad.id, pregunta.dicho),
    )
    await c.execute(
        "UPDATE relacion SET estado = 'confirmada', autor = 'usuario'"
        " WHERE destino_id = %s AND origen_id = ANY (%s) AND estado = 'propuesta'",
        (pregunta.entidad.id, list(pregunta.elementos)),
    )


async def _es_otra_cosa(c: psycopg.AsyncConnection, espacio_id: UUID, pregunta: Pregunta) -> None:
    """Se crea lo dicho y se le pasa lo que se había unido a lo parecido."""
    original = pregunta.entidad
    await c.execute(
        "INSERT INTO entidad (id, espacio_id, dimension_id, nombre, llano, clase)"
        " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (espacio_id, llano, clase) DO NOTHING",
        (
            uuid7(),
            espacio_id,
            original.dimension,
            pregunta.dicho,
            clave(pregunta.dicho),
            original.clase,
        ),
    )
    cursor = await c.execute(
        "SELECT id FROM entidad WHERE llano = %s AND clase = %s",
        (clave(pregunta.dicho), original.clase),
    )
    fila = await cursor.fetchone()
    assert fila is not None  # noqa: S101 - recién insertada o ya estaba
    await c.execute(
        "INSERT INTO relacion (espacio_id, origen_tipo, origen_id, tipo, destino_tipo,"
        " destino_id, estado, autor, confianza, evidencia, contexto_id)"
        " SELECT espacio_id, origen_tipo, origen_id, tipo, destino_tipo, %s, 'confirmada',"
        " 'usuario', 1, evidencia, contexto_id FROM relacion"
        " WHERE destino_id = %s AND origen_id = ANY (%s) ON CONFLICT DO NOTHING",
        (fila[0], original.id, list(pregunta.elementos)),
    )
    await c.execute(
        "UPDATE relacion SET estado = 'rechazada', autor = 'usuario'"
        " WHERE destino_id = %s AND origen_id = ANY (%s)",
        (original.id, list(pregunta.elementos)),
    )
