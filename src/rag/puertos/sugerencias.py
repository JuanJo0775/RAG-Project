"""Lo que un chat de IA propone cambiar, a la espera de la persona (ADR-045)."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Persona

MAXIMO_PENDIENTES = 10


@dataclass(frozen=True)
class Sugerencia:
    id: UUID
    espacio_id: UUID
    usuario_id: UUID
    tipo: str  # titulo, fecha, borrar o tema
    objetivo: UUID  # el original, o el tema
    valor: str


class Sugerencias(Protocol):
    async def proponer(
        self, persona: Persona, tipo: str, objetivo: UUID, valor: str
    ) -> UUID | None:
        """None si ya tiene demasiadas sin contestar."""
        ...

    async def tomar(self, usuario_id: UUID, sugerencia_id: UUID, hecha: bool) -> Sugerencia | None:
        """La cierra, de una sola vez; None si no es suya o ya se contestó."""
        ...

    async def conversacion(self, usuario_id: UUID) -> str | None:
        """Dónde escribirle a esa persona."""
        ...
