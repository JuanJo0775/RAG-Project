"""Cuándo algo es una versión nueva y cuándo dos fuentes se contradicen (C05 §6, AC-10, AC-11).

La IA solo extrae los datos; compararlos es de aquí.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from rag.dominio.organizacion import clave, se_parecen_casi_igual

ATRIBUTOS = ("fecha", "plazo", "decision", "estado", "valor")
MAXIMO_DE_DATOS = 5  # por elemento
LARGO_DEL_ASUNTO = 80
LARGO_DEL_VALOR = 80
_MARCAS = re.compile(
    r"\b(v\s?\d+|version\s?\d*|final|definitiv[oa]|corregid[oa]|actualizad[oa]|nuev[oa]|copia"
    r"|borrador|de|del|la|el)\b"
)
_REEMPLAZA = re.compile(r"reemplaz|sustituy|nueva version|version (nueva|corregida|actualizada)")


# No distinguen un asunto de otro: el atributo ya dice si es fecha, valor o estado.
_RELLENO = {"de", "del", "la", "el", "los", "las", "en", "para", "a", "dia"}
_RELLENO |= {"fecha", "plazo", "decision", "estado", "valor", "precio"}


@dataclass(frozen=True)
class Dato:
    asunto: str  # «evaluación unidad 2»
    atributo: str
    valor: str


@dataclass(frozen=True)
class DatoPrevio:
    id: UUID
    elemento: UUID
    asunto: str
    atributo: str
    valor: str
    origen: str  # usuario, documento o inferido
    entidades: frozenset[UUID]


@dataclass(frozen=True)
class DocumentoPrevio:
    elemento: UUID
    titulo: str
    nombre: str
    entidades: frozenset[UUID]


@dataclass(frozen=True)
class Hallazgo:
    previo: DatoPrevio
    que: str  # sustituir, descartar_nuevo o preguntar


def leer_datos(crudos: Any) -> tuple[Dato, ...]:
    """De lo que respondió la IA, solo lo que tiene forma de dato (ADR-015)."""
    if not isinstance(crudos, list):
        return ()
    datos = []
    for crudo in crudos:
        if not isinstance(crudo, dict) or crudo.get("atributo") not in ATRIBUTOS:
            continue
        asunto, valor = crudo.get("asunto"), crudo.get("valor")
        if not isinstance(asunto, str) or not isinstance(valor, str):
            continue
        asunto = " ".join(asunto.replace("\0", "").split())[:LARGO_DEL_ASUNTO]
        valor = " ".join(valor.replace("\0", "").split())[:LARGO_DEL_VALOR]
        if clave(asunto) and clave(valor):
            datos.append(Dato(asunto, crudo["atributo"], valor))
    return tuple(datos[:MAXIMO_DE_DATOS])


def _base(texto: str) -> str:
    """El título o el nombre sin extensión ni marcas de versión."""
    sin_extension = re.sub(r"\.\w{1,5}$", "", texto)
    limpio = clave(re.sub(r"[_\-.]|\(\d+\)", " ", sin_extension))
    return " ".join(_MARCAS.sub(" ", limpio).split())


def version_de(
    titulo: str, nombre: str, entidades: frozenset[UUID], previos: Sequence[DocumentoPrevio]
) -> DocumentoPrevio | None:
    """El documento del que esto parece una versión nueva: mismo nombre y algo en común."""
    bases = {b for b in (_base(titulo), _base(nombre)) if b}
    for previo in previos:
        if not entidades & previo.entidades:
            continue
        otras = {b for b in (_base(previo.titulo), _base(previo.nombre)) if b}
        if any(se_parecen_casi_igual(a, b) for a in bases for b in otras):
            return previo
    return None


def dice_que_reemplaza(dicho: str) -> bool:
    return bool(_REEMPLAZA.search(clave(dicho)))


def _palabras_del_asunto(asunto: str) -> set[str]:
    return set(clave(asunto).split()) - _RELLENO


def asunto_conocido(
    dato: Dato,
    entidades: frozenset[UUID],
    previos: Sequence[DatoPrevio],
    nombres: Mapping[UUID, Sequence[str]],
) -> str:
    """El asunto anterior si el nuevo solo le añade o le quita temas que ambos tienen.

    El modelo no repite las mismas palabras de un documento a otro; las cifras sí mandan.
    """
    suyas = _palabras_del_asunto(dato.asunto)
    for previo in reversed(previos):
        comunes = entidades & previo.entidades
        if previo.atributo != dato.atributo or not comunes:
            continue
        otras = _palabras_del_asunto(previo.asunto)
        temas = {p for e in comunes for n in nombres.get(e, ()) for p in clave(n).split()}
        if (
            suyas & otras
            and (suyas <= otras or otras <= suyas)
            and suyas ^ otras <= temas
            and {p for p in suyas if p.isdecimal()} == {p for p in otras if p.isdecimal()}
        ):
            return previo.asunto
    return dato.asunto


def comparar(
    dato: Dato,
    origen: str,
    entidades: frozenset[UUID],
    version_anterior: UUID | None,
    previos: Sequence[DatoPrevio],
) -> list[Hallazgo]:
    """Qué hacer con cada dato anterior del mismo asunto que dice otra cosa."""
    hallazgos = []
    for previo in previos:
        if (
            previo.atributo != dato.atributo
            or not entidades & previo.entidades
            or not se_parecen_casi_igual(clave(dato.asunto), clave(previo.asunto))
            or clave(previo.valor) == clave(dato.valor)
        ):
            continue
        if previo.elemento == version_anterior or (origen, previo.origen) == (
            "usuario",
            "documento",
        ):
            que = "sustituir"
        elif (origen, previo.origen) == ("documento", "usuario"):
            que = "descartar_nuevo"
        else:
            que = "preguntar"
        hallazgos.append(Hallazgo(previo, que))
    return hallazgos
