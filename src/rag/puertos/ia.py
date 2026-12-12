"""Pedirle algo a un modelo (ADR-011). La respuesta es siempre JSON y nunca ejecuta nada."""

from collections.abc import Mapping
from dataclasses import dataclass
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


class IA(Protocol):
    async def generar(
        self, instruccion: str, modelo: str, datos: bytes = b"", mime: str = ""
    ) -> Respuesta: ...
