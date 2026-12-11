"""Quién entra, qué se registra y a quién se le pasa cada cosa (C07)."""

import logging

from rag.aplicacion.pantallas import Pantallas, huella_de_codigo
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.puertos.bandeja import BandejaDeEntrada
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.directorio import Directorio
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

MAXIMO_BYTES = 20 * 1024 * 1024  # lo que deja descargar el servicio público del canal


def _codigo(texto: str) -> str | None:
    partes = texto.split()
    return partes[1] if len(partes) == 2 and partes[0] == "/start" else None


def _revisar(adjuntos: tuple[Adjunto, ...]) -> tuple[tuple[Adjunto, ...], list[str]]:
    admitidos, avisos = [], []
    for adjunto in adjuntos:
        if adjunto.tipo == "video":
            avisos.append("El video no se admite; no lo guardé.")
        elif adjunto.tamano > MAXIMO_BYTES:
            avisos.append(f"{adjunto.nombre} pasa de 20 MB; no lo pude recibir.")
        else:
            admitidos.append(adjunto)
    return tuple(admitidos), avisos


class Recepcion:
    def __init__(
        self,
        directorio: Directorio,
        bandeja: BandejaDeEntrada,
        canal: Canal,
        reloj: Reloj,
        admin: str,
        pantallas: Pantallas,
    ) -> None:
        self._directorio = directorio
        self._bandeja = bandeja
        self._canal = canal
        self._reloj = reloj
        self._admin = admin
        self._pantallas = pantallas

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
        await self._pantallas.toque(persona, mensaje)

    async def _mensaje(self, mensaje: Mensaje) -> bool:
        persona = await self._directorio.persona(mensaje.canal, mensaje.remitente)
        if persona is None:
            if mensaje.remitente != self._admin:
                await self._desconocido(mensaje)
                return False
            persona = await self._directorio.crear_administrador(
                mensaje.canal, mensaje.remitente, mensaje.nombre
            )
        admitidos, avisos = _revisar(mensaje.adjuntos)
        if not await self._bandeja.registrar(persona, mensaje, admitidos):
            return False
        try:
            for aviso in avisos:
                await self._canal.enviar(mensaje.conversacion, aviso)
            if not mensaje.adjuntos and mensaje.texto:
                await self._pantallas.texto(persona, mensaje)
        except ErrorDeCanal:
            registro.warning("respuesta_fallida", exc_info=True)
        return bool(admitidos)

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
        await self._canal.enviar(self._admin, f"{mensaje.nombre} ({mensaje.remitente}) se unió.")
