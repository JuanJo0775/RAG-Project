"""Única puerta a los datos de un espacio (ADR-014, ADR-017)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import psycopg

registro = logging.getLogger(__name__)


@asynccontextmanager
async def en_espacio(database_url: str, espacio_id: UUID) -> AsyncIterator[psycopg.AsyncConnection]:
    """Transacción con el rol sin privilegios y el espacio fijado; se confirma al salir."""
    async with (
        await psycopg.AsyncConnection.connect(database_url) as conexion,
        conexion.transaction(),
    ):
        await conexion.execute("SET LOCAL ROLE rag_app")
        await conexion.execute("SELECT set_config('rag.espacio_id', %s, true)", (str(espacio_id),))
        yield conexion


async def base_disponible(database_url: str) -> bool:
    try:
        async with await psycopg.AsyncConnection.connect(
            database_url, connect_timeout=5
        ) as conexion:
            await conexion.execute("SELECT 1")
    except psycopg.Error:
        registro.warning("base_no_disponible", exc_info=True)
        return False
    return True
