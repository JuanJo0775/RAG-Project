"""Qué tiene que ver con un archivo y qué cambió entre sus versiones (C03 R3 y R5)."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from rag.dominio.archivo import Guardado
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.organizacion import clave

GRUPOS = 6
POR_GRUPO = 5


_PIDE = re.compile(
    r"^(?:(?P<historial>que (?:ha )?cambi(?:o|ado) (?:en|del?)|historial del?)"
    r"|(?:todo )?(?:lo )?relacionado con) (?:el |la )?(?P<que>.+)$"
)


def pide_relacion(escrito: str) -> tuple[bool, str] | None:
    """(si es el historial, de qué); None si la frase pide otra cosa."""
    dicho = " ".join(clave(escrito).strip("¿?!¡. ").split())
    if hallado := _PIDE.match(dicho):
        return bool(hallado["historial"]), hallado["que"]
    return None


@dataclass(frozen=True)
class Grupo:
    titulo: str
    archivos: tuple[Guardado, ...]


def relacionados(
    archivo_id: UUID,
    guardados: Sequence[Guardado],
    versiones: Sequence[UUID],
    temas: Mapping[UUID, set[UUID]],
    nombres: Mapping[UUID, str],
) -> list[Grupo]:
    """Por tipo de relación y sin repetir; el tema más concreto (menos archivos) va primero."""
    puestos = {archivo_id}
    grupos: list[Grupo] = []
    suyos = [t for t in temas.get(archivo_id, set()) if t in nombres]
    cuantos = {t: sum(t in s for s in temas.values()) for t in suyos}
    candidatos = [("Otras versiones", set(versiones))] + [
        (nombres[t], {a for a, s in temas.items() if t in s})
        for t in sorted(suyos, key=lambda t: (cuantos[t], nombres[t]))
    ]
    for titulo, ids in candidatos:
        hallados = [g for g in guardados if g.archivo_id in ids - puestos][:POR_GRUPO]
        if hallados and len(grupos) < GRUPOS:
            grupos.append(Grupo(titulo, tuple(hallados)))
            puestos.update(g.archivo_id for g in hallados)
    return grupos


def cambios(dichas: Sequence[Afirmacion]) -> list[str]:
    """`dichas` viene de la versión más vieja a la más nueva; solo lo que no siguió igual."""
    valores: dict[tuple[str, str], list[str]] = {}
    rotulos: dict[tuple[str, str], str] = {}
    for afirmacion in dichas:
        dato = clave(afirmacion.asunto), clave(afirmacion.atributo)
        rotulos[dato] = f"{afirmacion.asunto} · {afirmacion.atributo}"
        vistos = valores.setdefault(dato, [])
        if not vistos or clave(vistos[-1]) != clave(afirmacion.valor):
            vistos.append(afirmacion.valor)
    return [f"{rotulos[d]}: {' → '.join(v)}" for d, v in valores.items() if len(v) > 1]
