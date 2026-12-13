"""Qué se muestra al depurar: periodos y pesos (C02 §7)."""

from collections.abc import Sequence

from rag.dominio.archivo import Guardado
from rag.dominio.busqueda import HORA_LOCAL


def mes_de(guardado: Guardado) -> str:
    return f"{guardado.fecha.astimezone(HORA_LOCAL):%Y-%m}"


def del_periodo(guardados: Sequence[Guardado], periodo: str) -> list[Guardado]:
    """`periodo` es un año («2026») o un mes («2026-07»); lo ya depurado no vuelve a salir."""
    return [g for g in guardados if not g.depurado and mes_de(g).startswith(periodo)]


def peso_legible(octetos: int) -> str:
    if octetos >= 10**9:
        return f"{octetos / 10**9:.1f} GB".replace(".", ",")
    if octetos >= 10**6:
        return f"{octetos / 10**6:.1f} MB".replace(".", ",")
    return f"{max(1, round(octetos / 1000))} KB"
