"""Qué hacer con cada mensaje: quién entra, qué se registra y qué se responde (C07)."""

import hashlib
import logging
import secrets
from datetime import timedelta

from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.bandeja import BandejaDeEntrada
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.directorio import Directorio
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

MAXIMO_BYTES = 20 * 1024 * 1024  # lo que deja descargar el servicio público del canal
VIGENCIA_INVITACION = timedelta(hours=24)

SOLO_ADMINISTRADOR = "Esa orden es del administrador."
ORDENES = "Envíame fotos, documentos o audios. Administración: /invitar, /usuarios, /revocar ID, "
ORDENES += "/sensible y /sensible no."


def huella_de_codigo(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


def _codigo(texto: str) -> str | None:
    partes = texto.split()
    return partes[1] if len(partes) == 2 and partes[0] == "/start" else None


def _bienvenida(persona: Persona) -> str:
    saludo = "Hola. Guardo tus fotos, documentos y audios, cifrados y en dos nubes. "
    saludo += "Envía como archivo las fotos importantes para no perder calidad."
    if persona.proposito is None and persona.rol == ADMINISTRADOR:
        saludo += "\n\nAntes de empezar: ¿para qué es este espacio?"
    return saludo


class Recepcion:
    def __init__(
        self,
        directorio: Directorio,
        bandeja: BandejaDeEntrada,
        canal: Canal,
        reloj: Reloj,
        admin: str,
    ) -> None:
        self._directorio = directorio
        self._bandeja = bandeja
        self._canal = canal
        self._reloj = reloj
        self._admin = admin

    async def atender(self, mensaje: Mensaje) -> bool:
        """True si quedó alguna tarea para el trabajador."""
        if not mensaje.privado:
            return False
        persona = await self._directorio.persona(mensaje.canal, mensaje.remitente)
        if persona is None:
            if mensaje.remitente != self._admin:
                await self._desconocido(mensaje)
                return False
            persona = await self._directorio.crear_administrador(
                mensaje.canal, mensaje.remitente, mensaje.nombre
            )
        admitidos, avisos = self._revisar(mensaje.adjuntos)
        if not await self._bandeja.registrar(persona, mensaje, admitidos):
            return False
        for aviso in avisos:
            await self._responder(mensaje.conversacion, aviso)
        if not mensaje.adjuntos and mensaje.texto:
            await self._responder(mensaje.conversacion, await self._texto(persona, mensaje))
        return bool(admitidos)

    def _revisar(self, adjuntos: tuple[Adjunto, ...]) -> tuple[tuple[Adjunto, ...], list[str]]:
        admitidos, avisos = [], []
        for adjunto in adjuntos:
            if adjunto.tipo == "video":
                avisos.append("El video no se admite; no lo guardé.")
            elif adjunto.tamano > MAXIMO_BYTES:
                avisos.append(f"{adjunto.nombre} pasa de 20 MB; no lo pude recibir.")
            else:
                admitidos.append(adjunto)
        return tuple(admitidos), avisos

    async def _desconocido(self, mensaje: Mensaje) -> None:
        """A un desconocido solo se le contesta si trae un código (RQF-38)."""
        ahora = self._reloj.ahora()
        await self._directorio.anotar_desconocido(mensaje.canal, mensaje.remitente, ahora)
        codigo = _codigo(mensaje.texto)
        if codigo is None or await self._directorio.bloqueado(
            mensaje.canal, mensaje.remitente, ahora
        ):
            return
        persona = await self._directorio.canjear(
            mensaje.canal, mensaje.remitente, mensaje.nombre, huella_de_codigo(codigo), ahora
        )
        if persona is None:
            await self._directorio.anotar_fallo(mensaje.canal, mensaje.remitente, ahora)
            await self._responder(mensaje.conversacion, "Código no válido.")
            return
        await self._bandeja.registrar(persona, mensaje, ())
        await self._responder(mensaje.conversacion, _bienvenida(persona))
        # En un chat privado, la conversación del administrador es su identificador.
        await self._responder(self._admin, f"{mensaje.nombre} ({mensaje.remitente}) se unió.")

    async def _texto(self, persona: Persona, mensaje: Mensaje) -> str:
        orden, _, resto = mensaje.texto.strip().partition(" ")
        if orden == "/start":
            return _bienvenida(persona)
        if orden.startswith("/"):
            if orden not in ("/invitar", "/revocar", "/usuarios", "/sensible"):
                return ORDENES
            if persona.rol != ADMINISTRADOR:
                return SOLO_ADMINISTRADOR
            return await self._orden(persona, mensaje.canal, orden, resto.strip())
        if persona.proposito is None and persona.rol == ADMINISTRADOR:
            await self._directorio.guardar_proposito(persona, mensaje.texto.strip())
            return "Propósito guardado. Ya puedes enviarme archivos."
        return "Anoté tu mensaje. Todavía no respondo preguntas; por ahora recibo archivos."

    async def _orden(self, persona: Persona, canal: str, orden: str, resto: str) -> str:
        if orden == "/invitar":
            codigo = secrets.token_urlsafe(9)
            vence = self._reloj.ahora() + VIGENCIA_INVITACION
            await self._directorio.invitar(persona, huella_de_codigo(codigo), vence)
            return (
                f"Reenvía esto a quien invitas (un solo uso, vence en 24 horas):\n/start {codigo}"
            )
        if orden == "/revocar":
            if await self._directorio.revocar(persona, canal, resto):
                return "Listo: ya no atiendo a esa persona. Lo que envió se conserva."
            return "No encontré ese miembro. Usa /revocar con el número que muestra /usuarios."
        if orden == "/sensible":
            sensible = resto != "no"
            await self._directorio.marcar_sensible(persona, sensible)
            return f"Espacio marcado como {'sensible' if sensible else 'no sensible'}."
        lineas = []
        for m in await self._directorio.miembros(persona):
            actividad = f"{m.ultima_actividad:%Y-%m-%d}" if m.ultima_actividad else "sin envíos"
            lineas.append(f"{m.id_en_canal} · {m.nombre} · {m.rol} · {actividad}")
        return "\n".join(lineas)

    async def _responder(self, conversacion: str, texto: str) -> None:
        # Una respuesta perdida no debe hacer que el canal reenvíe lo ya registrado.
        try:
            await self._canal.enviar(conversacion, texto)
        except ErrorDeCanal:
            registro.warning("respuesta_fallida", exc_info=True)
