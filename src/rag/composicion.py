"""Arma la aplicación: el único sitio que conoce todos los adaptadores."""

import asyncio
import logging
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from starlette.applications import Starlette

from rag.adaptadores.cifrado import Boveda, CifradorAesGcm
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.conexion import base_disponible
from rag.adaptadores.postgres.credenciales import ConfiguracionDeCuentas
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.rclone import CuentaRclone
from rag.adaptadores.reloj import RelojSistema
from rag.adaptadores.telegram import CanalTelegram, secreto_de_webhook, traducir
from rag.adaptadores.web import crear_app
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.recepcion import Recepcion
from rag.config.ajustes import Ajustes
from rag.puertos.canal import ErrorDeCanal
from rag.trabajadores.conservacion import Trabajador

registro = logging.getLogger(__name__)


class ArranqueFallido(Exception):
    """Sin texto del error original: uvicorn escribe la traza completa del arranque."""


def crear_aplicacion(ajustes: Ajustes, cliente: httpx.AsyncClient | None = None) -> Starlette:
    url = ajustes.database_url

    async def comprobar_base() -> bool:
        return url is not None and await base_disponible(url)

    datos = ajustes.recepcion
    if datos is None or url is None:
        return crear_app(comprobar_base)

    carpeta = tempfile.TemporaryDirectory(prefix="rag-")
    configuracion = ConfiguracionDeCuentas(
        url, Boveda(datos.clave_maestra), datos.rclone_config, Path(carpeta.name) / "rclone.conf"
    )
    cuentas = [
        CuentaRclone(
            c.nombre,
            c.proveedor,
            c.nombre,
            c.capacidad,
            c.maximo_objeto,
            datos.rclone,
            configuracion.ruta,
            al_terminar=configuracion.guardar_si_cambio,
        )
        for c in datos.cuentas
    ]
    reloj = RelojSistema()
    canal = CanalTelegram(datos.token, cliente)
    bandeja = BandejaPostgres(url)
    almacen = Almacen(cuentas, CifradorAesGcm(datos.clave_maestra), RepositorioPostgres(url))
    recepcion = Recepcion(DirectorioPostgres(url), bandeja, canal, reloj, datos.admin)
    trabajador = Trabajador(bandeja, almacen, canal, reloj)
    secreto = secreto_de_webhook(datos.token)

    async def atender(actualizacion: object) -> None:
        mensaje = traducir(actualizacion)
        if mensaje is not None and await recepcion.atender(mensaje):
            trabajador.despertar()

    @asynccontextmanager
    async def ciclo_de_vida(_: Starlette) -> AsyncIterator[None]:
        try:
            await configuracion.preparar()
        except Exception:
            registro.exception("credenciales_fallidas")
            raise ArranqueFallido("no se pudo preparar el almacén") from None
        tarea = asyncio.create_task(trabajador.ejecutar())
        if datos.url_publica:
            try:
                await canal.registrar_webhook(f"{datos.url_publica}/telegram", secreto)
            except ErrorDeCanal:
                registro.warning("webhook_sin_registrar", exc_info=True)
        try:
            yield
        finally:
            tarea.cancel()
            with suppress(asyncio.CancelledError):
                await tarea
            await canal.cerrar()
            carpeta.cleanup()

    return crear_app(comprobar_base, telegram=(secreto, atender), ciclo_de_vida=ciclo_de_vida)
