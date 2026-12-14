"""Renombrar un tema y unir dos (ADR-043)."""

from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Persona


class Temas(Protocol):
    async def pedir(self, persona: Persona, tema: UUID | None, destino: UUID | None = None) -> None:
        """Deja esperando el nombre nuevo (o, con `destino`, el sí para unir); None lo olvida."""
        ...

    async def pendiente(self, persona: Persona) -> tuple[UUID, UUID | None] | None: ...

    async def mismo_nombre(
        self, persona: Persona, tema: UUID, nombre: str
    ) -> tuple[UUID, str] | None:
        """Otro tema del espacio que ya se llame así."""
        ...

    async def renombrar(self, persona: Persona, tema: UUID, nombre: str) -> bool: ...

    async def unir(self, persona: Persona, tema: UUID, destino: UUID) -> bool:
        """Lo del primero pasa al segundo, que recuerda también sus nombres."""
        ...
