"""Arma la aplicación: el único sitio que conoce todos los adaptadores."""

import asyncio
import hmac
import logging
import os
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from starlette.applications import Starlette
from starlette.routing import Route

from rag.adaptadores.autorizacion import AutorizadorWeb
from rag.adaptadores.cifrado import Boveda, CifradorAesGcm
from rag.adaptadores.cuenta_telegram import CuentaTelegram
from rag.adaptadores.cuentas_conectadas import CuentasConectadas
from rag.adaptadores.documentos import Word
from rag.adaptadores.extraccion import abrir_zip, extraer_texto, trocear_pdf
from rag.adaptadores.gemini import IAGemini
from rag.adaptadores.mcp import ServidorMCP
from rag.adaptadores.oauth import OAuth
from rag.adaptadores.pagina_de_cuentas import PaginaDeCuentas
from rag.adaptadores.permiso_rclone import PermisoDeRclone
from rag.adaptadores.postgres.acceso_externo import AccesoExternoPostgres
from rag.adaptadores.postgres.administracion import AdministracionPostgres
from rag.adaptadores.postgres.analisis import AnalisisPostgres
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import base_disponible
from rag.adaptadores.postgres.correccion import CorreccionesPostgres
from rag.adaptadores.postgres.credenciales import ConfiguracionDeCuentas
from rag.adaptadores.postgres.depuracion import DepuracionesPostgres
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.adaptadores.postgres.exportacion import ExportacionPostgres
from rag.adaptadores.postgres.gasto import GastoPostgres, fijar_tope_de_ia
from rag.adaptadores.postgres.informes import InformesPostgres
from rag.adaptadores.postgres.mantenimiento import MantenimientoPostgres
from rag.adaptadores.postgres.objetos_telegram import ObjetosTelegramPostgres
from rag.adaptadores.postgres.operacion import InstantaneasPostgres, VerificacionesPostgres
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres
from rag.adaptadores.postgres.papelera import PapeleraPostgres
from rag.adaptadores.postgres.pin import PinesPostgres
from rag.adaptadores.postgres.preguntas import PreguntasPostgres
from rag.adaptadores.postgres.respaldo import exportar_con_marca
from rag.adaptadores.postgres.retiro import RetiroPostgres
from rag.adaptadores.postgres.segundo_paso import SegundoPasoPostgres
from rag.adaptadores.postgres.sesiones import SesionesPostgres
from rag.adaptadores.postgres.significado import SignificadoPostgres
from rag.adaptadores.postgres.sistema import al_conectar_nube
from rag.adaptadores.postgres.sugerencias import SugerenciasPostgres
from rag.adaptadores.postgres.temas import TemasPostgres
from rag.adaptadores.rclone import CuentaRclone
from rag.adaptadores.reloj import RelojSistema
from rag.adaptadores.telegram import (
    CanalTelegram,
    publicacion_de_canal,
    secreto_de_webhook,
    traducir,
)
from rag.adaptadores.telegram_grande import TelegramGrande
from rag.adaptadores.web import crear_app
from rag.aplicacion.acceso_externo import AccesoExterno
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.analisis import Analizador
from rag.aplicacion.conexion_de_cuentas import ConexionDeCuentas
from rag.aplicacion.control import Control
from rag.aplicacion.informador import Informador
from rag.aplicacion.interprete import Interprete
from rag.aplicacion.mantenimiento import Mantenimiento
from rag.aplicacion.operacion import Instantaneas, Integridad
from rag.aplicacion.organizacion import Organizador
from rag.aplicacion.pantallas import Pantallas
from rag.aplicacion.pantallas_correccion import PantallasDeCorreccion
from rag.aplicacion.plantillas import Plantillas
from rag.aplicacion.presupuesto import IAContada, Presupuesto
from rag.aplicacion.recepcion import Recepcion
from rag.aplicacion.redactor import Redactor
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.aplicacion.significado import Significado
from rag.aplicacion.sugerencias import Proponedor
from rag.config.ajustes import Ajustes, AjustesAlmacen, AjustesRecepcion
from rag.dominio.mensaje import Mensaje
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.cuenta import CuentaDeAlmacen
from rag.puertos.ia import IA
from rag.puertos.reloj import Reloj
from rag.respaldo import USO
from rag.trabajadores.cola import TrabajadorDeCola
from rag.trabajadores.conservacion import Trabajador
from rag.trabajadores.mantenimiento import TrabajadorDeMantenimiento
from rag.trabajadores.operacion import TrabajadorDeOperacion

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
) -> AsyncIterator[list[CuentaDeAlmacen]]:
    """Con la configuración que usa el servicio; si nunca se activó, con la del equipo."""
    with tempfile.TemporaryDirectory(prefix="rag-") as carpeta:
        configuracion = ConfiguracionDeCuentas(
            database_url,
            Boveda(almacen.clave_maestra),
            almacen.rclone_config,
            Path(carpeta) / "rclone.conf",
        )
        if await configuracion.abrir_vigente():
            cuentas: list[CuentaDeAlmacen] = [
                *cuentas_rclone(almacen, configuracion.ruta, configuracion.guardar_si_cambio)
            ]
            await CuentasConectadas(
                database_url,
                Boveda(almacen.clave_maestra),
                almacen.rclone,
                configuracion.ruta,
                cuentas,
                configuracion.guardar_si_cambio,
            ).cargar()
            yield cuentas
        else:
            semilla = almacen.rclone_config  # sin ella no hay cuentas de RAG_CUENTAS
            yield [*cuentas_rclone(almacen, semilla)] if semilla else []


