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
        "UPDATE recepcion r SET texto = left(CASE WHEN r.texto = '' THEN %(t)s"
        " ELSE r.texto || chr(10) || %(t)s END, %(largo)s),"
        # Sensible el espacio o cualquiera de los archivos de que se habla: no va a la IA (DS-10).
        " reservado = r.reservado"
        " OR EXISTS (SELECT 1 FROM espacio e WHERE e.id = r.espacio_id AND e.sensible)"
        " OR EXISTS (SELECT 1 FROM tarea t JOIN version v ON v.archivo_id = t.archivo_id"
        " JOIN elemento el ON el.id = v.elemento_id"
        " WHERE t.recepcion_id = ANY (%(ids)s) AND el.sensible)"
        " WHERE r.id = ANY (%(ids)s) AND strpos(r.texto, %(t)s) = 0",
        {"t": texto.replace("\0", "").strip(), "ids": recepciones, "largo": LARGO_DE_LO_DICHO},
    )


# Lo dicho de un archivo, de todos sus envíos.
DICHO_DE = (
    "(SELECT string_agg(rd.texto, chr(10) ORDER BY rd.fecha) FROM tarea td"
    " JOIN recepcion rd ON rd.id = td.recepcion_id"
    " WHERE td.archivo_id = a.{columna} AND rd.texto <> '')"
)
# Lo mismo sin lo reservado: lo único que puede salir hacia una IA.
DICHO_PARA_IA = DICHO_DE.replace("rd.texto <> ''", "rd.texto <> '' AND NOT rd.reservado")


async def ajustar_tipo(c: psycopg.AsyncConnection, espacio_id: UUID) -> None:
    """Compartido mientras haya más de una persona; privado si queda solo el dueño."""
    await c.execute(
        "UPDATE espacio SET tipo = CASE WHEN (SELECT count(*) FROM membresia"
        " WHERE espacio_id = %s AND baja IS NULL) > 1 THEN 'compartido' ELSE 'privado' END"
        " WHERE id = %s",
        (espacio_id, espacio_id),
    )
