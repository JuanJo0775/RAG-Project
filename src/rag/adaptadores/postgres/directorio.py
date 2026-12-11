"""Personas, espacios e invitaciones sobre PostgreSQL (ADR-017, ADR-020)."""

from datetime import datetime
from typing import cast
from uuid import NAMESPACE_URL, UUID, uuid5, uuid7

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.persona import ADMINISTRADOR, MIEMBRO, Espacio, Miembro, Persona

PERMISOS = {
    ADMINISTRADOR: ["consultar", "incorporar", "corregir", "exportar", "depurar", "administrar"],
    MIEMBRO: ["consultar", "incorporar", "corregir", "exportar"],
}


async def _anotar_evento(
    c: psycopg.AsyncConnection, espacio_id: UUID, actor: UUID, accion: str, objetivo: UUID
) -> None:
    await c.execute(
        "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo, objetivo_id,"
        " operacion) VALUES (%s, %s, now(), %s, %s, 'usuario', %s, %s)",
        (uuid7(), espacio_id, f"usuario:{actor}", accion, objetivo, f"{accion}:{uuid7()}"),
    )


async def _alta(
    c: psycopg.AsyncConnection,
    espacio_id: UUID,
    canal: str,
    remitente: str,
    nombre: str,
    rol: str,
) -> UUID:
    cursor = await c.execute(
        "INSERT INTO usuario (id, canal, id_en_canal, nombre) VALUES (%s, %s, %s, %s)"
        " ON CONFLICT (canal, id_en_canal) DO UPDATE SET nombre = EXCLUDED.nombre RETURNING id",
        (uuid7(), canal, remitente, nombre),
    )
    fila = await cursor.fetchone()
    assert fila is not None  # noqa: S101 - RETURNING siempre devuelve la fila
    await c.execute(
        "INSERT INTO membresia (espacio_id, usuario_id, rol, permisos) VALUES (%s, %s, %s, %s)"
        " ON CONFLICT DO NOTHING",
        (espacio_id, fila[0], rol, PERMISOS[rol]),
    )
    return cast(UUID, fila[0])


class DirectorioPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def persona(self, canal: str, remitente: str) -> Persona | None:
        fila = await sistema.persona(self._url, canal, remitente)
        return Persona(*fila) if fila else None

    async def crear_administrador(self, canal: str, remitente: str, nombre: str) -> Persona:
        # Id derivado de la persona: dos mensajes a la vez no crean dos espacios.
        espacio_id = uuid5(NAMESPACE_URL, f"rag:{canal}:{remitente}")
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "INSERT INTO espacio (id, nombre, proposito_borrador) VALUES (%s, %s, '')"
                " ON CONFLICT DO NOTHING",
                (espacio_id, nombre),
            )
            usuario_id = await _alta(c, espacio_id, canal, remitente, nombre, ADMINISTRADOR)
            await c.execute(
                "UPDATE espacio SET dueno_id = %s WHERE id = %s AND dueno_id IS NULL",
                (usuario_id, espacio_id),
            )
        persona = await self.persona(canal, remitente)
        assert persona is not None  # noqa: S101 - se acaba de crear
        return persona

    async def espacio(self, persona: Persona) -> Espacio:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT proposito, proposito_borrador, sensible, copias FROM espacio WHERE id = %s",
                (persona.espacio_id,),
            )
            fila = await cursor.fetchone()
        assert fila is not None  # noqa: S101 - la persona pertenece a un espacio
        return Espacio(*fila)

    async def pedir_proposito(self, persona: Persona, borrador: str | None) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await c.execute(
                "UPDATE espacio SET proposito_borrador = %s WHERE id = %s",
                (borrador, persona.espacio_id),
            )

    async def confirmar_proposito(self, persona: Persona) -> str | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "UPDATE espacio SET proposito = proposito_borrador, proposito_borrador = NULL"
                " WHERE id = %s AND proposito_borrador <> '' RETURNING proposito",
                (persona.espacio_id,),
            )
            fila = await cursor.fetchone()
        return str(fila[0]) if fila else None

    async def elegir_copias(self, persona: Persona, copias: int) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await c.execute(
                "UPDATE espacio SET copias = %s WHERE id = %s", (copias, persona.espacio_id)
            )
            await _anotar_evento(
                c, persona.espacio_id, persona.usuario_id, f"copias_{copias}", persona.espacio_id
            )

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await c.execute(
                "INSERT INTO invitacion (huella, espacio_id, vence) VALUES (%s, %s, %s)",
                (huella, persona.espacio_id, vence),
            )
            await _anotar_evento(
                c, persona.espacio_id, persona.usuario_id, "invitar", persona.espacio_id
            )

    async def canjear(
        self, canal: str, remitente: str, nombre: str, huella: str, ahora: datetime
    ) -> Persona | None:
        espacio_id = await sistema.espacio_de_invitacion(self._url, huella)
        if espacio_id is None:
            return None
        async with en_espacio(self._url, espacio_id) as c:
            gastada = await c.execute(
                "UPDATE invitacion SET usada_en = %s"
                " WHERE huella = %s AND usada_en IS NULL AND vence > %s",
                (ahora, huella, ahora),
            )
            if not gastada.rowcount:
                return None
            usuario_id = await _alta(c, espacio_id, canal, remitente, nombre, MIEMBRO)
            await _anotar_evento(c, espacio_id, usuario_id, "unirse", usuario_id)
        return await self.persona(canal, remitente)

    async def bloqueado(self, canal: str, remitente: str, ahora: datetime) -> bool:
        return await sistema.bloqueado(self._url, canal, remitente, ahora)

    async def anotar_fallo(self, canal: str, remitente: str, ahora: datetime) -> bool:
        return await sistema.anotar_fallo(self._url, canal, remitente, ahora)

    async def anotar_desconocido(self, canal: str, remitente: str, ahora: datetime) -> None:
        await sistema.anotar_desconocido(self._url, canal, remitente, ahora)

    async def miembros(self, persona: Persona) -> list[Miembro]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT u.id_en_canal, coalesce(u.nombre, ''), m.rol, max(r.fecha)"
                " FROM membresia m JOIN usuario u ON u.id = m.usuario_id"
                " LEFT JOIN recepcion r ON r.usuario_id = u.id"
                " GROUP BY u.id, m.rol ORDER BY u.creado_en"
            )
            filas = await cursor.fetchall()
        return [Miembro(*fila) for fila in filas]

    async def revocar(self, persona: Persona, canal: str, remitente: str) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "DELETE FROM membresia m USING usuario u WHERE u.id = m.usuario_id"
                " AND u.canal = %s AND u.id_en_canal = %s AND m.rol = 'miembro'"
                " RETURNING m.usuario_id",
                (canal, remitente),
            )
            fila = await cursor.fetchone()
            if fila is None:
                return False
            await _anotar_evento(c, persona.espacio_id, persona.usuario_id, "revocar", fila[0])
        return True

    async def marcar_sensible(self, persona: Persona, sensible: bool) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await c.execute(
                "UPDATE espacio SET sensible = %s WHERE id = %s",
                (sensible, persona.espacio_id),
            )
            accion = "marcar_sensible" if sensible else "quitar_sensible"
            await _anotar_evento(
                c, persona.espacio_id, persona.usuario_id, accion, persona.espacio_id
            )
