"""Cada prueba usa una base temporal propia en el servidor de RAG_DATABASE_URL."""

import asyncio
import os
import uuid
from collections.abc import Coroutine, Iterator
from typing import Any

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from rag.adaptadores.postgres.migrar import migrar


def ejecutar[T](corrutina: Coroutine[Any, Any, T]) -> T:
    # psycopg asíncrono no funciona con el bucle por defecto de Windows.
    return asyncio.run(corrutina, loop_factory=asyncio.SelectorEventLoop)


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
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(nombre))


@pytest.fixture
def base(base_vacia: str) -> str:
    migrar(base_vacia)
    return base_vacia
