"""El informe y sus reglas: nada se afirma sin una fuente (C06, DG-05, DG-06).

La IA redacta; aquí se decide qué entra.
"""

import re
from collections.abc import Sequence
from collections.abc import Set as Conjunto
from dataclasses import dataclass, replace
from datetime import date
from typing import Any
from uuid import UUID

from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.organizacion import fecha_legible

MAXIMO_DE_FUENTES = 30
MAXIMO_DE_SECCIONES = 8
MAXIMO_DE_PARRAFOS = 8
LARGO_DEL_TITULO = 120
LARGO_DEL_PARRAFO = 1200

_ENCARGO = re.compile(
    r"^\s*(?:(?:hazme|haz|genera|generame|arma|armame|prepara|preparame|quiero|necesito|dame)"
    r"\s+(?:el\s+|un\s+)?)?(?:informe|reporte|compendio|resumen)\b"
    r"\s*(?:sobre\s+|acerca de\s+)?(.*)$",
    re.IGNORECASE,
)
_CON_APOYOS = re.compile(
    r"(?:,\s*)?\bcon\s+(?:las\s+|sus\s+)?(?:evidencias|fotos|fuentes|anexos)\b"
)
_CIFRAS = re.compile(r"\d+")
_MILES = re.compile(r"(?<=\d)[.,](?=\d{3}\b)")


@dataclass(frozen=True)
class Fuente:
    clave: str  # «f1»: así la cita quien redacta
    archivo_id: UUID
    titulo: str
    fecha: date | None
    nombre: str
    texto: str
    contenidos: tuple[tuple[str, str], ...] = ()  # de un ZIP: (nombre, texto) de cada archivo


@dataclass(frozen=True)
class Parrafo:
    texto: str
    fuentes: tuple[str, ...]


@dataclass(frozen=True)
class Seccion:
    titulo: str
    parrafos: tuple[Parrafo, ...]


@dataclass(frozen=True)
class Informe:
    titulo: str
    secciones: tuple[Seccion, ...]
    omitidos: int = 0  # párrafos que no pasaron la verificación

    @property
    def citadas(self) -> tuple[str, ...]:
        """Las fuentes que se usan, en el orden en que aparecen."""
        claves = (c for s in self.secciones for p in s.parrafos for c in p.fuentes)
        return tuple(dict.fromkeys(claves))


_TABLA = re.compile(
    r"^\s*(?:hazme|haz|genera|generame|arma|armame|prepara|preparame|quiero|necesito|dame)"
    r"\s+(?:la\s+|una?\s+)?(?:tabla|excel|consolidado|matriz)\b(?:\s+en\s+excel)?\s*(.*)$",
    re.IGNORECASE,
)
_APOYOS = re.compile(r"\b(evidencias|fuentes|anexos|paquete|zip)\b", re.IGNORECASE)


def pide_tabla(texto: str) -> str | None:
    """De qué es la tabla encargada; None si no es un encargo."""
    hallado = _TABLA.match(texto.strip())
    return None if hallado is None else hallado[1].strip(" .,:;")


_PLANTILLA = re.compile(
    r"\bcon\s+(?:la\s+plantilla|el\s+formato)\s+(?:(?:de|del)\s+)?([^,.;]+)", re.IGNORECASE
)
# Donde acaba el nombre si detrás viene otra cosa sin coma.
_TRAS_EL_NOMBRE = re.compile(r"\s(?=(?:y\s+)?con\s|para\s+(?:mi|una|otra)\s)", re.IGNORECASE)


def pide_plantilla(texto: str) -> tuple[str | None, str]:
    """El nombre de la plantilla pedida y el pedido sin esa mención (RQF-32)."""
    hallado = _PLANTILLA.search(texto)
    if hallado is None:
        return None, texto
    nombre = _TRAS_EL_NOMBRE.split(hallado[1])[0].strip()
    fin = hallado.start(1) + len(hallado[1].split(nombre)[0]) + len(nombre)
    return nombre, (texto[: hallado.start()].rstrip() + texto[fin:]).strip()


def pide_paquete(texto: str) -> bool:
    return bool(_APOYOS.search(texto))


