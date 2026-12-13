"""Buscar por lo que quiere decir (C03 §5, §6): qué se indexa y qué cuenta como parecido."""

from collections.abc import Sequence
from uuid import UUID

from rag.dominio.fragmentos import partir

LARGO_DEL_TROZO = 1500
MAXIMO_DE_TROZOS = 200  # cubre el texto más largo que se guarda
# Calibrado con textos ficticios: lo pertinente dio 0,68 o más y lo ajeno no pasó de 0,63.
MINIMO = 0.65
MARGEN = 0.05  # respecto al mejor


def fragmentos(nombre: str, resumen: str, texto: str) -> list[str]:
    """Todo el documento en trozos, cada uno con su nombre y su lugar como contexto (DR-04)."""
    trozos = [f"{nombre}\n{resumen}"] if resumen.strip() else []
    for parte in partir(nombre, texto, LARGO_DEL_TROZO):
        cabecera = f"{nombre} · {parte.lugar}" if parte.lugar else nombre
        trozos.append(f"{cabecera}\n{parte.texto}")
    return trozos[:MAXIMO_DE_TROZOS] or [nombre]


def cercanos(puntajes: Sequence[tuple[UUID, float]]) -> list[UUID]:
    """De lo más a lo menos parecido, solo lo que de verdad se parece."""
    mejor = max((p for _, p in puntajes), default=0.0)
    corte = max(MINIMO, mejor - MARGEN)
    return [i for i, p in sorted(puntajes, key=lambda x: -x[1]) if p >= corte]
