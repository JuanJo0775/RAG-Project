"""Adaptador de Telegram: traduce y transporta, sin reglas del núcleo (DK-01).

El token va en la URL de cada llamada: ningún error ni registro debe citar la URL (RNF-28).
"""

import asyncio
import hashlib
import hmac
import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from rag.adaptadores.telegram_grande import TelegramGrande
from rag.dominio.cuota import LIMITE_DEL_CANAL, LIMITE_GRANDE
from rag.dominio.mensaje import Adjunto, Filas, Mensaje, Menu
from rag.puertos.canal import ErrorDeCanal

# httpx anota cada pedido con su URL completa.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

API = "https://api.telegram.org"
MAXIMO_TEXTO = 4096
MAXIMO_DE_ENVIO = 50 * 1024 * 1024  # lo que el servicio de bots deja subir
GRANDE = "mtproto:"  # referencia de lo que getFile no entrega: chat y mensaje (ADR-053)

# campo de Telegram -> (tipo propio, nombre si no trae uno)
ARCHIVOS = {
    "video": ("video", "video_{}"),
    "video_note": ("video", "video_{}"),
    "animation": ("video", "video_{}"),
    "document": ("documento", "documento_{}"),
    "audio": ("audio", "audio_{}"),
    "voice": ("voz", "voz_{}.ogg"),
}


def secreto_de_webhook(token: str) -> str:
    """Telegram lo repite en cada entrega; sale del token para no configurar otra variable."""
    return hmac.new(token.encode(), b"rag-webhook", hashlib.sha256).hexdigest()


def _adjuntos(mensaje: dict[str, Any]) -> list[Adjunto]:
    numero = mensaje["message_id"]
    if fotos := mensaje.get("photo"):
        mayor = fotos[-1]
        nombre = f"foto_{numero}.jpg"
        return [Adjunto("foto", mayor["file_id"], nombre, mayor.get("file_size", 0), True)]
    for campo, (tipo, por_defecto) in ARCHIVOS.items():
        if dato := mensaje.get(campo):
            if str(dato.get("mime_type", "")).startswith("video/"):
                tipo = "video"
            nombre = dato.get("file_name") or por_defecto.format(numero)
            duracion = int(dato.get("duration") or 0)
            tamano = dato.get("file_size", 0)
            referencia = dato["file_id"]
            if tamano > LIMITE_DEL_CANAL:
                referencia = f"{GRANDE}{int(mensaje['chat']['id'])}:{numero}"
            return [Adjunto(tipo, referencia, nombre, tamano, duracion=duracion)]
    return []


def _citado(mensaje: dict[str, Any]) -> str:
    citado = mensaje.get("reply_to_message")
    return str(int(citado["message_id"])) if citado else ""


def traducir(actualizacion: object) -> Mensaje | None:
    """None si no es un mensaje nuevo ni un botón tocado que se pueda entender."""
    try:
        toque = actualizacion.get("callback_query")  # type: ignore[attr-defined]
        mensaje = toque["message"] if toque else actualizacion["message"]  # type: ignore[index]
        autor = toque["from"] if toque else mensaje["from"]
        nombre = " ".join(filter(None, (autor.get("first_name"), autor.get("last_name"))))
        return Mensaje(
            canal="telegram",
            conversacion=str(int(mensaje["chat"]["id"])),
            id=str(int(mensaje["message_id"])),
            remitente=str(int(autor["id"])),
            nombre=nombre,
            privado=mensaje["chat"]["type"] == "private",
            texto="" if toque else mensaje.get("text") or mensaje.get("caption") or "",
            fecha=datetime.fromtimestamp(mensaje["date"], UTC),
            adjuntos=() if toque else tuple(_adjuntos(mensaje)),
            toque=str(toque["id"]) if toque else "",
            dato=str(toque.get("data", "")) if toque else "",
            responde_a="" if toque else _citado(mensaje),
        )
    except KeyError, TypeError, ValueError, IndexError, AttributeError:
        return None


def _teclado(botones: Filas, menu: Menu) -> dict[str, object]:
    if botones:
        filas = [[{"text": b.texto, "callback_data": b.dato} for b in fila] for fila in botones]
        return {"reply_markup": {"inline_keyboard": filas}}
    if menu:
        teclas = [[{"text": texto} for texto in fila] for fila in menu]
        marcado = {"keyboard": teclas, "resize_keyboard": True, "is_persistent": True}
        return {"reply_markup": marcado}
    return {}


