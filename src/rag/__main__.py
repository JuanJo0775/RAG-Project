"""Arranque: `python -m rag [servir|migrar]`."""

import argparse
import logging
import os
import sys
from collections.abc import Sequence

import uvicorn

from rag.adaptadores.postgres.conexion import base_disponible
from rag.adaptadores.postgres.migrar import migrar
from rag.adaptadores.registro import configurar_registro
from rag.adaptadores.web import crear_app
from rag.config.ajustes import Ajustes, ErrorDeConfiguracion, cargar

registro = logging.getLogger("rag")


def _servir(ajustes: Ajustes) -> None:
    async def comprobar_base() -> bool:
        url = ajustes.database_url
        return url is not None and await base_disponible(url)

    if ajustes.migrar_al_arrancar and ajustes.database_url:
        migrar(ajustes.database_url)
    registro.info("arranque")
    uvicorn.run(
        crear_app(comprobar_base),
        host=ajustes.host,
        port=ajustes.puerto,
        log_config=None,
        access_log=False,  # las rutas llevarán enlaces firmados (DS-08)
        loop="asyncio:SelectorEventLoop",  # psycopg asíncrono lo exige en Windows
    )


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(prog="rag")
    analizador.add_argument("orden", nargs="?", choices=["servir", "migrar"], default="servir")
    orden = analizador.parse_args(argv).orden
    try:
        ajustes = cargar(os.environ)
        if orden == "migrar" and not ajustes.database_url:
            raise ErrorDeConfiguracion("falta RAG_DATABASE_URL")
    except ErrorDeConfiguracion as error:
        print(f"rag: {error}", file=sys.stderr)
        return 2
    configurar_registro(ajustes.nivel_log)
    try:
        if orden == "migrar":
            assert ajustes.database_url  # noqa: S101 - comprobado arriba; ayuda a mypy
            migrar(ajustes.database_url)
        else:
            _servir(ajustes)
    except Exception:
        # La traza por defecto de Python escribiría el texto del error, que puede citar
        # la cadena de conexión (RNF-28, RNF-32).
        registro.exception("migracion_fallida" if orden == "migrar" else "arranque_fallido")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