@dataclass(frozen=True)
class _Lectura:
    """Lo que el análisis suma a la aplicación; vacío mientras no haya clave de IA."""

    despertar: Callable[[], None] | None = None
    tareas: tuple[Callable[[], Coroutine[Any, Any, None]], ...] = ()
    cierres: tuple[Callable[[], Awaitable[None]], ...] = ()
    organizar: IA | None = None  # también entiende las correcciones
    significado: Significado | None = None
    informes: InformesPostgres | None = None
    presupuesto: Presupuesto | None = None


def _analisis(
    datos: AjustesRecepcion,
    url: str,
    cliente: httpx.AsyncClient | None,
    almacen: Almacen,
    repositorio: RepositorioPostgres,
    cuentas: Sequence[CuentaDeAlmacen],
    canal: Canal,
    reloj: Reloj,
    organizacion: OrganizacionPostgres,
) -> _Lectura:
    """Sin clave no se analiza nada: lo recibido queda en cola hasta que la haya."""
    if datos.ia is None:
        return _Lectura()
    presupuesto = _presupuesto(datos, url, canal, reloj)
    ia = IAGemini(datos.ia.clave, cliente)
    analizador = Analizador(
        AnalisisPostgres(url),
        almacen,
        repositorio,
        cuentas,
        IAContada(ia, presupuesto, detiene=True),
        canal,
        reloj,
        extraer_texto,
        abrir_zip,
        datos.ia.modelo,
        datos.ia.verificador,
        trocear_pdf,
    )
    propia = IAGemini(datos.ia.organizar, cliente)
    de_fondo = IAContada(propia, presupuesto, detiene=True)
    consultas = IAContada(propia, presupuesto, detiene=False)
    organizador = Organizador(
        organizacion,
        de_fondo,
        canal,
        reloj,
        datos.ia.modelo,
        PreguntasPostgres(url),
        CorreccionesPostgres(url),
    )
    significado = Significado(SignificadoPostgres(url), de_fondo, reloj, consultas)
    tope = presupuesto.agotado
    indexa = TrabajadorDeCola(significado, reloj, "significado", frenada=tope)
    # Solo se indexa lo ya organizado: al acabar de organizar, se indexa.
    organiza = TrabajadorDeCola(organizador, reloj, "organizacion", indexa.despertar, tope)
    # Lo que se entiende puede completar un contexto: al acabar, se mira si ya se organiza.
    entiende = TrabajadorDeCola(analizador, reloj, "analisis", organiza.despertar, tope)

    informes = InformesPostgres(url)
    plantillas = Plantillas(CatalogoPostgres(url), AccesoExternoPostgres(url).fuentes)
    informa = TrabajadorDeCola(
        Informador(informes, de_fondo, Word(), almacen, canal, reloj, datos.ia.modelo, plantillas),
        reloj,
        "informes",
        frenada=tope,
    )

    def despertar() -> None:
        informa.despertar()
        entiende.despertar()
        organiza.despertar()
        indexa.despertar()

    return _Lectura(
        despertar,
        (entiende.ejecutar, organiza.ejecutar, indexa.ejecutar, informa.ejecutar),
        (ia.cerrar, propia.cerrar),
        consultas,
        significado,
        informes,
        presupuesto,
    )


