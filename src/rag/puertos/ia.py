"""Pedirle algo a un modelo (ADR-011). La respuesta es siempre JSON y nunca ejecuta nada."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


class ErrorDeIA(Exception):
    """Sin el texto del proveedor: podría repetir lo que se le envió."""

    def __init__(self, motivo: str, temporal: bool) -> None:
        super().__init__(motivo)
        self.temporal = temporal  # si vale la pena reintentar


@dataclass(frozen=True)
class Respuesta:
    datos: Mapping[str, Any]
    completa: bool  # False si se cortó o no llegó como se pidió
    fichas: int = 0


@dataclass(frozen=True)
class Subido:
    """Un archivo grande que el proveedor guarda mientras lo lee; se borra al terminar."""

    nombre: str
    uri: str


class IA(Protocol):
    async def generar(
        self, instruccion: str, modelo: str, datos: bytes = b"", mime: str = ""
    ) -> Respuesta: ...


class IAConArchivos(IA, Protocol):
    async def generar(
        self, instruccion: str, modelo: str, datos: bytes | Subido = b"", mime: str = ""
    ) -> Respuesta: ...

    async def subir(self, ruta: Path, mime: str) -> Subido: ...

    async def olvidar(self, subido: Subido) -> None: ...
