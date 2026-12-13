"""Responder un dato con su fuente (R4, RQF-30): sin IA, solo lo que los documentos afirman."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from rag.dominio.busqueda import formas, interpretar
from rag.dominio.organizacion import clave

_PREGUNTAN = ("cuando", "cuanto", "cuanta", "cual", "que dia", "que fecha", "en que estado")
_NO_DICEN = {"cuando", "cuanto", "cuanta", "cual", "es", "son", "sera", "era", "esta", "cuesta"}
_DE_FECHA = {"dia", "fecha"}
_SIN_FECHA = date(2000, 1, 1)  # aquí «hoy» no cuenta


@dataclass(frozen=True)
class Afirmacion:
    asunto: str
    atributo: str
    valor: str
    vigencia: str  # vigente, en_contradiccion o sustituida
    archivo_id: UUID
    titulo: str  # el del documento que lo dice


@dataclass(frozen=True)
class Hallado:
    vigentes: tuple[Afirmacion, ...]  # más de una: se contradicen
    anteriores: tuple[Afirmacion, ...]


def es_pregunta(texto: str) -> bool:
    limpio = clave(texto.replace("¿", " "))
    return limpio.startswith(_PREGUNTAN)


def _palabras(texto: str) -> list[str]:
    dichas = interpretar(texto, hoy=_SIN_FECHA).palabras
    return [p for p in (clave(p) for p in dichas) if p and p not in _NO_DICEN | _DE_FECHA]


def buscar_dato(pregunta: str, afirmaciones: Sequence[Afirmacion]) -> Hallado | None:
    """El asunto que más se parece a lo preguntado; None si ninguno lo bastante."""
    dichas = _palabras(pregunta)
    numeros = {p for p in dichas if p.isdecimal()}
    mejor, asunto = 0, ""
    for afirmacion in afirmaciones:
        suyas = set(clave(afirmacion.asunto).split())
        if not numeros <= suyas:  # «unidad 5» no es «unidad 2»
            continue
        puntos = sum(any(f in suyas for f in formas(p)) for p in dichas)
        if puntos > mejor and puntos * 2 >= len(dichas):
            mejor, asunto = puntos, clave(afirmacion.asunto)
    suyas_del_asunto = [a for a in afirmaciones if asunto and clave(a.asunto) == asunto]
    vigentes = tuple(a for a in suyas_del_asunto if a.vigencia != "sustituida")
    if not vigentes:
        return None
    return Hallado(vigentes, tuple(a for a in suyas_del_asunto if a.vigencia == "sustituida"))
