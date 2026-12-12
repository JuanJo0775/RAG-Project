"""Reglas para repartir la asignación de un usuario en espacios (AMP-002 §3.1)."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

DIAS_DE_PAPELERA = 7
TAMANO_MINIMO = 5 * 10**8  # ningún espacio se crea ni se reduce por debajo de 500 MB


@dataclass(frozen=True)
class Reparto:
    """Cómo queda la nube al crear un espacio de `nuevo` bytes: (id, nombre, tamaño)."""

    antes: tuple[tuple[UUID, str, int], ...]
    despues: tuple[tuple[UUID, str, int], ...]
    nuevo: int


def holgura(tamano: int, piso: int) -> int:
    """Lo que se le puede quitar a un espacio; `piso` es lo guardado más lo reservado."""
    return max(0, tamano - max(piso, TAMANO_MINIMO))


def plan_de_reparto(
    espacios: Sequence[tuple[UUID, str, int, int]], asignacion: int, nuevo: int
) -> Reparto | None:
    """`espacios` son (id, nombre, tamaño, piso). Si el nuevo no cabe, encoge primero el de más
    holgura y solo lo justo; None si no hay de dónde liberar."""
    if nuevo < TAMANO_MINIMO:
        return None
    falta = sum(tamano for _, _, tamano, _ in espacios) + nuevo - asignacion
    quedan = {ident: tamano for ident, _, tamano, _ in espacios}
    for ident, _, tamano, piso in sorted(espacios, key=lambda e: -holgura(e[2], e[3])):
        if falta <= 0:
            break
        corte = min(falta, holgura(tamano, piso))
        quedan[ident] -= corte
        falta -= corte
    if falta > 0:
        return None
    antes = tuple((i, n, t) for i, n, t, _ in espacios)
    return Reparto(antes, tuple((i, n, quedan[i]) for i, n, _ in antes), nuevo)


def motivo_de_creacion(
    asignacion: int, maximo: int, tamanos: Sequence[int], nuevo: int, activos: int | None = None
) -> Literal["espacios", "minimo", "asignacion"] | None:
    """Por qué no se puede crear un espacio de `nuevo` bytes, o None si se puede.

    `tamanos` incluye lo que está en la papelera (su tamaño sigue contado); `activos` es cuántos
    espacios cuentan para el máximo (por defecto, todos).
    """
    if (len(tamanos) if activos is None else activos) >= maximo:
        return "espacios"
    if nuevo < TAMANO_MINIMO:
        return "minimo"
    if sum(tamanos) + nuevo > asignacion:
        return "asignacion"
    return None


def motivo_de_tamano(
    asignacion: int, otros: int, ocupado: int, nuevo: int
) -> Literal["minimo", "asignacion", "ocupado"] | None:
    """Por qué un espacio no puede pasar a `nuevo` bytes: nunca bajo lo que ya ocupa."""
    if nuevo < TAMANO_MINIMO:
        return "minimo"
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
