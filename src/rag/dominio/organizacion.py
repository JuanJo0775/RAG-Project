"""Qué se acepta de lo que propone la IA y cuándo se reutiliza antes de crear (C05 §5, ADR-015).

Sin entidades repetidas la recuperación es completa: esa regla vive aquí y no en el modelo.
"""

import math
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import date
from difflib import SequenceMatcher
from typing import Any
from uuid import UUID, uuid7

from rag.dominio.busqueda import MESES, llano

CLASES = ("valor", "acontecimiento", "persona", "lugar", "documento")
ORIGENES = ("usuario", "documento", "inferido")
PRECISIONES = ("dia", "mes", "anio")
LARGO_DEL_TITULO = 120
LARGO_DEL_NOMBRE = 60
LARGO_DE_EVIDENCIA = 200
MAXIMO_DE_VALORES = 20  # por elemento
DIMENSIONES_NUEVAS_POR_ENVIO = 3  # contra la fragmentación
ERRATA = 0.87  # «castelano» y «castellano»; una sola letra en una palabra larga
PARECIDO = 0.8  # casi las mismas letras; si uno contiene al otro cuenta aparte
LARGO_PARA_ERRATA = 6  # en lo corto, una letra cambia la palabra


@dataclass(frozen=True)
class Dimension:
    id: UUID
    nombre: str


@dataclass(frozen=True)
class Entidad:
    id: UUID
    nombre: str
    dimension: UUID | None
    clase: str
    alias: tuple[str, ...] = ()


@dataclass(frozen=True)
class Catalogo:
    dimensiones: tuple[Dimension, ...]
    entidades: tuple[Entidad, ...]


@dataclass(frozen=True)
class Valor:
    """Lo que la IA dice de un elemento, ya validado."""

    nombre: str
    dimension: str  # vacío si no propone ninguna
    clase: str
    origen: str
    confianza: float
    evidencia: str


@dataclass(frozen=True)
class Propuesta:
    id: str  # el que se le dio a ese elemento en el pedido
    titulo: str
    fecha: date | None
    precision: str | None
    origen_fecha: str
    valores: tuple[Valor, ...]


@dataclass(frozen=True)
class Asignado:
    entidad: Entidad
    estado: str  # confirmada o propuesta
    confianza: float
    evidencia: str
    dicho: str = ""  # el nombre que se usó, si solo se parece: es la duda que se pregunta


@dataclass(frozen=True)
class Resolucion:
    valores: tuple[Asignado, ...]
    entidades_nuevas: tuple[Entidad, ...]
    dimensiones_nuevas: tuple[Dimension, ...]
    alias_nuevos: tuple[tuple[UUID, str], ...]
    catalogo: Catalogo  # con lo nuevo, para resolver lo siguiente


def _texto(valor: Any, largo: int) -> str:
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.replace("\0", "").split())[:largo].strip()


def _fecha(datos: Any) -> tuple[date | None, str | None, str]:
    if not isinstance(datos, dict):
        return None, None, "inferido"
    precision, origen = datos.get("precision"), datos.get("origen")
    origen = origen if origen in ORIGENES else "inferido"
    try:
        fecha = date.fromisoformat(str(datos.get("valor", "")))
    except ValueError:
        return None, None, origen
    if precision not in PRECISIONES or not 1900 <= fecha.year <= 2100:
        return None, None, origen
    return fecha, precision, origen


def _valor(datos: Any) -> Valor | None:
    if not isinstance(datos, dict) or not (nombre := _texto(datos.get("nombre"), LARGO_DEL_NOMBRE)):
        return None
    clase, origen = datos.get("clase"), datos.get("origen")
    confianza = datos.get("confianza")
    if not isinstance(confianza, int | float) or not math.isfinite(confianza):
        confianza = 0.5
    return Valor(
        nombre,
        _texto(datos.get("dimension"), LARGO_DEL_NOMBRE),
        clase if clase in CLASES else "valor",
        origen if origen in ORIGENES else "inferido",
        min(max(float(confianza), 0.0), 1.0),
        _texto(datos.get("evidencia"), LARGO_DE_EVIDENCIA),
    )


