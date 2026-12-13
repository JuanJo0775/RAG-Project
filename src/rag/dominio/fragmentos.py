"""El texto entendido, en trozos con su lugar para poder citarlo (C03 §6, DR-04).

El lugar sale de las marcas que deja la extracción, así que se calcula al leer y no se guarda.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rag.dominio.busqueda import formas, interpretar, llano

LARGO = 1500
_SIN_FECHA = date(2000, 1, 1)  # aquí solo interesan las palabras
DE_HOJAS = (".xlsx", ".xlsm", ".xls", ".csv", ".ods")

_PAGINA = re.compile(r"\[página (\d+)\]\s*")
_TITULO = re.compile(r"# (.+)")
_DIAPOSITIVA = re.compile(r"Diapositiva (\d+)")
_MINUTO = re.compile(r"\[(\d\d+:\d\d)\] ")


@dataclass(frozen=True)
class Fragmento:
    lugar: str  # «página 3», «hoja Notas», «minuto 03:10»; vacío si es todo uno
    texto: str


def _marca(linea: str, de_hojas: bool) -> str | None:
    titulo = _TITULO.fullmatch(linea.strip())
    if titulo is None:
        return None
    nombre = titulo[1].strip()
    if diapositiva := _DIAPOSITIVA.fullmatch(nombre):
        return f"diapositiva {diapositiva[1]}"
    return f"hoja {nombre}" if de_hojas else f"apartado «{nombre}»"


def _bloques(nombre: str, texto: str) -> list[tuple[str, str]]:
    """Líneas con el lugar que traen marcado; vacío si no hay marca."""
    de_hojas = nombre.lower().endswith(DE_HOJAS)
    lugar = ""
    lineas: list[tuple[str, str]] = []
    # La marca de página puede ir en medio de la línea: se le da la suya.
    for linea in _PAGINA.sub(lambda m: f"\n\f{m[1]}\n", texto).split("\n"):
        if linea.startswith("\f"):
            lugar = f"página {linea[1:]}"
        elif marca := _marca(linea, de_hojas):
            lugar = marca
        elif linea.strip():
            lineas.append((lugar, linea.rstrip()))
    return lineas


def _entre_minutos(lineas: Sequence[str]) -> str:
    tiempos = [m[1] for linea in lineas if (m := _MINUTO.match(linea))]
    if not tiempos:
        return ""
    primero, ultimo = tiempos[0], tiempos[-1]
    return f"minuto {primero}" if primero == ultimo else f"minuto {primero} a {ultimo}"


def partir(nombre: str, texto: str, largo: int = LARGO) -> list[Fragmento]:
    grupos: list[tuple[str, list[str]]] = []
    ocupado = 0
    for lugar, linea in _bloques(nombre, texto):
        for desde in range(0, len(linea), largo):
            trozo = linea[desde : desde + largo]
            if not grupos or grupos[-1][0] != lugar or ocupado + len(trozo) > largo:
                grupos.append((lugar, []))
                ocupado = 0
            grupos[-1][1].append(trozo)
            ocupado += len(trozo) + 1
    partes = []
    for numero, (lugar, lineas) in enumerate(grupos, 1):
        sin_marca = f"parte {numero}" if len(grupos) > 1 else ""
        partes.append(Fragmento(lugar or _entre_minutos(lineas) or sin_marca, "\n".join(lineas)))
    return partes


def mejores(partes: Sequence[Fragmento], consulta: str, cuantos: int) -> list[Fragmento]:
    """Los que más dicen lo pedido; si ninguno lo dice, los primeros."""
    buscadas = [formas(palabra) for palabra in interpretar(consulta, _SIN_FECHA).palabras]

    def puntos(parte: Fragmento) -> int:
        dicho = llano(parte.texto)
        return sum(any(f in dicho for f in grupo) for grupo in buscadas)

    con_algo = [p for p in sorted(partes, key=puntos, reverse=True) if puntos(p)]
    return (con_algo or list(partes))[:cuantos]


def partir_contenidos(
    nombre: str, texto: str, contenidos: Sequence[tuple[str, str]]
) -> list[Fragmento]:
    """Como `partir`; de un ZIP, cada fragmento dice de qué archivo de dentro es (RQF-12)."""
    partes = [
        Fragmento(f"{dentro} · {p.lugar}" if p.lugar else dentro, p.texto)
        for dentro, suyo in contenidos
        for p in partir(dentro, suyo)
    ]
    return partes or partir(nombre, texto)
