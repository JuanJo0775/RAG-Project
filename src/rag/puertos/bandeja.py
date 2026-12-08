"""Lo recibido y las tareas que deja (SDD §7)."""

from typing import Protocol

from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona


class BandejaDeEntrada(Protocol):
    async def registrar(
        self, persona: Persona, mensaje: Mensaje, por_conservar: tuple[Adjunto, ...]
    ) -> bool:
        """Guarda el mensaje y sus tareas juntos; False si ya estaba (RQF-01)."""
        ...