ORDENES = [
    ("guardar", "Guardar archivos y notas en un espacio"),
    ("archivos", "Ver y recuperar lo guardado"),
    ("estado", "Cuántos archivos hay"),
    ("espacio", "Tus espacios: cambiar, crear o compartir"),
    ("pendientes", "Preguntas sobre lo que guardaste"),
    ("deshacer", "Deshacer lo último que organicé"),
    ("ayuda", "Cómo usar el bot"),
    ("limpiar", "Limpiar el chat"),
]
ORDENES_ADMIN = [
    *ORDENES[:4],
    ("personas", "Compartir o quitar personas"),
    ("depurar", "Liberar espacio borrando originales"),
    ("exportar", "Llevarte los datos del espacio"),
    ("pin", "Proteger tu archivo con un PIN"),
    ("ajustes", "Propósito, privacidad y copias"),
    *ORDENES[4:],
    ("control", "Control: usuarios y nubes (con tu código)"),
]
DESCRIPCION = "Tu archivo en la nube: guardo cifradas tus fotos, documentos y audios, en espacios."


def publicacion_de_canal(actualizacion: object) -> tuple[str, str, str, bool] | None:
    """(chat, mensaje, texto, es público) de una publicación en un canal (ADR-050)."""
    try:
        publicada = actualizacion["channel_post"]  # type: ignore[index]
        chat = publicada["chat"]
        publico = bool(chat.get("username"))  # uno público no sirve de almacén
        texto = str(publicada.get("text", ""))
        return str(int(chat["id"])), str(int(publicada["message_id"])), texto, publico
    except KeyError, TypeError, ValueError, AttributeError:
        return None


class YaNoEsta(ErrorDeCanal):
    """El mensaje que se quería tocar ya no existe."""


class ErrorDeFormato(ErrorDeCanal):
    """Telegram no pudo leer las etiquetas del texto."""


