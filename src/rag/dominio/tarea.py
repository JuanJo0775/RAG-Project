"""Trabajo pendiente sobre algo recibido (SDD §7)."""

from dataclasses import dataclass
from uuid import UUID

from rag.dominio.mensaje import Adjunto


@dataclass(frozen=True)
class Tarea:
    id: UUID
    espacio_id: UUID
    conversacion: str  # donde se avisa
    actor: str
    adjunto: Adjunto
    intentos: int
