"""Archivos grandes por MTProto: el servicio de bots solo deja bajar 20 MB (ADR-053).

Es el mismo bot, con la misma conversación: aquí solo se bajan y se suben archivos. Los avisos
y los botones siguen entrando por el webhook.
"""

import asyncio
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from rag.dominio.mensaje import Filas
from rag.puertos.canal import ErrorDeCanal

logging.getLogger("telethon").setLevel(logging.ERROR)


def _cliente_de_telethon(api_id: int, api_hash: str) -> Any:
    # Se importa al primer uso: ocupa memoria y casi ningún arranque recibe un archivo grande.
    from telethon import TelegramClient  # type: ignore[import-untyped]
    from telethon.sessions import MemorySession  # type: ignore[import-untyped]

    return TelegramClient(MemorySession(), api_id, api_hash, receive_updates=False)


class TelegramGrande:
    def __init__(
        self, token: str, api_id: int, api_hash: str, fabrica: Callable[[], Any] | None = None
    ) -> None:
        self._token = token
        self._fabrica = fabrica or (lambda: _cliente_de_telethon(api_id, api_hash))
        self._cliente: Any = None
        self._turno = asyncio.Lock()

    async def _conectado(self) -> Any:
        async with self._turno:
            if self._cliente is None:
                cliente = self._fabrica()
                try:
                    await cliente.start(bot_token=self._token)
                except BaseException:
                    await cliente.disconnect()  # no dejar una conexión a medias
                    raise
                self._cliente = cliente
        return self._cliente

    async def descargar(self, chat: int, mensaje: int, destino: Path) -> None:
        try:
            cliente = await self._conectado()
            dado = await cliente.get_messages(None, ids=mensaje)
            if dado is None or dado.chat_id != chat or dado.file is None:
                raise ErrorDeCanal("ese mensaje ya no está en la conversación")
            salida = await asyncio.to_thread(destino.open, "wb")
            try:
                await cliente.download_media(dado, file=salida)
            finally:
                salida.close()
        except ErrorDeCanal:
            raise
        except Exception as error:  # sus errores pueden repetir el token (RNF-28)
            raise ErrorDeCanal(f"descarga grande: {type(error).__name__}") from None

    async def enviar(self, chat: int, ruta: Path, nombre: str, pie: str, botones: Filas) -> str:
        from telethon import Button
        from telethon.tl.types import (  # type: ignore[import-untyped]
            DocumentAttributeFilename,
            InputPeerUser,
        )

        try:
            cliente = await self._conectado()
            filas = [[Button.inline(b.texto, b.dato.encode()) for b in fila] for fila in botones]
            enviado = await cliente.send_file(
                InputPeerUser(chat, 0),  # a un bot le basta el número de quien le escribió
                file=str(ruta),
                caption=pie,
                parse_mode=None,
                force_document=True,
                attributes=[DocumentAttributeFilename(nombre)],
                buttons=filas or None,
            )
            return str(enviado.id)
        except Exception as error:
            raise ErrorDeCanal(f"envío grande: {type(error).__name__}") from None

    async def cerrar(self) -> None:
        if self._cliente is not None:
            await self._cliente.disconnect()
            self._cliente = None
