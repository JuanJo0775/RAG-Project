"""Mensaje normalizado que entrega cualquier canal (C07 §2)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Adjunto:
    tipo: str  # foto, documento, audio, voz, video
    referencia: str  # con ella el canal descarga el archivo
    nombre: str
    tamano: int
    recomprimido: bool = False  # el canal cambió sus bytes (DK-04)


@dataclass(frozen=True)
class Mensaje:
    canal: str
    conversacion: str
    id: str
    remitente: str  # identificador estable, nunca el nombre visible
    nombre: str
    privado: bool
    texto: str
    fecha: datetime
    adjuntos: tuple[Adjunto, ...] = ()
