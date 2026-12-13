"""Única puerta a los datos de un espacio (ADR-014, ADR-017)."""

import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from uuid import UUID

import psycopg

registro = logging.getLogger(__name__)

_SOLO_LECTURA: ContextVar[bool] = ContextVar("solo_lectura", default=False)


@contextmanager
def solo_lectura() -> Iterator[None]:
    """Lo que se haga dentro no puede escribir: así atiende a los chats externos (ADR-035)."""
    marca = _SOLO_LECTURA.set(True)
    try:
        yield
    finally:
        _SOLO_LECTURA.reset(marca)


@asynccontextmanager
async def en_espacio(
    database_url: str, espacio_id: UUID, *, cuenta_propia: bool = False
) -> AsyncIterator[psycopg.AsyncConnection]:
    """Transacción con el rol sin privilegios y el espacio fijado; se confirma al salir.

    `cuenta_propia` es para lo que el sistema anota de sí mismo (el gasto de IA): se escribe
    aunque se esté atendiendo en solo lectura.
    """
    async with (
        await psycopg.AsyncConnection.connect(database_url) as conexion,
        conexion.transaction(),
    ):
        if _SOLO_LECTURA.get() and not cuenta_propia:
            await conexion.execute("SET TRANSACTION READ ONLY")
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
