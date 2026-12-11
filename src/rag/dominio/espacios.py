"""Reglas para repartir la asignación de un usuario en espacios (AMP-002 §3.1)."""

import hashlib
from collections.abc import Sequence
from typing import Literal


def motivo_de_creacion(
    asignacion: int, maximo: int, tamanos: Sequence[int], nuevo: int
) -> Literal["espacios", "asignacion"] | None:
    """Por qué no se puede crear un espacio de `nuevo` bytes, o None si se puede."""
    if len(tamanos) >= maximo:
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
