"""Salida y descarga por el canal de mensajes (DK-01)."""

from pathlib import Path
from typing import Protocol

from rag.dominio.mensaje import Adjunto


class ErrorDeCanal(Exception):
    """El canal no respondió o rechazó la operación."""


class Canal(Protocol):
    async def enviar(self, conversacion: str, texto: str) -> None: ...

    async def descargar(self, adjunto: Adjunto, destino: Path) -> None: ...
