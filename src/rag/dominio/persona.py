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
    sistema: bool = False  # administración del sistema: el id de la configuración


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


@dataclass(frozen=True)
class Resumen:
    """Un espacio de la persona, como lo ve ella."""

    espacio_id: UUID
    nombre: str
    tipo: str  # privado o compartido
    rol: str
    tamano_bytes: int
    ocupado_bytes: int  # guardado más reservado
    miembros: int
    estado: str = "activo"  # o en_papelera
    borrar_en: datetime | None = None


@dataclass(frozen=True)
class Cupo:
    """Lo que le queda por repartir a un usuario."""

    asignacion: int
    repartido: int
    espacios: int
    maximo: int
    doble: bool = True  # si la administración le permite guardar con dos copias


# Del estado de un usuario al siguiente (RQF-63). Un revocado no vuelve.
TRANSICIONES = frozenset(
    {
        ("activo", "suspendido"),
        ("suspendido", "activo"),
        ("activo", "revocado"),
        ("suspendido", "revocado"),
    }
)


def transicion_valida(actual: str, nuevo: str) -> bool:
    return (actual, nuevo) in TRANSICIONES
