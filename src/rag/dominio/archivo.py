"""Archivo original y sus copias en el grupo de cuentas (C02)."""

from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID

COPIAS = 1  # por defecto; con 2, van en proveedores distintos (ADR-022)


@dataclass(frozen=True)
class Archivo:
    id: UUID
    huella: str  # SHA-256 del contenido sin cifrar, única en su espacio (ADR-019)
    tamano: int
    clave: bytes = field(repr=False)  # clave del archivo, envuelta
    conservado: bool = False
    depurandose: bool = False  # hay un borrado en curso: se espera a que termine


@dataclass(frozen=True)
class Copia:
    cuenta: str
    objeto: str
    huella_cifrada: str
    tamano: int


@dataclass(frozen=True)
class Guardado:
    """Un original como lo ve la persona."""

    archivo_id: UUID
    nombre: str
    tipo: str  # el del adjunto con que llegó
    fecha: datetime  # cuándo llegó
    quien: str
    titulo: str = ""  # el que se le puso al organizar, si no es el nombre
    acontecio: date | None = None  # cuándo ocurrió, si se sabe
    precision: str | None = None  # dia, mes o anio
    anterior: bool = False  # ya hay una versión más nueva (RQF-19)
    depurado: bool = False  # el original se borró a pedido; quedan texto y organización
    tamano: int = 0

    @property
    def visible(self) -> str:
        nombre = self.titulo or self.nombre
        if self.depurado:
            return f"🗑 {nombre}"
        return f"⏳ {nombre}" if self.anterior else nombre


@dataclass(frozen=True)
class Detalle:
    """Lo que se entendió de un original."""

    resumen: str
    texto: str
    descartado: bool  # del audio queda solo el texto (AC-12)
    sensible: bool = False  # no se ofrece fuera (DS-10)
    dicho: str = ""  # lo que la persona contó de él


def categoria(tipo: str, nombre: str) -> str:
    """nota, foto, audio o documento. Una imagen enviada como archivo sigue siendo foto."""
    if tipo == "nota":
        return "nota"
    extension = nombre.rsplit(".", 1)[-1].lower()
    if tipo == "foto" or extension in ("jpg", "jpeg", "png", "webp", "heic", "gif"):
        return "foto"
    if tipo in ("audio", "voz") or extension in ("mp3", "m4a", "ogg", "wav", "opus"):
        return "audio"
    return "documento"
