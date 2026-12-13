"""Lo que el mantenimiento necesita saber y hacer sobre los espacios (RQF-65, AC-15)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.puertos.depuracion import PorDepurar


@dataclass(frozen=True)
class Vencido:
    espacio_id: UUID
    entero: bool  # True: el espacio se borra entero; False: solo se vacía
    cuando: datetime


@dataclass(frozen=True)
class Ajuste:
    """Una copia por reponer o retirar de un archivo, tras cambiar las copias del espacio."""

    id: UUID
    espacio_id: UUID
    archivo_id: UUID
    accion: str  # reponer o retirar
    intentos: int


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

    async def originales_por_depurar(self) -> list[PorDepurar]:
        """Originales que la administración pidió borrar y aún no se borraron (AC-15)."""
        ...

    async def cerrar_depuracion(self, pedido: PorDepurar) -> bool:
        """Falso, sin tocar nada, si el pedido se anuló o aparecieron copias nuevas."""
        ...

    async def proxima(self) -> datetime | None:
        """La fecha más cercana en que algo vence; una fecha pasada si ya hay algo por vaciar."""
        ...

    async def ajustes_pendientes(self, ahora: datetime) -> list[Ajuste]: ...

    async def cerrar_ajuste(self, ajuste_id: UUID) -> None: ...

    async def fallar_ajuste(self, ajuste_id: UUID, error: str, no_antes_de: datetime) -> None: ...

    async def ajuste_vigente(self, ajuste_id: UUID) -> bool:
        """Falso si la persona cambió de idea y el ajuste ya no está pendiente."""
        ...

    async def cabe_reponer(self, espacio_id: UUID, archivo_id: UUID) -> bool:
        """Si la copia que falta cabe hoy en el tamaño del espacio (se comprueba al usar)."""
        ...

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        """Borra la fila de la copia y devuelve su tamaño a la cuenta; el objeto ya se borró."""
        ...