def leer_propuestas(datos: Any, conocidos: Collection[str]) -> list[Propuesta]:
    """Solo de los elementos que se le dieron, una vez cada uno."""
    elementos = datos.get("elementos") if isinstance(datos, dict) else None
    if not isinstance(elementos, list):
        return []
    propuestas: dict[str, Propuesta] = {}
    for crudo in elementos:
        if not isinstance(crudo, dict) or crudo.get("id") not in conocidos:
            continue
        valores = crudo.get("valores")
        leidos = (_valor(v) for v in valores) if isinstance(valores, list) else iter(())
        propuestas[crudo["id"]] = Propuesta(
            crudo["id"],
            _texto(crudo.get("titulo"), LARGO_DEL_TITULO),
            *_fecha(crudo.get("fecha")),
            tuple(v for v in leidos if v)[:MAXIMO_DE_VALORES],
        )
    return list(propuestas.values())


def _numeros(texto: str) -> list[str]:
    return re.findall(r"\d+", texto)


def _parecido(uno: str, otro: str) -> float:
    """0 a 1 entre dos nombres ya normalizados; los números distintos son cosas distintas."""
    if _numeros(uno) != _numeros(otro):
        return 0.0
    letras = SequenceMatcher(None, uno, otro, autojunk=False).ratio()
    palabras, otras = set(uno.split()), set(otro.split())
    raices, otras_raices = {p[:6] for p in palabras}, {p[:6] for p in otras}
    incluidas = raices.issubset(otras_raices) or otras_raices.issubset(raices)
    # «lengua castellana» contiene a «castellano»; «torta de vainilla» no es la de chocolate.
    return max(letras, PARECIDO if incluidas else 0.0)


def _buscar(nombre: str, clase: str, entidades: Sequence[Entidad]) -> tuple[Entidad | None, str]:
    """La entidad que ya sirve y cómo se parece: igual, errata o parecido."""
    buscado = clave(nombre)
    mejor: tuple[float, Entidad] | None = None
    for entidad in entidades:
        for forma in (entidad.nombre, *entidad.alias):
            otra = clave(forma)
            if otra == buscado:
                return entidad, "igual"
            # Dos personas o dos fechas parecidas son dos: solo lo del mismo tipo se compara.
            if entidad.clase != clase:
                continue
            nota = _parecido(buscado, otra)
            if mejor is None or nota > mejor[0]:
                mejor = nota, entidad
    if mejor is None or mejor[0] < PARECIDO:
        return None, ""
    errata = mejor[0] >= ERRATA and len(buscado) >= LARGO_PARA_ERRATA
    return mejor[1], "errata" if errata else "parecido"


def verificar_origen(valor: Valor, dicho: str, leido: str) -> Valor:
    """«Lo dijo la persona» o «está escrito» solo si de verdad aparece (ADR-015, AC-11)."""
    if valor.origen == "inferido":
        return valor
    nombre = llano(valor.nombre)
    if valor.origen == "usuario" and nombre in llano(dicho):
        return valor
    escrito = nombre in llano(leido) or nombre in llano(dicho)
    return replace(valor, origen="documento" if escrito else "inferido")


_GRADOS = (
    "primero", "segundo", "tercero", "cuarto", "quinto", "sexto", "septimo", "octavo", "noveno",
    "decimo", "undecimo",
)  # fmt: skip
_CURSO = re.compile(rf"\b({'|'.join(_GRADOS)}|\d{{1,2}}) ([a-f])\b")


def _curso(hallado: re.Match[str]) -> str:
    grado, letra = hallado.groups()
    return f"{_GRADOS.index(grado) + 1 if grado in _GRADOS else grado}{letra}"


def clave(nombre: str) -> str:
    """Con lo que se comparan dos nombres: sin tildes, mayúsculas, símbolos ni espacios de más.

    «Noveno B», «9 B» y «9°B» son el mismo curso.
    """
    limpio = " ".join(re.sub(r"[^\w\s]|[ºª]", " ", llano(nombre).replace("°", "")).split())
    return _CURSO.sub(_curso, limpio)


def aparece(formas: Sequence[str], texto: str) -> bool:
    """Si el texto (ya sin tildes) trae la palabra propia de alguna forma: la más larga."""
    limpio = clave(texto)
    for forma in formas:
        if not (palabras := clave(forma).split()):
            continue
        propia = max(reversed(palabras), key=len)  # a igual largo, la última: «Boda Gil»
        raiz = propia[:-1] if len(propia) > 5 else propia  # «castellana», «matemática»
        if re.search(rf"\b{re.escape(raiz)}", limpio):
            return True
    return False


