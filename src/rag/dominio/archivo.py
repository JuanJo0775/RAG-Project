"""Archivo original y sus copias en el grupo de cuentas (C02)."""

from dataclasses import dataclass, field
from uuid import UUID

COPIAS = 1  # por defecto; con 2, van en proveedores distintos (ADR-022)


@dataclass(frozen=True)
class Archivo:
    id: UUID
    huella: str  # SHA-256 del contenido sin cifrar, única en su espacio (ADR-019)
    tamano: int
    clave: bytes = field(repr=False)  # clave del archivo, envuelta
    conservado: bool = False


@dataclass(frozen=True)
class Copia:
    cuenta: str
    objeto: str
    huella_cifrada: str
    tamano: int