def _presupuesto(datos: AjustesRecepcion, url: str, canal: Canal, reloj: Reloj) -> Presupuesto:
    """El tope de IA es de todo el sistema y avisa a su administración."""
    assert datos.ia is not None  # noqa: S101 - quien llama ya lo comprobó

    avisar = _aviso_a_la_administracion(canal, datos.admin)
    return Presupuesto(GastoPostgres(url), reloj, datos.ia.tope_usd, avisar)


def _aviso_a_la_administracion(canal: Canal, admin: str) -> Callable[[str], Awaitable[None]]:
    async def avisar(texto: str) -> None:
        await canal.enviar(admin, texto)

    return avisar


def _operacion(
    url: str,
    clave_maestra: bytes,
    cuentas: Sequence[CuentaDeAlmacen],
    almacen: Almacen,
    repositorio: RepositorioPostgres,
    reloj: Reloj,
    avisar: Callable[[str], Awaitable[None]],
) -> TrabajadorDeOperacion:
    """La instantánea se sella como el respaldo en disco: se restaura con el mismo comando."""
    instantaneas = Instantaneas(
        InstantaneasPostgres(url),
        cuentas,
        lambda: exportar_con_marca(url),
        Boveda(clave_maestra, USO).sellar,
        reloj,
    )
    integridad = Integridad(
        VerificacionesPostgres(url), almacen, repositorio, cuentas, reloj, avisar
    )
    return TrabajadorDeOperacion(instantaneas, integridad, reloj)


def _cierre_de_envio(
    organizacion: OrganizacionPostgres, lectura: _Lectura
) -> Callable[[UUID, str], Awaitable[None]]:
    """Al terminar de guardar no se espera a la inactividad para organizar."""

    async def cerrar(espacio_id: UUID, conversacion: str) -> None:
        await organizacion.terminar_envio(espacio_id, conversacion)
        if lectura.despertar:
            lectura.despertar()

    return cerrar


def _puertas_externas(
    url_publica: str | None,
    pantallas: Pantallas,
    acceso: AccesoExterno,
    accesos: AccesoExternoPostgres,
    url: str,
    canal: CanalTelegram,
) -> list[Route]:
    """MCP y OAuth para los chats; sin dirección pública no hay a dónde conectarse."""
    if url_publica is None or pantallas.lectura is None:
        return []
    proponedor = Proponedor(
        SugerenciasPostgres(url), pantallas.lectura, CatalogoPostgres(url), canal.enviar
    )
    redactor = Redactor(
        pantallas.lectura,
        acceso,
        Word(),
        SugerenciasPostgres(url).conversacion,
        canal.enviar_archivo,
        RelojSistema(),
        url_publica,
    )
    mcp = ServidorMCP(pantallas.lectura, acceso, accesos.anotar, url_publica, proponedor, redactor)
    return [*mcp.rutas(), *OAuth(acceso, url_publica).rutas()]


def _despertar_pendientes(
    mantenimiento: Callable[[], None], lectura: _Lectura
) -> Callable[[], None]:
    """Lo que piden las pantallas puede ser del mantenimiento o de una cola de IA (informes)."""

    def despertar() -> None:
        mantenimiento()
        if lectura.despertar:
            lectura.despertar()

    return despertar


async def _preparar(
    configuracion: ConfiguracionDeCuentas, datos: AjustesRecepcion, url: str
) -> None:
    await configuracion.preparar()
    if datos.ia:
        await fijar_tope_de_ia(url, round(datos.ia.tope_usd * 10**6))


def _al_conectar(
    conexion: ConexionDeCuentas | None, url: str, copias: int, *despertar: Callable[[], None]
) -> None:
    """Al conectar una nube se despierta lo que la esperaba (ADR-052)."""

    async def al_conectar() -> None:
        await al_conectar_nube(url, copias)
        for uno in despertar:
            uno()

    if conexion:
        conexion.al_conectar = al_conectar


