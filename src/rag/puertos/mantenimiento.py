"""Lo que el mantenimiento necesita saber y hacer sobre los espacios (RQF-65, AC-15)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class Vencido:
    espacio_id: UUID
    entero: bool  # True: el espacio se borra entero; False: solo se vacía
    cuando: datetime


class RepositorioDeMantenimiento(Protocol):
    async def vencidos(self, ahora: datetime) -> list[Vencido]: ...

    async def objetos_de(self, espacio_id: UUID) -> tuple[tuple[str, str], ...]:
        """Pares (cuenta, objeto) de todas las copias del espacio."""
        ...

    async def borrar_filas(
        self, espacio_id: UUID, entero: bool, objetos: tuple[tuple[str, str], ...]
    ) -> bool:
        """Falso, sin tocar nada, si aparecieron copias que no están en `objetos` o hay una
        tarea guardando algo en ese espacio: se vuelve a intentar después."""
        ...

    async def proxima(self) -> datetime | None:
        """La fecha más cercana en que algo vence; una fecha pasada si ya hay algo por vaciar."""
        ...
