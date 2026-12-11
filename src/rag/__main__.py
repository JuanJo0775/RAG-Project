"""Arranque: `python -m rag [servir|migrar]`.

Opcional, a mano: `respaldar <disco>` y `restaurar <disco> <salida>`.
"""

import argparse
import asyncio
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import uvicorn

from rag.adaptadores.postgres.migrar import migrar
from rag.adaptadores.registro import configurar_registro
from rag.composicion import crear_aplicacion, cuentas_para_respaldo
from rag.config.ajustes import (
    Ajustes,
    AjustesAlmacen,
    ErrorDeConfiguracion,
    cargar,
    cargar_almacen,
    clave_maestra,
)
from rag.respaldo import BaseNoVacia, RestauracionIncompleta, Resumen, respaldar, restaurar

registro = logging.getLogger("rag")

# orden -> cuántas carpetas recibe
ORDENES = {"servir": 0, "migrar": 0, "respaldar": 1, "restaurar": 2}


def _servir(ajustes: Ajustes) -> None:
    if ajustes.migrar_al_arrancar and ajustes.database_url:
        migrar(ajustes.database_url)
    registro.info("arranque")
    uvicorn.run(
        crear_aplicacion(ajustes),
        host=ajustes.host,
        port=ajustes.puerto,
        log_config=None,
        access_log=False,  # las rutas llevarán enlaces firmados (DS-08)
        loop="asyncio:SelectorEventLoop",  # psycopg asíncrono lo exige en Windows
    )


async def _respaldar(url: str, almacen: AjustesAlmacen, disco: Path) -> Resumen:
    async with cuentas_para_respaldo(url, almacen) as cuentas:
        return await respaldar(url, almacen.clave_maestra, cuentas, disco)


def _ejecutar(orden: str, carpetas: list[Path], ajustes: Ajustes) -> int:
    url = cast(str, ajustes.database_url)  # comprobado para todo lo que no es servir
    if orden == "servir":
        _servir(ajustes)
    elif orden == "migrar":
        migrar(url)
    elif orden == "respaldar":
        resumen = asyncio.run(
            _respaldar(url, cargar_almacen(os.environ), carpetas[0]),
            loop_factory=asyncio.SelectorEventLoop,
        )
        print(
            f"Originales: {resumen.copiados} nuevos, {resumen.ya_estaban} ya estaban, "
            f"{resumen.fallidos} fallidos. Base guardada."
        )
        return 1 if resumen.fallidos else 0
    else:
        total = restaurar(url, clave_maestra(os.environ), carpetas[0], carpetas[1])
        print(f"Base restaurada y {total} originales recuperados en {carpetas[1]}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(prog="rag")
    analizador.add_argument("orden", nargs="?", choices=list(ORDENES), default="servir")
    analizador.add_argument("carpetas", nargs="*", type=Path)
    argumentos = analizador.parse_args(argv)
    orden, carpetas = argumentos.orden, argumentos.carpetas
    try:
        if len(carpetas) != ORDENES[orden]:
            raise ErrorDeConfiguracion(f"{orden} recibe {ORDENES[orden]} carpetas")
        ajustes = cargar(os.environ)
        if orden != "servir" and not ajustes.database_url:
            raise ErrorDeConfiguracion("falta RAG_DATABASE_URL")
        configurar_registro(ajustes.nivel_log)
        return _ejecutar(orden, carpetas, ajustes)
    except (ErrorDeConfiguracion, BaseNoVacia, RestauracionIncompleta) as error:
        print(f"rag: {error}", file=sys.stderr)
        return 2
    except Exception:
        # La traza por defecto de Python escribiría el texto del error, que puede citar
        # la cadena de conexión (RNF-28, RNF-32).
        nombres = {"servir": "arranque_fallido", "migrar": "migracion_fallida"}
        registro.exception(nombres.get(orden, "respaldo_fallido"))
        return 1


if __name__ == "__main__":
    sys.exit(main())
