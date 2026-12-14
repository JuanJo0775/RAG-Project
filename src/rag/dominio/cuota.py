"""Cuánto cabe en un espacio y qué se admite (AMP-001 §3.2 y §4.1, AMP-002 §3)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from rag.dominio.mensaje import Adjunto
from rag.dominio.tipos import declarada

LIMITE_DEL_CANAL = 20 * 1024 * 1024  # lo que deja descargar el servicio público del canal
LIMITE_GRANDE = 200 * 1024 * 1024  # por MTProto (ADR-053); cabe en el objeto más chico, 250 MB


@dataclass(frozen=True)
class Limites:
    tamano_bytes: int  # el tamaño fijo del espacio, en espacio físico
    copias: int
    tipos: frozenset[str] | None  # None: todos
    tamano_max: int
    vaciando: bool = False  # el dueño lo está vaciando: por ahora no entra nada
    canal_max: int = LIMITE_DEL_CANAL  # hasta dónde sabe bajar el canal


@dataclass(frozen=True)
class Rechazo:
    adjunto: Adjunto
    motivo: Literal["tipo", "tamano", "cuota", "video", "vaciando"]


def fisico(tamano: int, copias: int) -> int:
    return tamano * copias


def _motivo(
    limites: Limites, adjunto: Adjunto
) -> Literal["tipo", "tamano", "video", "cuota", "vaciando"] | None:
    if limites.vaciando:
        return "vaciando"
    categoria = declarada(adjunto.tipo, adjunto.nombre)
    if categoria == "video":
        return "video"
    if adjunto.tamano > min(limites.tamano_max, limites.canal_max):
        return "tamano"
    if limites.tipos is not None and categoria not in limites.tipos:
        return "tipo"
    return None


def decidir(
    limites: Limites, ocupado: int, adjuntos: Sequence[Adjunto]
) -> tuple[list[Adjunto], list[Rechazo]]:
    """Admite en orden mientras quepa; un rechazo no afecta a los demás."""
    admitidos: list[Adjunto] = []
    rechazos: list[Rechazo] = []
    for adjunto in adjuntos:
        motivo = _motivo(limites, adjunto)
        peso = fisico(adjunto.tamano, limites.copias)
        if motivo is None and ocupado + peso > limites.tamano_bytes:
            motivo = "cuota"
        if motivo:
            rechazos.append(Rechazo(adjunto, motivo))
        else:
            admitidos.append(adjunto)
            ocupado += peso
    return admitidos, rechazos


def umbral(antes: int, despues: int, tamano: int) -> int | None:
    """El aviso (80 o 95 %) que se acaba de cruzar hacia arriba, si alguno."""
    for porcentaje in (95, 80):
        if antes * 100 < porcentaje * tamano <= despues * 100:
            return porcentaje
    return None


def gb(octetos: float) -> str:
    """Un tamaño para leerlo: «1,7 MB», «1,5 GB». Lo pequeño no se redondea a «0 GB»."""
    if 0 < octetos < 10**6:
        return f"{max(1, round(octetos / 1000))} KB"
    divisor, unidad = (10**6, "MB") if 0 < octetos < 10**8 else (10**9, "GB")
    return f"{octetos / divisor:.1f}".removesuffix(".0").replace(".", ",") + f" {unidad}"
