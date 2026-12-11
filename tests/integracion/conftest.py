"""Cada prueba usa una base temporal propia en el servidor de RAG_DATABASE_URL."""

import asyncio
import os
import time
import uuid
from collections.abc import Coroutine, Iterator
from typing import Any

import psycopg
import pytest
from psycopg import errors, sql
from psycopg.conninfo import make_conninfo

from rag.adaptadores.postgres.migrar import migrar


def ejecutar[T](corrutina: Coroutine[Any, Any, T]) -> T:
    # psycopg asíncrono no funciona con el bucle por defecto de Windows.
    return asyncio.run(corrutina, loop_factory=asyncio.SelectorEventLoop)


def _borrar(admin: psycopg.Connection, nombre: sql.Identifier) -> None:
    # Un proceso del propio servidor (p. ej. el vacuum automático) puede estar en la base:
    # el usuario de las pruebas no puede terminarlo, pero se va solo en un instante.
    for intento in range(10):
        try:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(nombre))
        except errors.InsufficientPrivilege:
            if intento == 9:
                raise
            time.sleep(0.3)
        else:
            return


@pytest.fixture
def base_vacia() -> Iterator[str]:
    servidor = os.environ.get("RAG_DATABASE_URL")
    if not servidor:
        if os.environ.get("CI"):
            pytest.fail("en CI las pruebas de integración necesitan RAG_DATABASE_URL")
        pytest.skip("sin RAG_DATABASE_URL")
    nombre = sql.Identifier(f"rag_test_{uuid.uuid4().hex}")
    with psycopg.connect(servidor, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(nombre))
        try:
            yield make_conninfo(servidor, dbname=nombre.as_string(admin).strip('"'))
        finally:
            _borrar(admin, nombre)


@pytest.fixture
def base(base_vacia: str) -> str:
    migrar(base_vacia)
    return base_vacia
