"""Lo que hay guardado en un espacio, para mostrarlo."""

from typing import Protocol

from rag.dominio.archivo import Guardado
from rag.dominio.persona import Persona


class Catalogo(Protocol):
    async def listar(self, persona: Persona) -> list[Guardado]:
        """Originales conservados del espacio, del más nuevo al más antiguo."""
        ...

    async def pendientes(self, persona: Persona) -> int: ...
