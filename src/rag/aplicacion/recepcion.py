"""Quién entra, qué se registra y a quién se le pasa cada cosa (C07)."""

import logging
from dataclasses import replace

from rag.aplicacion.pantallas import Pantallas
from rag.dominio.cuota import Rechazo, gb
from rag.dominio.espacios import huella_de_codigo
from rag.dominio.formato import esc
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.puertos.administracion import Administracion
from rag.puertos.bandeja import Admision, BandejaDeEntrada
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.directorio import Directorio
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)


def _codigo(texto: str) -> str | None:
    partes = texto.split()
    return partes[1] if len(partes) == 2 and partes[0] == "/start" else None


def _aviso(rechazo: Rechazo, admision: Admision) -> str:
    nombre = rechazo.adjunto.nombre
    if rechazo.motivo == "video":
        return "El video no se admite; no lo guardé."
    if rechazo.motivo == "tamano":
        return f"{esc(nombre)} pasa de {admision.maximo // (1024 * 1024)} MB; no lo recibí."
    if rechazo.motivo == "tipo":
        return f"{esc(nombre)}: ese tipo de archivo no está permitido en este espacio."
    return f"{esc(nombre)}: no cabe. Usado {gb(admision.ocupado)} de {gb(admision.tamano)}."


class Recepcion:
    def __init__(
        self,
        directorio: Directorio,
        bandeja: BandejaDeEntrada,
        canal: Canal,
        reloj: Reloj,
        admin: str,
        pantallas: Pantallas,
        administracion: Administracion,
    ) -> None:
        self._directorio = directorio
        self._bandeja = bandeja
        self._canal = canal
        self._reloj = reloj
        self._admin = admin
        self._pantallas = pantallas
        self._administracion = administracion

    async def atender(self, mensaje: Mensaje) -> bool:
        """True si quedó alguna tarea para el trabajador."""
        if not mensaje.privado:
            return False
        # Una respuesta perdida no debe hacer que el canal reenvíe lo ya registrado.
        try:
            if mensaje.toque:
                await self._toque(mensaje)
                return False
            return await self._mensaje(mensaje)
        except ErrorDeCanal:
            registro.warning("respuesta_fallida", exc_info=True)
            return False

    async def _toque(self, mensaje: Mensaje) -> None:
        # Cada toque vuelve a comprobar quién es: quitar a alguien corta sus botones viejos.
        persona = await self._directorio.persona(mensaje.canal, mensaje.remitente)
        if persona is None:
            return
        await self._canal.atender_toque(mensaje.toque)
        await self._pantallas.toque(self._con_rol_de_sistema(persona, mensaje), mensaje)

    def _con_rol_de_sistema(self, persona: Persona, mensaje: Mensaje) -> Persona:
        """La administración del sistema es quien la configuración nombra, no quien lo diga."""
        return replace(persona, sistema=mensaje.remitente == self._admin)

    async def _mensaje(self, mensaje: Mensaje) -> bool:
        persona = await self._directorio.persona(mensaje.canal, mensaje.remitente)
        if persona is None:
            if mensaje.remitente != self._admin:
                await self._desconocido(mensaje)
                return False
            persona = await self._directorio.crear_administrador(
                mensaje.canal, mensaje.remitente, mensaje.nombre
            )
        persona = self._con_rol_de_sistema(persona, mensaje)
        guardable, adjuntos = mensaje, mensaje.adjuntos
        if mensaje.texto and await self._pantallas.esperando_codigo(persona):
            guardable = replace(mensaje, texto="")  # un código nunca se guarda (RNF-49)
        elif await self._pantallas.sobre_un_archivo(persona, mensaje):
            guardable = replace(mensaje, texto="")  # queda junto al archivo
        elif (nota := await self._pantallas.nota(persona, mensaje)) is not None:
            guardable, adjuntos = replace(mensaje, texto=""), (nota,)  # su texto va cifrado
        if adjuntos:
            await self._canal.escribiendo(mensaje.conversacion)
        admision = await self._bandeja.registrar(persona, guardable, adjuntos)
        if not admision.nuevo:
            return False
        try:
            etiqueta = await self._pantallas.etiqueta(persona) if admision.rechazos else ""
            for rechazo in admision.rechazos:
                await self._canal.enviar(mensaje.conversacion, etiqueta + _aviso(rechazo, admision))
            if not adjuntos and mensaje.texto:
                await self._pantallas.texto(persona, mensaje)
        except ErrorDeCanal:
            registro.warning("respuesta_fallida", exc_info=True)
        return bool(admision.admitidos)

    async def _desconocido(self, mensaje: Mensaje) -> None:
        """A un desconocido solo se le contesta si trae un código (RQF-38)."""
        ahora = self._reloj.ahora()
        await self._directorio.anotar_desconocido(mensaje.canal, mensaje.remitente, ahora)
        codigo = _codigo(mensaje.texto)
        if codigo is None or await self._directorio.bloqueado(
            mensaje.canal, mensaje.remitente, ahora
        ):
            return
        persona = await self._administracion.canjear_persona(
            mensaje.canal, mensaje.remitente, mensaje.nombre, huella_de_codigo(codigo), ahora
        )
        if persona is None:
            bloqueado = await self._directorio.anotar_fallo(mensaje.canal, mensaje.remitente, ahora)
            await self._canal.enviar(mensaje.conversacion, "Invitación no válida o vencida.")
            if bloqueado:  # C08 §5
                await self._canal.enviar(
                    self._admin,
                    f"⚠️ El número {mensaje.remitente} falló 5 invitaciones y quedó bloqueado "
                    "24 horas.",
                )
            return
        await self._bandeja.registrar(persona, mensaje, ())
        await self._pantallas.bienvenida(persona, mensaje)
        # En un chat privado, la conversación de la administración es su identificador.
        try:
            await self._canal.enviar(
                self._admin,
                f"{esc(mensaje.nombre)} ({mensaje.remitente}) usó una invitación de persona nueva.",
            )
        except ErrorDeCanal:  # el aviso nunca bloquea la entrada
            registro.warning("aviso_de_ingreso_fallido", exc_info=True)
