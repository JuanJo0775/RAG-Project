"""Quién habla con el sistema y con qué rol en su espacio (C07 §5)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

ADMINISTRADOR = "administrador"
MIEMBRO = "miembro"


@dataclass(frozen=True)
class Persona:
    usuario_id: UUID
    espacio_id: UUID
    rol: str


@dataclass(frozen=True)
class Espacio:
    proposito: str | None  # AC-01
    borrador: str | None  # None: no se está pidiendo; "": se espera; texto: por confirmar
    sensible: bool
    copias: int | None  # None: las de la instalación


@dataclass(frozen=True)
class Miembro:
    id_en_canal: str
    nombre: str
    rol: str
    ultima_actividad: datetime | None
