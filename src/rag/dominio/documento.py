"""El documento que un chat pide armar: qué lleva y cómo se ve (RQF-31, RQF-32, ADR-048).

El contenido y el diseño van aparte; sin `estilo`, el de siempre.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

MAXIMO_DE_BLOQUES = 300
MAXIMO_DE_IMAGENES = 30
MAXIMO_DE_COLUMNAS = 12
MAXIMO_DE_FILAS = 300
LARGO_DE_TEXTO = 20_000
LARGO_DE_CELDA = 2_000
TIPOS = ("seccion", "parrafo", "lista", "tabla", "imagen")
# Los chats suelen numerar ellos: el sistema ya lo hace y saldría dos veces.
_NUMERO_DE_SECCION = re.compile(r"^(\d{1,2}(\.\d{1,2})*[.)]|\d{1,2}(\.\d{1,2})+)\s+")
_ROTULO = re.compile(r"^(tabla|figura|imagen)\s+\d+\s*([.:–-]\s*|$)", re.IGNORECASE)
_DE_FUENTES = ("fuentes", "fuentes consultadas", "referencias")


@dataclass(frozen=True)
class Estilo:
    letra: str = "Times New Roman"
    tamano: int = 12
    interlineado: float = 1.5
    margen_mm: float = 25.4
    sangria_mm: float = 12.7
    justificado: bool = True
    color_titulos: str = "000000"
    numerar: bool = True


POR_DEFECTO = Estilo()


@dataclass(frozen=True)
class Bloque:
    tipo: str
    texto: str = ""
    nivel: int = 1
    elementos: tuple[str, ...] = ()
    columnas: tuple[str, ...] = ()
    filas: tuple[tuple[str, ...], ...] = ()
    archivo: str = ""  # de qué original sale la imagen
    dentro: str = ""  # cuál, si el original es un ZIP o un Word con varias
    leyenda: str = ""


@dataclass(frozen=True)
class Documento:
    titulo: str
    formato: str  # pdf o word
    bloques: tuple[Bloque, ...]
    fuentes: tuple[str, ...] = ()
    estilo: Estilo = POR_DEFECTO
    al_bot: bool = False  # el informe se entrega en el chat; al bot solo si ella lo pide


def _texto(valor: object, largo: int = LARGO_DE_TEXTO) -> str:
    return str(valor if valor is not None else "").strip()[:largo]


def _lista(valor: object) -> list[Any]:
    if valor is None:
        return []
    if not isinstance(valor, list):
        raise ValueError("se esperaba una lista")
    return valor


def _bloque(datos: object) -> Bloque:
    if not isinstance(datos, Mapping) or datos.get("tipo") not in TIPOS:
        raise ValueError("bloque desconocido")
    bloque = Bloque(
        str(datos["tipo"]),
        _texto(datos.get("texto")),
        int(_numero(datos.get("nivel"), 1, 1, 3)),
        tuple(_texto(e) for e in _lista(datos.get("elementos"))),
        tuple(_texto(c, LARGO_DE_CELDA) for c in _lista(datos.get("columnas"))),
        tuple(
            tuple(_texto(c, LARGO_DE_CELDA) for c in _lista(f)) for f in _lista(datos.get("filas"))
        ),
        _texto(datos.get("id"), 64),
        _texto(datos.get("dentro"), 200),
        _texto(datos.get("leyenda"), 300),
    )
    sirve = {
        "seccion": bool(bloque.texto),
        "parrafo": bool(bloque.texto),
        "lista": bool(bloque.elementos),
        "tabla": 0 < len(bloque.columnas) <= MAXIMO_DE_COLUMNAS
        and len(bloque.filas) <= MAXIMO_DE_FILAS,
        "imagen": bool(bloque.archivo),
    }
    if not sirve[bloque.tipo]:
        raise ValueError(f"al bloque {bloque.tipo} le falta o le sobra algo")
    return bloque


def _numero(valor: object, por_defecto: float, menor: float, mayor: float) -> float:
    if valor is None:
        return por_defecto
    return max(menor, min(float(str(valor)), mayor))


def _estilo(datos: object) -> Estilo:
    if datos is None:
        return POR_DEFECTO
    if not isinstance(datos, Mapping):
        raise ValueError("el estilo no sirve")
    base = POR_DEFECTO
    color = str(datos.get("color_titulos") or "").lstrip("#")
    letra = re.sub(r"[^A-Za-z0-9 -]", "", str(datos.get("letra") or ""))[:40].strip()
    valido = re.fullmatch(r"[0-9A-Fa-f]{6}", color)
    return replace(
        base,
        letra=letra or base.letra,
        tamano=int(_numero(datos.get("tamano"), base.tamano, 8, 24)),
        interlineado=_numero(datos.get("interlineado"), base.interlineado, 1.0, 3.0),
        margen_mm=10 * _numero(datos.get("margen_cm"), base.margen_mm / 10, 1.0, 5.0),
        sangria_mm=10 * _numero(datos.get("sangria_cm"), base.sangria_mm / 10, 0.0, 3.0),
        justificado=bool(datos.get("justificado", base.justificado)),
        color_titulos=color.upper() if valido else base.color_titulos,
        numerar=bool(datos.get("numerar_secciones", base.numerar)),
    )


def _sin_repetir(bloques: tuple[Bloque, ...], estilo: Estilo, con_fuentes: bool) -> list[Bloque]:
    """Sin los números, rótulos y lista de fuentes que el sistema pone por su cuenta."""
    limpios: list[Bloque] = []
    sobra = False
    for bloque in bloques:
        if bloque.tipo == "seccion":
            titulo = _NUMERO_DE_SECCION.sub("", bloque.texto)
            sobra = con_fuentes and titulo.lower() in _DE_FUENTES
            if estilo.numerar:
                bloque = replace(bloque, texto=titulo)
        if sobra and bloque.tipo in ("seccion", "parrafo", "lista"):
            continue
        limpios.append(replace(bloque, leyenda=_ROTULO.sub("", bloque.leyenda)))
    return limpios


def leer_documento(datos: Mapping[str, Any]) -> Documento:
    """Levanta ValueError si no hay con qué armarlo."""
    titulo = _texto(datos.get("titulo"), 200)
    bloques = _lista(datos.get("bloques"))
    if not titulo or not 0 < len(bloques) <= MAXIMO_DE_BLOQUES:
        raise ValueError("faltan el título o el contenido")
    leidos = tuple(_bloque(b) for b in bloques)
    if sum(b.tipo == "imagen" for b in leidos) > MAXIMO_DE_IMAGENES:
        raise ValueError("demasiadas imágenes")
    formato = "word" if datos.get("formato") in ("word", "docx") else "pdf"
    fuentes = tuple(_texto(f, 64) for f in _lista(datos.get("fuentes"))[:100])
    estilo = _estilo(datos.get("estilo"))
    al_bot = datos.get("enviar_al_bot") is True
    limpios = tuple(_sin_repetir(leidos, estilo, bool(fuentes)))
    return Documento(titulo, formato, limpios, fuentes, estilo, al_bot)
