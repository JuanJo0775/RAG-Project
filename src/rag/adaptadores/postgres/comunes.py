"""Lo que comparten los módulos de PostgreSQL."""

from uuid import UUID, uuid7

import psycopg

from rag.dominio.persona import ADMINISTRADOR, MIEMBRO

PERMISOS = {
    ADMINISTRADOR: ["consultar", "incorporar", "corregir", "exportar", "depurar", "administrar"],
    MIEMBRO: ["consultar", "incorporar", "corregir", "exportar"],
}


async def anotar_evento(
    c: psycopg.AsyncConnection,
    espacio_id: UUID,
    actor: UUID,
    accion: str,
    objetivo: UUID,
    tipo: str = "usuario",
) -> None:
    await c.execute(
        "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo, objetivo_id,"
        " operacion) VALUES (%s, %s, now(), %s, %s, %s, %s, %s)",
        (uuid7(), espacio_id, f"usuario:{actor}", accion, tipo, objetivo, f"{accion}:{uuid7()}"),
    )


async def ajustar_tipo(c: psycopg.AsyncConnection, espacio_id: UUID) -> None:
    """Compartido mientras haya más de una persona; privado si queda solo el dueño."""
    await c.execute(
        "UPDATE espacio SET tipo = CASE WHEN (SELECT count(*) FROM membresia"
        " WHERE espacio_id = %s AND baja IS NULL) > 1 THEN 'compartido' ELSE 'privado' END"
        " WHERE id = %s",
        (espacio_id, espacio_id),
    )
