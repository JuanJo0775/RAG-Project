"""Cifrado de sobre: una clave por archivo, protegida por la clave maestra (ADR-007).

`contexto` liga lo cifrado a su espacio y huella: con otro contexto no se abre.
"""

from pathlib import Path
from typing import Protocol


class ErrorDeCifrado(Exception):
    """El contenido o la clave no se pueden abrir: alterado, incompleto o de otro contexto."""


class Cifrador(Protocol):
    def nueva_clave(self, contexto: bytes) -> bytes:
        """Clave nueva de archivo, ya envuelta: así se puede guardar."""
        ...

    def cifrar(self, origen: Path, destino: Path, clave: bytes, contexto: bytes) -> None: ...

    def descifrar(self, origen: Path, destino: Path, clave: bytes, contexto: bytes) -> None: ...

    def nombre_de_objeto(self, contexto: bytes) -> str:
        """Nombre estable en el proveedor que no permite reconocer el contenido."""
        ...