def es_copia(valor: Valor, catalogo: Catalogo, envio: str) -> bool:
    """Algo que ya existía y que el envío no menciona: el modelo lo copió de la lista."""
    entidad, como = _buscar(valor.nombre, valor.clase, catalogo.entidades)
    if entidad is None or como == "parecido":
        return False
    return not aparece((valor.nombre, entidad.nombre, *entidad.alias), envio)


def tipo_de_relacion(clase: str, categoria: str) -> str:
    """De la lista cerrada de C01; no se le pregunta a la IA."""
    if clase == "acontecimiento":
        return "es_evidencia_de" if categoria == "foto" else "es_material_de"
    return "pertenece_a" if clase == "valor" else "hace_referencia_a"


def fecha_del_elemento(
    fecha: date | None, precision: str | None, origen: str, enviado: date
) -> tuple[date, str, str]:
    """Sin fecha del acontecimiento queda la de envío, dicha como tal."""
    # «Inferida» e igual a la de envío no dice nada: el modelo solo la copió.
    if fecha and precision and not (origen == "inferido" and fecha == enviado):
        return fecha, precision, origen
    return enviado, "dia", "envio"


def fecha_legible(fecha: date, precision: str | None) -> str:
    mes = MESES[fecha.month - 1]
    if precision == "anio":
        return str(fecha.year)
    if precision == "mes":
        return f"{mes} {fecha.year}"
    return f"{fecha.day} {mes[:3]} {fecha.year}"


def resolver(
    catalogo: Catalogo,
    valores: Sequence[Valor],
    dimensiones_libres: int = DIMENSIONES_NUEVAS_POR_ENVIO,
) -> Resolucion:
    entidades = list(catalogo.entidades)
    dimensiones = {clave(d.nombre): d for d in catalogo.dimensiones}
    asignados: dict[UUID, Asignado] = {}
    nuevas: list[Entidad] = []
    nuevas_dimensiones: list[Dimension] = []
    alias: list[tuple[UUID, str]] = []
    for valor in valores:
        if not clave(valor.nombre):  # solo signos: no hay nada que buscar
            continue
        eje = clave(valor.dimension)
        dicho = valor.origen != "inferido"
        estado = "confirmada" if dicho else "propuesta"
        entidad, como = _buscar(valor.nombre, valor.clase, entidades)
        if como == "errata":
            alias.append((entidad.id, valor.nombre))  # type: ignore[union-attr]
        elif como == "parecido":
            estado = "propuesta"
        duda = valor.nombre if como == "parecido" else ""
        if entidad is None:
            dimension = dimensiones.get(eje) if eje else None
            cabe = len(nuevas_dimensiones) < dimensiones_libres
            if dimension is None and eje and dicho and cabe:
                dimension = Dimension(uuid7(), valor.dimension)
                dimensiones[eje] = dimension
                nuevas_dimensiones.append(dimension)
            destino = dimension.id if dimension else None
            entidad = Entidad(uuid7(), valor.nombre, destino, valor.clase)
            entidades.append(entidad)
            nuevas.append(entidad)
        asignados.setdefault(
            entidad.id, Asignado(entidad, estado, valor.confianza, valor.evidencia, duda)
        )
    con_alias = {e: tuple(a for i, a in alias if i == e) for e, _ in alias}
    despues = Catalogo(
        (*catalogo.dimensiones, *nuevas_dimensiones),
        tuple(
            replace(e, alias=(*e.alias, *con_alias[e.id])) if e.id in con_alias else e
            for e in entidades
        ),
    )
    return Resolucion(
        tuple(asignados.values()),
        tuple(nuevas),
        tuple(nuevas_dimensiones),
        tuple(alias),
        despues,
    )


def se_parecen_casi_igual(uno: str, otro: str) -> bool:
    """Iguales o con una errata; los números distintos son cosas distintas."""
    return uno == otro or (len(uno) >= LARGO_PARA_ERRATA and _parecido(uno, otro) >= ERRATA)


VENTANA_DE_DECISIONES = 30
CORREGIDAS_QUE_AGUANTA = 0.2


def conviene_preguntar(corregidas: int, decisiones: int) -> bool:
    """Más del 20 % de las últimas 30 corregidas: se deja de aplicar solo (RQF-22, DC-07)."""
    return (
        decisiones >= VENTANA_DE_DECISIONES
        and corregidas > CORREGIDAS_QUE_AGUANTA * VENTANA_DE_DECISIONES
    )
