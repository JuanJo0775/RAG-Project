"""Reglas para repartir la asignación de un usuario en espacios (AMP-002 §3.1)."""

import hashlib
from collections.abc import Sequence
from typing import Literal

DIAS_DE_PAPELERA = 7


def motivo_de_creacion(
    asignacion: int, maximo: int, tamanos: Sequence[int], nuevo: int, activos: int | None = None
) -> Literal["espacios", "asignacion"] | None:
    """Por qué no se puede crear un espacio de `nuevo` bytes, o None si se puede.

    `tamanos` incluye lo que está en la papelera (su tamaño sigue contado); `activos` es cuántos
    espacios cuentan para el máximo (por defecto, todos).
    """
    if (len(tamanos) if activos is None else activos) >= maximo:
        return "espacios"
    if nuevo <= 0 or sum(tamanos) + nuevo > asignacion:
        return "asignacion"
    return None


def motivo_de_tamano(
    asignacion: int, otros: int, ocupado: int, nuevo: int
) -> Literal["asignacion", "ocupado"] | None:
    """Por qué un espacio no puede pasar a `nuevo` bytes: nunca bajo lo que ya ocupa."""
    if nuevo < ocupado:
        return "ocupado"
    if otros + nuevo > asignacion:
        return "asignacion"
    return None


def huella_de_codigo(codigo: str) -> str:
    """Lo único que se guarda de un código de invitación: ya no se puede leer."""
    return hashlib.sha256(codigo.encode()).hexdigest()


def _igual(real: str, escrito: str) -> bool:
    return bool(escrito.strip()) and real.strip().casefold() == escrito.strip().casefold()


def motivo_de_borrado(
    nombre_real: str, escrito: str, es_dueno: bool, espacios_propios: int
) -> Literal["dueno", "unico", "nombre"] | None:
    """Borrar un espacio: solo el dueño, nunca el único y escribiendo su nombre."""
    if not es_dueno:
        return "dueno"
    if espacios_propios <= 1:
        return "unico"
    return None if _igual(nombre_real, escrito) else "nombre"


def motivo_de_vaciado(
    nombre_real: str, escrito: str, es_dueno: bool
) -> Literal["dueno", "nombre"] | None:
    """Vaciar un espacio: solo el dueño y escribiendo su nombre; vale con un solo espacio."""
    if not es_dueno:
        return "dueno"
    return None if _igual(nombre_real, escrito) else "nombre"
