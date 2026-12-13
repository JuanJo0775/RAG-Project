"""Buscar por lo que quiere decir (C03 §5, §6): qué se indexa y qué cuenta como parecido."""

from collections.abc import Sequence
from uuid import UUID

LARGO_DEL_TROZO = 1500
TROZOS_POR_ARCHIVO = 8
# Calibrado con textos ficticios: lo pertinente dio 0,68 o más y lo ajeno no pasó de 0,63.
MINIMO = 0.65
MARGEN = 0.05  # respecto al mejor


def fragmentos(nombre: str, resumen: str, texto: str) -> list[str]:
    """Trozos por párrafos, cada uno encabezado con el nombre para que no pierda el contexto."""
    trozos: list[str] = []
    actual = ""
    for parrafo in f"{resumen}\n\n{texto}".split("\n\n"):
        resto = parrafo.strip()
        while resto:
            if actual and len(actual) + len(resto) > LARGO_DEL_TROZO:
                trozos.append(actual)
                actual = ""
            actual = f"{actual}\n{resto[:LARGO_DEL_TROZO]}".strip()
            resto = resto[LARGO_DEL_TROZO:]
    if actual:
        trozos.append(actual)
    return [f"{nombre}\n{t}" for t in trozos[:TROZOS_POR_ARCHIVO]] or [nombre]


def cercanos(puntajes: Sequence[tuple[UUID, float]]) -> list[UUID]:
    """De lo más a lo menos parecido, solo lo que de verdad se parece."""
    mejor = max((p for _, p in puntajes), default=0.0)
    corte = max(MINIMO, mejor - MARGEN)
    return [i for i, p in sorted(puntajes, key=lambda x: -x[1]) if p >= corte]
