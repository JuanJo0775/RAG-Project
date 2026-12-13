"""La papelera de archivos (ADR-042)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Persona

DIAS_EN_LA_PAPELERA = 7


@dataclass(frozen=True)
class Vencido:
    espacio_id: UUID
    archivo_id: UUID
    objetos: Sequence[tuple[str, str]]  # (cuenta, objeto) en las nubes


class PapeleraDeArchivos(Protocol):
    async def borrar(
        self, persona: Persona, archivo_id: UUID, purgar_en: datetime, de_todos: bool
    ) -> bool:
        """Falso si no existe o, sin `de_todos`, si no lo envió esa persona."""
        ...

    async def restaurar(self, persona: Persona, archivo_id: UUID, de_todos: bool) -> bool: ...

    async def listar(self, persona: Persona, de_todos: bool) -> list[tuple[UUID, str, datetime]]:
        """Lo que se puede recuperar: identificador, nombre y cuándo se purga."""
        ...

    async def vencidos(self, ahora: datetime) -> list[Vencido]: ...

    async def purgar(self, vencido: Vencido) -> None:
        """Quita sus filas; los objetos de las nubes ya deben estar borrados."""
        ...
