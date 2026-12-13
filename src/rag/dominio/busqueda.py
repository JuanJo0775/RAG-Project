"""Entender lo que alguien escribe para encontrar un archivo: nombre, fecha y tipo (RQF-24).

Sin IA todavía: cuando el sistema lea el contenido de cada archivo, se buscará también por él.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from rag.dominio.archivo import Guardado, categoria

HORA_LOCAL = timezone(timedelta(hours=-5))  # Colombia, sin cambio de horario
MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]
_CORTOS = [mes[:3] for mes in MESES]
_TIPOS = {
    "foto": "foto",
    "fotos": "foto",
    "imagen": "foto",
    "imagenes": "foto",
    "documento": "documento",
    "documentos": "documento",
    "audio": "audio",
    "audios": "audio",
    "nota": "nota",
    "notas": "nota",
}
# Lo que se dice al pedir algo y no ayuda a encontrarlo.
_RELLENO = {
    "a",
    "archivo",
    "archivos",
    "busca",
    "buscame",
    "buscar",
    "dame",
    "de",
    "del",
    "el",
    "en",
    "envia",
    "enviame",
    "con",
    "favor",
    "fue",
    "hay",
    "hicimos",
    "hizo",
    "la",
    "las",
    "los",
    "me",
    "mi",
    "mis",
    "muestra",
    "muestrame",
    "necesito",
    "por",
    "que",
    "quiero",
    "se",
    "sobre",
    "toda",
    "todas",
    "todo",
    "todos",
    "un",
    "una",
    "ver",
    "y",
}


@dataclass(frozen=True)
class Consulta:
    tipo: str | None = None
    dia: int | None = None
    mes: int | None = None
    anio: int | None = None
    fecha: date | None = None  # «hoy» y «ayer»
    palabras: tuple[str, ...] = ()

    @property
    def vacia(self) -> bool:
        return self == Consulta()


def llano(texto: str) -> str:
    """Sin tildes ni mayúsculas, para comparar."""
    sueltas = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in sueltas if not unicodedata.combining(c))


def fecha_corta(momento: datetime) -> str:
    local = momento.astimezone(HORA_LOCAL)
    return f"{local.day} {_CORTOS[local.month - 1]}"


def _mes(palabra: str, tras_dia: bool) -> int | None:
    if palabra in MESES:
        return MESES.index(palabra) + 1
    # «mar» es marzo solo detrás de un día: suelto, puede ser parte de un nombre.
    return _CORTOS.index(palabra) + 1 if tras_dia and palabra in _CORTOS else None


def interpretar(texto: str, hoy: date) -> Consulta:
    piezas = re.findall(r"[^\s,;¿?¡!«»\"']+", llano(texto))
    tipo: str | None = None
    dia: int | None = None
    mes: int | None = None
    anio: int | None = None
    fecha: date | None = None
    palabras: list[str] = []
    i = 0
    while i < len(piezas):
        pieza = piezas[i]
        salto = 2 if piezas[i + 1 : i + 2] == ["de"] else 1
        siguiente = piezas[i + salto] if i + salto < len(piezas) else ""
        if pieza.isdecimal() and 1 <= int(pieza) <= 31 and _mes(siguiente, True):
            dia = int(pieza)
            i += salto
            continue
        if _mes(pieza, dia is not None):
            mes = _mes(pieza, dia is not None)
            if re.fullmatch(r"20\d\d", siguiente):
                anio = int(siguiente)
                i += salto
        elif pieza in ("hoy", "ayer"):
            fecha = hoy - timedelta(days=pieza == "ayer")
        elif pieza in _TIPOS:
            tipo = _TIPOS[pieza]
        elif pieza not in _RELLENO:
            palabras.append(pieza)
        i += 1
    return Consulta(tipo, dia, mes, anio, fecha, tuple(palabras))


Contenido = Mapping[str, set[UUID]]  # por palabra, los que la dicen por dentro


def formas(palabra: str) -> tuple[str, ...]:
    """La palabra y sus posibles singulares: «talleres» encuentra «taller»."""
    vistas = [palabra]
    if len(palabra) > 4 and palabra.endswith("es"):
        vistas.append(palabra[:-2])
    if len(palabra) > 3 and palabra.endswith("s"):
        vistas.append(palabra[:-1])
    return tuple(vistas)


def _en_fecha(consulta: Consulta, guardado: Guardado) -> bool:
    """El día, mes o año pedidos son los del acontecimiento; si no se sabe, los de llegada."""
    llegada = guardado.fecha.astimezone(HORA_LOCAL).date()
    cuando, precision = guardado.acontecio or llegada, guardado.precision or "dia"
    return (
        consulta.fecha in (None, llegada)  # «hoy» y «ayer» hablan de cuándo se envió
        and (consulta.dia is None or (precision == "dia" and consulta.dia == cuando.day))
        and (consulta.mes is None or (precision != "anio" and consulta.mes == cuando.month))
        and consulta.anio in (None, cuando.year)
    )


def coincide(consulta: Consulta, guardado: Guardado, contenido: Contenido | None = None) -> bool:
    nombres = llano(f"{guardado.nombre}\n{guardado.titulo}")
    return (
        consulta.tipo in (None, categoria(guardado.tipo, guardado.nombre))
        and _en_fecha(consulta, guardado)
        and all(
            any(forma in nombres for forma in formas(palabra))
            or guardado.archivo_id in (contenido or {}).get(palabra, ())
            for palabra in consulta.palabras
        )
    )


def recientes(guardados: Iterable[Guardado]) -> list[Guardado]:
    """Lo último primero."""
    return sorted(guardados, key=lambda g: g.fecha, reverse=True)


def buscar(
    guardados: Iterable[Guardado], consulta: Consulta, contenido: Contenido | None = None
) -> list[Guardado]:
    return recientes(g for g in guardados if coincide(consulta, g, contenido))
