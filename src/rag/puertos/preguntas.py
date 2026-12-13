"""Las dudas abiertas sobre lo organizado y deshacer lo último (C05, C07 §6)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Persona
from rag.puertos.organizacion import Pregunta


@dataclass(frozen=True)
class Recordatorio:
    conversacion: str
    pregunta: Pregunta


@dataclass(frozen=True)
class Organizacion:
    """El último envío organizado de una persona."""

    contexto_id: UUID
    titulos: tuple[str, ...]


class RepositorioDePreguntas(Protocol):
    async def abiertas(self, persona: Persona) -> list[Pregunta]:
        """Las del espacio actual, la más antigua primero."""
        ...

    async def responder(self, persona: Persona, pregunta_id: UUID, si: bool) -> Pregunta | None:
        """Aplica la respuesta. None si ya no está abierta o no es de su espacio."""
        ...

    async def ultima(self, persona: Persona) -> Organizacion | None: ...

    async def deshacer(self, persona: Persona, contexto_id: UUID) -> int:
        """Cuántos elementos volvieron a como llegaron."""
        ...

    async def volver_a_aplicar(self, persona: Persona, tipo: str) -> None:
        """Deja de preguntar ese tipo y empieza a contar de cero (RQF-22)."""
        ...

    async def por_recordar(self, ahora: datetime) -> list[Recordatorio]:
        """Las abiertas hace siete días, de cualquier espacio; quedan marcadas."""
        ...

    async def proximo_recordatorio(self) -> datetime | None: ...
