"""Respaldo opcional en un disco: originales cifrados y la base cifrada (C02).

Se arma aquí, junto a la composición: solo lo corre a mano la persona dueña de los datos.
"""

import asyncio
import hashlib
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import groupby
from operator import itemgetter
from pathlib import Path

from rag.adaptadores.carpeta import CuentaCarpeta
from rag.adaptadores.cifrado import Boveda, CifradorAesGcm
from rag.adaptadores.postgres import respaldo as base_de_datos
from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.migrar import migrar
from rag.aplicacion.almacen import Almacen, NoRecuperable
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta

registro = logging.getLogger(__name__)

USO = b"rag/respaldo"


class BaseNoVacia(Exception):
    """Restaurar solo sobre una base vacía, para no mezclar ni pisar datos."""


class RestauracionIncompleta(Exception):
    """Los datos quedaron cargados, pero faltan originales en el disco."""


@dataclass
class Resumen:
    copiados: int = 0
    ya_estaban: int = 0
    fallidos: int = 0


def _huella(ruta: Path) -> str:
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


async def respaldar(
    database_url: str, clave_maestra: bytes, cuentas: Sequence[CuentaDeAlmacen], disco: Path
) -> Resumen:
    originales = disco / "originales"
    originales.mkdir(parents=True, exist_ok=True)
    (disco / "base").mkdir(exist_ok=True)
    por_nombre = {cuenta.nombre: cuenta for cuenta in cuentas}
    resumen = Resumen()
    filas = await sistema.copias_a_respaldar(database_url)
    for _, copias in groupby(filas, key=itemgetter(0)):
        await _traer(list(copias), por_nombre, originales, resumen)
    # La base va después: todo lo que menciona ya está en el disco.
    paquete = await asyncio.to_thread(base_de_datos.exportar, database_url)
    sello = Boveda(clave_maestra, USO).sellar(paquete)
    (disco / "base" / f"{datetime.now(UTC):%Y%m%d-%H%M%S}.cifrado").write_bytes(sello)
    return resumen


async def _traer(
    copias: list[tuple[object, ...]],
    cuentas: dict[str, CuentaDeAlmacen],
    originales: Path,
    resumen: Resumen,
) -> None:
    for _, _, objeto, huella in copias:
        destino = originales / str(objeto)
        if destino.is_file() and _huella(destino) == huella:
            resumen.ya_estaban += 1
            return
    for _, nombre, objeto, huella in copias:
        cuenta = cuentas.get(str(nombre))
        if cuenta is None:
            continue
        parcial = originales / f"{objeto}.parcial"
        try:
            await cuenta.bajar(str(objeto), parcial)
            if _huella(parcial) == huella:
                parcial.replace(originales / str(objeto))
                resumen.copiados += 1
                return
            registro.warning("copia_distinta")
        except ErrorDeCuenta:
            registro.warning("copia_fallida", exc_info=True)
        finally:
            parcial.unlink(missing_ok=True)
    resumen.fallidos += 1


def _nombre_seguro(nombre: str) -> str:
    # El nombre lo puso quien envió el archivo: no puede decidir dónde se escribe.
    limpio = re.sub(r"[^\w.\- ]", "_", nombre.replace("\\", "/").rsplit("/", 1)[-1])
    return limpio.strip(". ")[-100:] or "original"


def restaurar(database_url: str, clave_maestra: bytes, disco: Path, salida: Path) -> int:
    """Carga la base del último respaldo y descifra los originales en `salida`."""
    paquetes = sorted((disco / "base").glob("*.cifrado"))
    if not paquetes:
        raise FileNotFoundError("no hay ningún respaldo de la base en ese disco")
    # Se abre antes de tocar la base: con otra clave maestra no se cambia nada.
    paquete = Boveda(clave_maestra, USO).abrir(paquetes[-1].read_bytes())
    if not base_de_datos.vacia(database_url):
        raise BaseNoVacia("la base de destino ya tiene datos")
    migrar(database_url)
    base_de_datos.importar(database_url, paquete)
    return asyncio.run(
        _recuperar(database_url, clave_maestra, disco / "originales", salida),
        loop_factory=asyncio.SelectorEventLoop,
    )


async def _recuperar(
    database_url: str, clave_maestra: bytes, originales: Path, salida: Path
) -> int:
    nombres = {str(fila[1]) for fila in await sistema.copias_a_respaldar(database_url)}
    almacen = Almacen(
        [CuentaCarpeta(nombre, originales) for nombre in nombres],
        CifradorAesGcm(clave_maestra),
        RepositorioPostgres(database_url),
    )
    hechos = faltan = 0
    for espacio_id, archivo_id, nombre in await sistema.originales_conservados(database_url):
        carpeta = salida / str(espacio_id)
        carpeta.mkdir(parents=True, exist_ok=True)
        destino = carpeta / f"{archivo_id}_{_nombre_seguro(nombre or '')}"
        try:
            await almacen.recuperar(espacio_id, archivo_id, destino)
            hechos += 1
        except NoRecuperable:
            faltan += 1
    if faltan:
        raise RestauracionIncompleta(f"{hechos} originales recuperados y {faltan} sin copia sana")
    return hechos
