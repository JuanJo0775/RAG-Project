"""Los datos estructurados de un espacio, para llevárselos (SD-02)."""

from typing import Protocol

from rag.dominio.persona import Persona


class Exportacion(Protocol):
    async def filas(self, persona: Persona) -> dict[str, list[str]]:
        """Por tabla, una línea JSON por fila; nunca claves ni datos de otro espacio."""
        ...
