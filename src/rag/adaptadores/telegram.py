"""Adaptador de Telegram: traduce y transporta, sin reglas del núcleo (DK-01).

El token va en la URL de cada llamada: ningún error ni registro debe citar la URL (RNF-28).
"""

import hashlib
import hmac
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from rag.dominio.mensaje import Adjunto, Mensaje
from rag.puertos.canal import ErrorDeCanal

# httpx anota cada pedido con su URL completa.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

API = "https://api.telegram.org"
MAXIMO_TEXTO = 4096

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


def _adjuntos(mensaje: dict[str, Any]) -> tuple[Adjunto, ...]:
    numero = mensaje["message_id"]
    if fotos := mensaje.get("photo"):
        mayor = fotos[-1]
        nombre = f"foto_{numero}.jpg"
        return (Adjunto("foto", mayor["file_id"], nombre, mayor.get("file_size", 0), True),)
    for campo, (tipo, por_defecto) in ARCHIVOS.items():
        if dato := mensaje.get(campo):
            if str(dato.get("mime_type", "")).startswith("video/"):
                tipo = "video"
            nombre = dato.get("file_name") or por_defecto.format(numero)
            return (Adjunto(tipo, dato["file_id"], nombre, dato.get("file_size", 0)),)
    return ()


def traducir(actualizacion: object) -> Mensaje | None:
    """None si no es un mensaje nuevo que se pueda entender."""
    try:
        mensaje = actualizacion["message"]  # type: ignore[index]
        autor = mensaje["from"]
        nombre = " ".join(filter(None, (autor.get("first_name"), autor.get("last_name"))))
        return Mensaje(
            canal="telegram",
            conversacion=str(int(mensaje["chat"]["id"])),
            id=str(int(mensaje["message_id"])),
            remitente=str(int(autor["id"])),
            nombre=nombre,
            privado=mensaje["chat"]["type"] == "private",
            texto=mensaje.get("text") or mensaje.get("caption") or "",
            fecha=datetime.fromtimestamp(mensaje["date"], UTC),
            adjuntos=_adjuntos(mensaje),
        )
    except KeyError, TypeError, ValueError, IndexError, AttributeError:
        return None


class CanalTelegram:
    def __init__(self, token: str, cliente: httpx.AsyncClient | None = None) -> None:
        self._token = token
        self._cliente = cliente or httpx.AsyncClient(timeout=60)

    async def cerrar(self) -> None:
        await self._cliente.aclose()

    async def _llamar(self, metodo: str, datos: dict[str, object]) -> Any:
        try:
            respuesta = await self._cliente.post(f"{API}/bot{self._token}/{metodo}", json=datos)
            respuesta.raise_for_status()
            return respuesta.json()["result"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ErrorDeCanal(f"{metodo}: {type(error).__name__}") from None

    async def enviar(self, conversacion: str, texto: str) -> None:
        await self._llamar("sendMessage", {"chat_id": conversacion, "text": texto[:MAXIMO_TEXTO]})

    async def descargar(self, adjunto: Adjunto, destino: Path) -> None:
        resultado = await self._llamar("getFile", {"file_id": adjunto.referencia})
        try:
            url = f"{API}/file/bot{self._token}/{resultado['file_path']}"
            async with self._cliente.stream("GET", url) as respuesta:
                respuesta.raise_for_status()
                with destino.open("wb") as archivo:
                    async for trozo in respuesta.aiter_bytes():
                        archivo.write(trozo)
        except (httpx.HTTPError, KeyError, TypeError) as error:
            raise ErrorDeCanal(f"descarga: {type(error).__name__}") from None

    async def registrar_webhook(self, url: str, secreto: str) -> None:
        await self._llamar(
            "setWebhook",
            {"url": url, "secret_token": secreto, "allowed_updates": ["message"]},
        )
