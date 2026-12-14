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


# Lo que la persona dice de un archivo va con su envío, igual que un pie de foto (ADR-055).
LARGO_DE_LO_DICHO = 8_000


async def anadir_dicho(c: psycopg.AsyncConnection, recepciones: list[UUID], texto: str) -> None:
    await c.execute(
        "UPDATE recepcion SET texto = left(CASE WHEN texto = '' THEN %(t)s"
        " ELSE texto || chr(10) || %(t)s END, %(largo)s)"
        " WHERE id = ANY (%(ids)s) AND strpos(texto, %(t)s) = 0",
        {"t": texto.replace("\0", "").strip(), "ids": recepciones, "largo": LARGO_DE_LO_DICHO},
    )


# Lo dicho de un archivo, de todos sus envíos.
DICHO_DE = (
    "(SELECT string_agg(rd.texto, chr(10) ORDER BY rd.fecha) FROM tarea td"
    " JOIN recepcion rd ON rd.id = td.recepcion_id"
    " WHERE td.archivo_id = a.{columna} AND rd.texto <> '')"
)


async def ajustar_tipo(c: psycopg.AsyncConnection, espacio_id: UUID) -> None:
    """Compartido mientras haya más de una persona; privado si queda solo el dueño."""
    await c.execute(
        "UPDATE espacio SET tipo = CASE WHEN (SELECT count(*) FROM membresia"
        " WHERE espacio_id = %s AND baja IS NULL) > 1 THEN 'compartido' ELSE 'privado' END"
        " WHERE id = %s",
        (espacio_id, espacio_id),
    )
