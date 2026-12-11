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
    tanda_id: UUID
    copias: int | None = None  # las que pide su espacio


@dataclass(frozen=True)
class Tanda:
    """Archivos enviados seguidos, que comparten un solo aviso."""

    aviso: str | None  # mensaje del aviso, si ya se envió
    guardados: tuple[tuple[str, str], ...]  # (tipo, nombre)
    en_curso: int
    con_fallo: tuple[str, ...]  # nombres que esperan reintento