def _canal_de_telegram(datos: AjustesRecepcion, cliente: httpx.AsyncClient | None) -> CanalTelegram:
    api = datos.api_de_telegram
    grandes = TelegramGrande(datos.token, *api) if api else None
    return CanalTelegram(datos.token, cliente, grandes)


async def _del_enlace(
    conexion: ConexionDeCuentas | None,
    canal: CanalTelegram,
    admin: str,
    actualizacion: object,
    mensaje: Mensaje | None,
) -> bool:
    """Lo que es para enlazar el canal no llega a la conversación (ADR-050)."""
    if mensaje is None:  # quizá es el código publicado en un canal
        await _enlazar_canal(conexion, canal, actualizacion)
        return True
    texto = mensaje.texto or ""
    if conexion is None or mensaje.remitente != admin or not conexion.es_codigo(texto):
        return False
    await canal.enviar(
        mensaje.conversacion, "Ese código va publicado en el canal, no aquí en el chat."
    )
    return True


async def _enlazar_canal(
    conexion: ConexionDeCuentas | None, canal: CanalTelegram, actualizacion: object
) -> None:
    """El código publicado en un canal lo enlaza; después se borra esa publicación."""
    publicada = publicacion_de_canal(actualizacion)
    if conexion is None or publicada is None:
        return
    chat, numero, texto, publico = publicada
    if await conexion.canal_recibido(chat, texto, publico):
        with suppress(ErrorDeCanal):
            await canal.borrar(chat, numero)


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
    cuentas: list[CuentaDeAlmacen] = [
        *cuentas_rclone(datos.almacen, configuracion.ruta, configuracion.guardar_si_cambio)
    ]
    reloj = RelojSistema()
    canal = _canal_de_telegram(datos, cliente)
    conectadas = CuentasConectadas(
        url,
        Boveda(datos.almacen.clave_maestra),
        datos.almacen.rclone,
        configuracion.ruta,
        cuentas,
        configuracion.guardar_si_cambio,
        telegram=lambda nombre, chat: CuentaTelegram(
            nombre, chat, canal, ObjetosTelegramPostgres(url)
        ),
        muestra=RetiroPostgres(url).muestra,
    )
    conexion = (
        ConexionDeCuentas(
            conectadas,
            cuentas,
            reloj,
            datos.url_publica,
            _aviso_a_la_administracion(canal, datos.admin),
            AutorizadorWeb(),
            PermisoDeRclone(
                [
                    str(datos.almacen.rclone),
                    "authorize",
                    "box",
                    "--auth-no-open-browser",
                    "--config",
                    "",
                ]
            ),
        )
        if datos.url_publica
        else None
    )
    ventana = timedelta(minutes=datos.contexto_minutos)
    bandeja = BandejaPostgres(url, datos.almacen.copias, ventana, canal.maximo_de_entrada)
    organizacion = OrganizacionPostgres(url, ventana)
    repositorio = RepositorioPostgres(url)
    almacen = Almacen(
        cuentas,
        CifradorAesGcm(datos.almacen.clave_maestra),
        repositorio,
        datos.almacen.copias,
    )
    directorio = DirectorioPostgres(url)
    administracion = AdministracionPostgres(url)
    retiro = RetiroDeCuentas(
        cuentas,
        almacen,
        RetiroPostgres(url),
        conectadas,
        _aviso_a_la_administracion(canal, datos.admin),
    )
    mantenimiento = TrabajadorDeMantenimiento(
        Mantenimiento(
            MantenimientoPostgres(url),
            cuentas,
            reloj,
            almacen,
            repositorio,
            PapeleraPostgres(url),
        ),
        reloj,
        retiro,
    )
    retiro.al_pedir = mantenimiento.despertar
    lectura = _analisis(
        datos, url, cliente, almacen, repositorio, cuentas, canal, reloj, organizacion
    )
    avisar = _aviso_a_la_administracion(canal, datos.admin)
    operacion = _operacion(
        url, datos.almacen.clave_maestra, cuentas, almacen, repositorio, reloj, avisar
    )

    accesos_en_base = AccesoExternoPostgres(url)
    acceso_externo = AccesoExterno(
        accesos_en_base, reloj, hmac.new(datos.token.encode(), b"rag-externo", "sha256").digest()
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
        despertar=_despertar_pendientes(mantenimiento.despertar, lectura),
        analiza=datos.ia is not None,
        preguntas=PreguntasPostgres(url),
        correcciones=PantallasDeCorreccion(
            CorreccionesPostgres(url),
            PreguntasPostgres(url),
            canal,
            lectura.organizar,
            datos.ia.modelo if datos.ia else "",
        ),
        al_cerrar_envio=_cierre_de_envio(organizacion, lectura),
        significado=lectura.significado,
        informes=lectura.informes,
        documentos=Word(),
        presupuesto=lectura.presupuesto,
        depuraciones=DepuracionesPostgres(url),
        exportacion=ExportacionPostgres(url),
        pines=PinesPostgres(url),
        papelera=PapeleraPostgres(url),
        temas=TemasPostgres(url),
        sugerencias=(SugerenciasPostgres(url), CorreccionesPostgres(url)),
        bandeja=bandeja,
        accesos=acceso_externo,
        lectura_externa=accesos_en_base,
        url_publica=datos.url_publica,
        interprete=(
            Interprete(organizacion, lectura.organizar, datos.ia.modelo)
            if datos.ia and lectura.organizar
            else None
        ),
        control=Control(
            SegundoPasoPostgres(url, datos.almacen.clave_maestra),
            SesionesPostgres(url),
            canal,
            reloj,
            datos.almacen.clave_maestra,
            administracion,
            cuentas,
            pines=PinesPostgres(url),
            conexion=conexion,
            usado=repositorio.usado,
            retiro=retiro,
        ),
    )
    recepcion = Recepcion(directorio, bandeja, canal, reloj, datos.admin, pantallas, administracion)
    trabajador = Trabajador(bandeja, almacen, canal, reloj, lectura.despertar)
    pantallas.al_recibir = trabajador.despertar  # mover deja algo nuevo que guardar
    _al_conectar(conexion, url, datos.almacen.copias, trabajador.despertar, mantenimiento.despertar)
    secreto = secreto_de_webhook(datos.token)
    toques: set[asyncio.Task[bool]] = set()

    def al_terminar(tarea: asyncio.Task[bool]) -> None:
        toques.discard(tarea)
        if not tarea.cancelled() and (error := tarea.exception()):
            registro.error("toque_fallido", exc_info=error)

    async def atender(actualizacion: object) -> None:
        mensaje = traducir(actualizacion)
        if await _del_enlace(conexion, canal, datos.admin, actualizacion, mensaje):
            return
        assert mensaje is not None  # noqa: S101 - sin mensaje ya se atendió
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
            await _preparar(configuracion, datos, url)
            await conectadas.cargar()
        except Exception:
            registro.exception("credenciales_fallidas")
            raise ArranqueFallido("no se pudo preparar el almacén") from None
        propias = (trabajador.ejecutar, mantenimiento.ejecutar, operacion.ejecutar, *lectura.tareas)
        tareas = [asyncio.create_task(ejecutar()) for ejecutar in propias]
        if datos.url_publica:
            try:
                await canal.registrar_webhook(f"{datos.url_publica}/telegram", secreto)
                await canal.presentarse(datos.admin)
            except ErrorDeCanal:
                registro.warning("webhook_sin_registrar", exc_info=True)
        try:
            yield
        finally:
            for pendiente in (*tareas, *toques):
                pendiente.cancel()
                with suppress(asyncio.CancelledError):
                    await pendiente
            for cerrar in (canal.cerrar, *lectura.cierres):
                await cerrar()
            carpeta.cleanup()

    externas = _puertas_externas(
        datos.url_publica, pantallas, acceso_externo, accesos_en_base, url, canal
    )
    return crear_app(
        comprobar_base,
        telegram=(secreto, atender),
        ciclo_de_vida=ciclo_de_vida,
        externas=[*externas, *(PaginaDeCuentas(conexion).rutas() if conexion else [])],
    )
