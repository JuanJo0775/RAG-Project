"""Migraciones versionadas y reversibles (C09) con Alembic."""

from collections.abc import Callable
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

CARPETA = Path(__file__).parent / "migraciones"


def _aplicar(database_url: str, orden: Callable[[Config, str], None], revision: str) -> None:
    # La conexión la abre psycopg, así sirve cualquier forma de cadena de conexión.
    motor = create_engine(
        "postgresql+psycopg://",
        creator=lambda: psycopg.connect(database_url),
        poolclass=NullPool,
    )
    configuracion = Config()
    configuracion.set_main_option("script_location", str(CARPETA))
    with motor.begin() as conexion:
        configuracion.attributes["conexion"] = conexion
        orden(configuracion, revision)


def migrar(database_url: str, revision: str = "head") -> None:
    _aplicar(database_url, command.upgrade, revision)


def revertir(database_url: str, revision: str = "base") -> None:
    _aplicar(database_url, command.downgrade, revision)
