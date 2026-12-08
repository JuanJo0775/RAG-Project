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
    proposito: str | None  # el de su espacio (AC-01)


@dataclass(frozen=True)
class Miembro:
    id_en_canal: str
    nombre: str
    rol: str
    ultima_actividad: datetime | None
