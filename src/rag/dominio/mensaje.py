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
    duracion: int = 0  # segundos de un audio, si el canal lo dice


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
    toque: str = ""  # si no está vacío, tocaron un botón nuestro
    dato: str = ""  # lo que lleva ese botón
    responde_a: str = ""  # el mensaje que se citó al escribir


@dataclass(frozen=True)
class Boton:
    texto: str
    dato: str


Filas = tuple[tuple[Boton, ...], ...]  # botones bajo un mensaje
Menu = tuple[tuple[str, ...], ...]  # botones fijos: al tocarlos envían su texto
