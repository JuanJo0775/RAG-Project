"""Pedir que se borren originales y saber cuáles respaldan un informe (C02 §7, AC-15)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Persona


@dataclass(frozen=True)
class PorDepurar:
    espacio_id: UUID
    archivo_id: UUID
    objetos: tuple[tuple[str, str], ...]  # (cuenta, objeto) de cada copia


class Depuraciones(Protocol):
    async def pedir(self, persona: Persona, archivos: Sequence[UUID]) -> int:
        """Cuántos quedaron en cola. Se omiten los que aún se están procesando."""
        ...

    async def citados(self, persona: Persona) -> set[UUID]:
        """Originales que respaldan algún informe ya entregado."""
        ...
