"""Los vectores de lo analizado, para buscar por significado."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Persona


@dataclass(frozen=True)
class PorIndexar:
    espacio_id: UUID
    archivo_id: UUID
    nombre: str
    resumen: str
    texto: str


class Vectorizador(Protocol):
    async def vectorizar(self, texto: str, tarea: str) -> list[float]:
        """`tarea`: documento o consulta."""
        ...

    async def vectorizar_varios(self, textos: Sequence[str], tarea: str) -> list[list[float]]:
        """Uno por texto y en su orden, con las menos llamadas posibles."""
        ...


class IndiceDeSignificado(Protocol):
    async def disponible(self) -> bool:
        """Si la base tiene pgvector."""
        ...

    async def siguiente(self) -> PorIndexar | None:
        """Algo ya organizado, que no sea sensible y aún no esté en el índice."""
        ...

    async def guardar(
        self, espacio_id: UUID, archivo_id: UUID, vectores: Sequence[list[float]]
    ) -> None: ...

    async def fallar(self, espacio_id: UUID, archivo_id: UUID) -> None:
        """No se puede indexar: que no se vuelva a intentar."""
        ...

    async def permitido(self, espacio_id: UUID) -> bool: ...

    async def parecidos(self, persona: Persona, vector: list[float]) -> list[tuple[UUID, float]]:
        """Los originales de su espacio con su parecido, de 0 a 1."""
        ...
