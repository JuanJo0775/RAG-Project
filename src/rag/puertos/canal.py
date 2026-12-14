"""Salida y descarga por el canal de mensajes (DK-01)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from rag.dominio.mensaje import Adjunto, Filas, Menu


class ErrorDeCanal(Exception):
    """El canal no respondió o rechazó la operación."""


class Canal(Protocol):
    maximo_de_entrada: int  # el archivo más grande que sabe bajar

    async def enviar(
        self, conversacion: str, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> str:
        """Devuelve el identificador del mensaje, para poder editarlo.

        El texto admite `<b> <i> <code> <blockquote>`; lo que escribió una persona va escapado.
        """
        ...

    async def editar(
        self, conversacion: str, mensaje_id: str, texto: str, botones: Filas = ()
    ) -> None: ...

    async def escribiendo(self, conversacion: str) -> None:
        """Muestra «escribiendo…» mientras se trabaja; si falla no pasa nada."""
        ...

    async def enviar_archivo(
        self, conversacion: str, ruta: Path, nombre: str, pie: str, botones: Filas = ()
    ) -> str: ...

    async def borrar(self, conversacion: str, mensaje_id: str) -> None:
        """Quita un mensaje del chat (p. ej. el que trae un código); falla con ErrorDeCanal."""
        ...

    async def borrar_varios(self, conversacion: str, ids: Sequence[int]) -> None:
        """Borra hasta 100 mensajes; los que no existen se ignoran. Falla con ErrorDeCanal."""
        ...

    async def atender_toque(self, toque: str) -> None:
        """Avisa al canal que el toque llegó, para que deje de esperar."""
        ...

    async def enlace_de_invitacion(self, codigo: str) -> str: ...

    async def descargar(self, adjunto: Adjunto, destino: Path) -> None: ...