def pide_informe(texto: str) -> str | None:
    """De qué es el informe encargado; None si no es un encargo."""
    hallado = _ENCARGO.match(texto.strip())
    if hallado is None:
        return None
    return _CON_APOYOS.sub("", hallado[1]).strip(" .,:;")


def _limpio(valor: Any, largo: int) -> str:
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.replace("\0", "").split())[:largo].strip()


def _cifras(texto: str) -> set[str]:
    return {c.lstrip("0") or "0" for c in _CIFRAS.findall(_MILES.sub("", texto))}


def _parrafo(crudo: Any, fuentes: dict[str, Fuente]) -> Parrafo | None:
    """Solo con cita que exista y sin cifras que sus fuentes no digan."""
    if not isinstance(crudo, dict) or not isinstance(crudo.get("fuentes"), list):
        return None
    texto = _limpio(crudo.get("texto"), LARGO_DEL_PARRAFO)
    citas = tuple(dict.fromkeys(c for c in crudo["fuentes"] if isinstance(c, str) and c in fuentes))
    if not texto or not citas:
        return None
    dicho = set()
    for f in (fuentes[c] for c in citas):
        fecha = f"{f.fecha.isoformat()} {fecha_legible(f.fecha, 'dia')}" if f.fecha else ""
        dicho |= _cifras(f"{f.titulo} {f.nombre} {fecha} {f.texto}")
    return Parrafo(texto, citas) if _cifras(texto) <= dicho else None


def leer_informe(datos: Any, fuentes: Sequence[Fuente]) -> Informe | None:
    if not isinstance(datos, dict) or not isinstance(datos.get("secciones"), list):
        return None
    conocidas = {f.clave: f for f in fuentes}
    secciones, omitidos = [], 0
    for cruda in datos["secciones"][:MAXIMO_DE_SECCIONES]:
        if not isinstance(cruda, dict) or not isinstance(cruda.get("parrafos"), list):
            continue
        propuestos = cruda["parrafos"][:MAXIMO_DE_PARRAFOS]
        buenos = tuple(p for p in (_parrafo(c, conocidas) for c in propuestos) if p)
        omitidos += len(propuestos) - len(buenos)
        if buenos:
            titulo = _limpio(cruda.get("titulo"), LARGO_DEL_TITULO) or "Sin título"
            secciones.append(Seccion(titulo, buenos))
    if not secciones:
        return None
    titulo = _limpio(datos.get("titulo"), LARGO_DEL_TITULO) or "Informe"
    return Informe(titulo, tuple(secciones), omitidos)


def sin_apoyo(informe: Informe, numeros: Conjunto[int]) -> Informe:
    """Sin los párrafos que el verificador no pudo sostener, contados desde 1."""
    secciones, numero, quitados = [], 0, 0
    for seccion in informe.secciones:
        quedan = []
        for parrafo in seccion.parrafos:
            numero += 1
            if numero in numeros:
                quitados += 1
            else:
                quedan.append(parrafo)
        if quedan:
            secciones.append(replace(seccion, parrafos=tuple(quedan)))
    return replace(informe, secciones=tuple(secciones), omitidos=informe.omitidos + quitados)


def advertencias(afirmaciones: Sequence[Afirmacion], fuentes: Sequence[Fuente]) -> tuple[str, ...]:
    """Lo que las fuentes del informe dicen distinto (AC-10), con el número de cada una."""
    numeros = {f.archivo_id: n for n, f in enumerate(fuentes, 1)}
    asuntos: dict[tuple[str, str], list[Afirmacion]] = {}
    for a in afirmaciones:
        if a.vigencia == "en_contradiccion" and a.archivo_id in numeros:
            asuntos.setdefault((a.asunto, a.atributo), []).append(a)
    avisos = []
    for (asunto, _), dichos in asuntos.items():
        valores = [f"{_legible(a.valor)} [{numeros[a.archivo_id]}]" for a in dichos]
        avisos.append(f"Sobre «{asunto}» las fuentes no coinciden: {' / '.join(valores)}.")
    return tuple(avisos)


def _legible(valor: str) -> str:
    try:
        return fecha_legible(date.fromisoformat(valor), "dia")
    except ValueError:
        return valor
