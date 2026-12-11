"""Arma la aplicación: el único sitio que conoce todos los adaptadores."""

import asyncio
import logging
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from starlette.applications import Starlette

from rag.adaptadores.cifrado import Boveda, CifradorAesGcm
from rag.adaptadores.postgres.administracion import AdministracionPostgres
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import base_disponible
from rag.adaptadores.postgres.credenciales import ConfiguracionDeCuentas
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.adaptadores.postgres.mantenimiento import MantenimientoPostgres
from rag.adaptadores.postgres.segundo_paso import SegundoPasoPostgres
from rag.adaptadores.postgres.sesiones import SesionesPostgres
from rag.adaptadores.rclone import CuentaRclone
from rag.adaptadores.reloj import RelojSistema
from rag.adaptadores.telegram import CanalTelegram, secreto_de_webhook, traducir
from rag.adaptadores.web import crear_app
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.control import Control
from rag.aplicacion.mantenimiento import Mantenimiento
from rag.aplicacion.pantallas import Pantallas
from rag.aplicacion.recepcion import Recepcion
from rag.config.ajustes import Ajustes, AjustesAlmacen
from rag.puertos.canal import ErrorDeCanal
from rag.trabajadores.conservacion import Trabajador
from rag.trabajadores.mantenimiento import TrabajadorDeMantenimiento

registro = logging.getLogger(__name__)


class ArranqueFallido(Exception):
    """Sin texto del error original: uvicorn escribe la traza completa del arranque."""


def cuentas_rclone(
    almacen: AjustesAlmacen,
    config: Path,
    al_terminar: Callable[[], Awaitable[None]] | None = None,
) -> list[CuentaRclone]:
    return [
        CuentaRclone(
            c.nombre,
            c.proveedor,
            c.nombre,
            c.capacidad,
            c.maximo_objeto,
            almacen.rclone,
            config,
            al_terminar=al_terminar,
        )
        for c in almacen.cuentas
    ]


@asynccontextmanager
async def cuentas_para_respaldo(
    database_url: str, almacen: AjustesAlmacen
) -> AsyncIterator[list[CuentaRclone]]:
    """Con la configuración que usa el servicio; si nunca se activó, con la del equipo."""
    with tempfile.TemporaryDirectory(prefix="rag-") as carpeta:
        configuracion = ConfiguracionDeCuentas(
            database_url,
            Boveda(almacen.clave_maestra),
            almacen.rclone_config,
            Path(carpeta) / "rclone.conf",
        )
        if await configuracion.abrir_vigente():
            yield cuentas_rclone(almacen, configuracion.ruta, configuracion.guardar_si_cambio)
        else:
            yield cuentas_rclone(almacen, almacen.rclone_config)


def crear_aplicacion(ajustes: Ajustes, cliente: httpx.AsyncClient | None = None) -> Starlette:
    url = ajustes.database_url

    async def comprobar_base() -> bool:
        return url is not None and await base_disponible(url)

    datos = ajustes.recepcion
    if datos is None or url is None:
        return crear_app(comprobar_base)

    carpeta = tempfile.TemporaryDirectory(prefix="rag-")
    configuracion = ConfiguracionDeCuentas(
        url,
        Boveda(datos.almacen.clave_maestra),
        datos.almacen.rclone_config,
        Path(carpeta.name) / "rclone.conf",
    )
    cuentas = cuentas_rclone(datos.almacen, configuracion.ruta, configuracion.guardar_si_cambio)
    reloj = RelojSistema()
    canal = CanalTelegram(datos.token, cliente)
    bandeja = BandejaPostgres(url, datos.almacen.copias)
    repositorio = RepositorioPostgres(url)
    almacen = Almacen(
        cuentas,
        CifradorAesGcm(datos.almacen.clave_maestra),
        repositorio,
        datos.almacen.copias,
    )
    directorio = DirectorioPostgres(url)
    administracion = AdministracionPostgres(url)
    mantenimiento = TrabajadorDeMantenimiento(
        Mantenimiento(MantenimientoPostgres(url), cuentas, reloj, almacen, repositorio), reloj
    )
    pantallas = Pantallas(
        directorio,
        CatalogoPostgres(url),
        almacen,
        cuentas,
        repositorio,
        canal,
        reloj,
        datos.almacen.copias,
        espacios=EspaciosPostgres(url),
        despertar=mantenimiento.despertar,
        control=Control(
            SegundoPasoPostgres(url, datos.almacen.clave_maestra),
            SesionesPostgres(url),
            canal,
            reloj,
            datos.almacen.clave_maestra,
            administracion,
            cuentas,
        ),
    )
    recepcion = Recepcion(directorio, bandeja, canal, reloj, datos.admin, pantallas, administracion)
    trabajador = Trabajador(bandeja, almacen, canal, reloj)
    secreto = secreto_de_webhook(datos.token)
    toques: set[asyncio.Task[bool]] = set()

    def al_terminar(tarea: asyncio.Task[bool]) -> None:
        toques.discard(tarea)
        if not tarea.cancelled() and (error := tarea.exception()):
            registro.error("toque_fallido", exc_info=error)

    async def atender(actualizacion: object) -> None:
        mensaje = traducir(actualizacion)
        if mensaje is None:
            return
        if mensaje.toque:
            # Recuperar un archivo tarda; si Telegram espera, repite el toque.
            tarea = asyncio.create_task(recepcion.atender(mensaje))
            toques.add(tarea)
            tarea.add_done_callback(al_terminar)
        elif await recepcion.atender(mensaje):
            trabajador.despertar()

    @asynccontextmanager
    async def ciclo_de_vida(_: Starlette) -> AsyncIterator[None]:
        try:
            await configuracion.preparar()
        except Exception:
            registro.exception("credenciales_fallidas")
            raise ArranqueFallido("no se pudo preparar el almacén") from None
        tarea = asyncio.create_task(trabajador.ejecutar())
        depuradora = asyncio.create_task(mantenimiento.ejecutar())
        if datos.url_publica:
            try:
                await canal.registrar_webhook(f"{datos.url_publica}/telegram", secreto)
                await canal.presentarse(datos.admin)
            except ErrorDeCanal:
                registro.warning("webhook_sin_registrar", exc_info=True)
        try:
            yield
        finally:
            for pendiente in (tarea, depuradora, *toques):
                pendiente.cancel()
                with suppress(asyncio.CancelledError):
                    await pendiente
            await canal.cerrar()
            carpeta.cleanup()

    return crear_app(comprobar_base, telegram=(secreto, atender), ciclo_de_vida=ciclo_de_vida)
