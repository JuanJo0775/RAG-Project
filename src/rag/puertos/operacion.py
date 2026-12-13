"""Lo que la operación necesita guardar: instantáneas hechas y copias comprobadas (C02 §7)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.archivo import Copia


@dataclass(frozen=True)
class CopiaPorVerificar:
    espacio_id: UUID
    archivo_id: UUID
    copia: Copia


class RegistroDeInstantaneas(Protocol):
    async def marca_de_la_ultima(self) -> str: ...

    async def anotar(self, nombre: str, cuenta: str, marca: str) -> None: ...

    async def todas(self) -> list[tuple[str, str]]:
        """Pares (nombre, cuenta)."""
        ...

    async def olvidar(self, nombre: str, cuenta: str) -> None: ...


class Verificaciones(Protocol):
    async def por_verificar(self, ahora: datetime) -> Sequence[CopiaPorVerificar]:
        """Las que más llevan sin comprobarse, solo una fracción por vez."""
        ...

    async def marcar_verificada(self, archivo_id: UUID, cuenta: str, cuando: datetime) -> None: ...

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None: ...
