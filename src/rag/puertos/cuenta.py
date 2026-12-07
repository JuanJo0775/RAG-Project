"""Una cuenta del grupo de almacenamiento (ADR-006)."""

from pathlib import Path
from typing import Protocol


class ErrorDeCuenta(Exception):
    """La cuenta no pudo completar la operación."""


class CuentaDeAlmacen(Protocol):
    nombre: str
    proveedor: str
    capacidad: int  # bytes que el sistema se permite usar
    maximo_objeto: int

    async def subir(self, origen: Path, objeto: str) -> None: ...

    async def bajar(self, objeto: str, destino: Path) -> None: ...

    async def borrar(self, objeto: str) -> None: ...