class CanalTelegram:
    def __init__(
        self,
        token: str,
        cliente: httpx.AsyncClient | None = None,
        grandes: TelegramGrande | None = None,
    ) -> None:
        self._grandes = grandes
        self.maximo_de_entrada = LIMITE_GRANDE if grandes else LIMITE_DEL_CANAL
        self._token = token
        self._cliente = cliente or httpx.AsyncClient(timeout=60)
        self._usuario_del_bot = ""

    async def cerrar(self) -> None:
        await self._cliente.aclose()
        if self._grandes:
            await self._grandes.cerrar()

    async def _llamar(
        self,
        metodo: str,
        datos: dict[str, object],
        archivos: dict[str, tuple[str, bytes]] | None = None,
    ) -> Any:
        url = f"{API}/bot{self._token}/{metodo}"
        try:
            if archivos:
                respuesta = await self._cliente.post(url, data=datos, files=archivos)
            else:
                respuesta = await self._cliente.post(url, json=datos)
            if respuesta.status_code == 400 and "message is not modified" in respuesta.text:
                return None  # editar sin cambios no es un fallo
            if respuesta.status_code == 400 and "parse entities" in respuesta.text:
                raise ErrorDeFormato(metodo)
            if respuesta.status_code == 400 and "to delete not found" in respuesta.text:
                raise YaNoEsta(metodo)
            respuesta.raise_for_status()
            return respuesta.json()["result"]
        except ErrorDeFormato, YaNoEsta:
            raise
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            # El código dice si fue un límite (429) o un rechazo; la dirección, con el token, no.
            codigo = f" {error.response.status_code}" if hasattr(error, "response") else ""
            raise ErrorDeCanal(f"{metodo}: {type(error).__name__}{codigo}") from None

    async def enviar(
        self, conversacion: str, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> str:
        datos = {"chat_id": conversacion, "text": texto[:MAXIMO_TEXTO], **_teclado(botones, menu)}
        try:
            resultado = await self._llamar("sendMessage", {**datos, "parse_mode": "HTML"})
        except ErrorDeFormato:  # un texto con etiquetas rotas se ve como texto, no se pierde
            resultado = await self._llamar("sendMessage", datos)
        return str(resultado.get("message_id", "")) if isinstance(resultado, dict) else ""

    async def editar(
        self, conversacion: str, mensaje_id: str, texto: str, botones: Filas = ()
    ) -> None:
        datos: dict[str, object] = {
            "chat_id": conversacion,
            "message_id": mensaje_id,
            "text": texto[:MAXIMO_TEXTO],
            **_teclado(botones, ()),
        }
        try:
            await self._llamar("editMessageText", {**datos, "parse_mode": "HTML"})
        except ErrorDeFormato:
            await self._llamar("editMessageText", datos)

    async def escribiendo(self, conversacion: str) -> None:
        try:
            await self._llamar("sendChatAction", {"chat_id": conversacion, "action": "typing"})
        except ErrorDeCanal:
            logging.getLogger(__name__).info("accion_no_enviada", exc_info=True)

    async def enviar_archivo(
        self, conversacion: str, ruta: Path, nombre: str, pie: str, botones: Filas = ()
    ) -> str:
        if ruta.stat().st_size > MAXIMO_DE_ENVIO:
            if not self._grandes:
                raise ErrorDeCanal("demasiado grande para enviarlo")
            return await self._grandes.enviar(int(conversacion), ruta, nombre, pie, botones)
        contenido = await asyncio.to_thread(ruta.read_bytes)
        datos: dict[str, object] = {"chat_id": conversacion, "caption": pie}
        if botones:  # en un envío con archivo los botones viajan como texto JSON
            datos["reply_markup"] = json.dumps(_teclado(botones, ())["reply_markup"])
        # Como documento: vuelve tal cual se guardó, sin que el canal lo recomprima.
        resultado = await self._llamar("sendDocument", datos, {"document": (nombre, contenido)})
        return str(resultado.get("message_id", "")) if isinstance(resultado, dict) else ""

    async def borrar(self, conversacion: str, mensaje_id: str) -> None:
        await self._llamar(
            "deleteMessage", {"chat_id": conversacion, "message_id": int(mensaje_id)}
        )

    async def borrar_varios(self, conversacion: str, ids: Sequence[int]) -> None:
        await self._llamar("deleteMessages", {"chat_id": conversacion, "message_ids": list(ids)})

    async def atender_toque(self, toque: str) -> None:
        try:
            await self._llamar("answerCallbackQuery", {"callback_query_id": toque})
        except ErrorDeCanal:
            logging.getLogger(__name__).info("toque_vencido", exc_info=True)

    async def enlace_de_invitacion(self, codigo: str) -> str:
        if not self._usuario_del_bot:
            self._usuario_del_bot = str((await self._llamar("getMe", {}))["username"])
        return f"https://t.me/{self._usuario_del_bot}?start={codigo}"

    async def presentarse(self, admin: str) -> None:
        """Descripción del bot y menú de órdenes; la administración ve además las suyas."""
        await self._llamar("setMyDescription", {"description": DESCRIPCION})
        await self._llamar("setMyShortDescription", {"short_description": DESCRIPCION})
        for ordenes, alcance in (
            (ORDENES, {"type": "default"}),
            (ORDENES_ADMIN, {"type": "chat", "chat_id": admin}),
        ):
            lista = [{"command": c, "description": d} for c, d in ordenes]
            await self._llamar("setMyCommands", {"commands": lista, "scope": alcance})

    async def descargar(self, adjunto: Adjunto, destino: Path) -> None:
        if adjunto.referencia.startswith(GRANDE):
            if not self._grandes:
                raise ErrorDeCanal("descarga: falta la API de Telegram para archivos grandes")
            chat, mensaje = adjunto.referencia.removeprefix(GRANDE).split(":")
            await self._grandes.descargar(int(chat), int(mensaje), destino)
            return
        resultado = await self._llamar("getFile", {"file_id": adjunto.referencia})
        try:
            url = f"{API}/file/bot{self._token}/{resultado['file_path']}"
            respuesta = await self._cliente.get(url)  # el canal no entrega más de 20 MB
            respuesta.raise_for_status()
            await asyncio.to_thread(destino.write_bytes, respuesta.content)
        except (httpx.HTTPError, KeyError, TypeError) as error:
            raise ErrorDeCanal(f"descarga: {type(error).__name__}") from None

    async def guardar_documento(self, chat: str, ruta: Path, nombre: str) -> tuple[str, str]:
        contenido = await asyncio.to_thread(ruta.read_bytes)
        datos: dict[str, object] = {"chat_id": chat, "disable_notification": True}
        resultado = await self._llamar("sendDocument", datos, {"document": (nombre, contenido)})
        try:
            return str(resultado["message_id"]), str(resultado["document"]["file_id"])
        except (KeyError, TypeError) as error:
            raise ErrorDeCanal(f"sendDocument: {type(error).__name__}") from None

    async def descargar_referencia(self, referencia: str, destino: Path) -> None:
        await self.descargar(Adjunto("documento", referencia, destino.name, 0), destino)

    async def retirar_documento(self, chat: str, mensaje: str) -> None:
        """Borra; si Telegram ya no deja borrarlo, le cambia el contenido por uno vacío."""
        try:
            await self.borrar(chat, mensaje)
        except YaNoEsta:
            return
        except ErrorDeCanal:
            medio = json.dumps({"type": "document", "media": "attach://vacio"})
            datos: dict[str, object] = {"chat_id": chat, "message_id": mensaje, "media": medio}
            await self._llamar("editMessageMedia", datos, {"vacio": ("borrado", b"-")})

    async def registrar_webhook(self, url: str, secreto: str) -> None:
        await self._llamar(
            "setWebhook",
            {
                "url": url,
                "secret_token": secreto,
                "allowed_updates": ["message", "callback_query", "channel_post"],
            },
        )
