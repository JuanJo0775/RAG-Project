"""Lo que se pide, como consulta estructurada (C03 §4, §5; DR-01, DR-02).

La IA propone; aquí se valida contra lo que existe, se filtra exacto y, si no sale nada, se
afloja de uno en uno diciendo qué.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from rag.dominio.archivo import Guardado, categoria
from rag.dominio.busqueda import HORA_LOCAL, Contenido, formas, interpretar, llano, recientes
from rag.dominio.organizacion import Catalogo, clave

CATEGORIAS = ("foto", "documento", "audio", "nota")
MAXIMO = 8  # entidades o palabras de una frase


@dataclass(frozen=True)
class Solicitud:
    categoria: str | None = None
    entidades: tuple[UUID, ...] = ()
    desde: date | None = None
    hasta: date | None = None
    por_envio: bool = False  # «lo que subí»: cuenta cuándo llegó
    palabras: tuple[str, ...] = ()
    nombres: tuple[str, ...] = ()  # los de sus entidades, para decir con qué se buscó


def _fecha(valor: Any) -> date | None:
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


def _textos(valor: Any) -> list[str]:
    if not isinstance(valor, list):
        return []
    return [" ".join(v.split())[:80] for v in valor if isinstance(v, str) and v.strip()][:MAXIMO]


def leer_solicitud(datos: Any, catalogo: Catalogo) -> Solicitud | None:
    """None si no dice nada que se pueda usar; un nombre que no existe pasa a ser texto."""
    if not isinstance(datos, dict):
        return None
    conocidas: dict[str, UUID] = {}
    llamadas = {e.id: e.nombre for e in catalogo.entidades}
    for entidad in catalogo.entidades:
        for forma in (entidad.nombre, *entidad.alias):
            conocidas.setdefault(clave(forma), entidad.id)
    entidades: list[UUID] = []
    sueltas: list[str] = []
    for nombre in _textos(datos.get("entidades")):
        hallada = conocidas.get(clave(nombre))
        if hallada is None:
            sueltas.append(nombre)
        elif hallada not in entidades:
            entidades.append(hallada)
    crudo = datos.get("texto")
    texto = crudo if isinstance(crudo, str) else ""
    # Las palabras de relleno se quitan como en la búsqueda sin IA.
    palabras = interpretar(" ".join([texto, *sueltas])[:300], date.min.replace(year=2000)).palabras
    desde, hasta = _fecha(datos.get("desde")), _fecha(datos.get("hasta"))
    if desde and hasta and desde > hasta:
        desde, hasta = hasta, desde
    tipo = datos.get("tipo_de_archivo")
    solicitud = Solicitud(
        tipo if tipo in CATEGORIAS else None,
        tuple(entidades),
        desde,
        hasta,
        datos.get("tiempo") == "registro",
        tuple(dict.fromkeys(palabras))[:MAXIMO],
    )
    if solicitud in (Solicitud(), Solicitud(por_envio=True)):
        return None
    return replace(solicitud, nombres=tuple(llamadas[e] for e in solicitud.entidades))


def _periodo(guardado: Guardado, por_envio: bool) -> tuple[date, date]:
    """Los días que puede haber sido: un «julio» sin día coincide con cualquiera de julio."""
    llegada = guardado.fecha.astimezone(HORA_LOCAL).date()
    if por_envio or guardado.acontecio is None:
        return llegada, llegada
    cuando = guardado.acontecio
    if guardado.precision == "anio":
        return date(cuando.year, 1, 1), date(cuando.year, 12, 31)
    if guardado.precision == "mes":
        siguiente = (cuando.replace(day=28) + timedelta(days=4)).replace(day=1)
        return cuando.replace(day=1), siguiente - timedelta(days=1)
    return cuando, cuando


def _exactos(
    guardados: Sequence[Guardado], solicitud: Solicitud, temas: Mapping[UUID, set[UUID]]
) -> list[Guardado]:
    hallados = []
    for guardado in guardados:
        inicio, fin = _periodo(guardado, solicitud.por_envio)
        if (
            solicitud.categoria in (None, categoria(guardado.tipo, guardado.nombre))
            and set(solicitud.entidades) <= temas.get(guardado.archivo_id, set())
            and (solicitud.desde is None or fin >= solicitud.desde)
            and (solicitud.hasta is None or inicio <= solicitud.hasta)
        ):
            hallados.append(guardado)
    return hallados


def _por_texto(
    hallados: list[Guardado],
    solicitud: Solicitud,
    contenido: Contenido,
    parecidos: Sequence[UUID],
) -> list[Guardado]:
    """Los que más dicen lo pedido y los que más se le parecen, fundidos por posiciones (RRF).

    Si nadie lo dice ni se parece, valen los filtros que haya.
    """
    hallados = recientes(hallados)
    if not solicitud.palabras:
        return hallados

    def dice(guardado: Guardado) -> int:
        nombres = llano(f"{guardado.nombre}\n{guardado.titulo}")
        return sum(
            any(forma in nombres for forma in formas(palabra))
            or guardado.archivo_id in contenido.get(palabra, ())
            for palabra in solicitud.palabras
        )

    puntos = {g.archivo_id: dice(g) for g in hallados}
    mejor = max(puntos.values(), default=0)
    textual = [i for i, n in puntos.items() if mejor and n == mejor]
    semantico = [i for i in parecidos if i in puntos]
    nota: dict[UUID, float] = {}
    for orden in (textual, semantico):
        for posicion, archivo in enumerate(orden):
            nota[archivo] = nota.get(archivo, 0.0) + 1 / (60 + posicion)
    if nota:
        con_nota = (g for g in hallados if g.archivo_id in nota)
        return sorted(con_nota, key=lambda g: -nota[g.archivo_id])
    filtrado = solicitud.entidades or solicitud.desde or solicitud.hasta
    return hallados if filtrado else []


def filtrar(
    guardados: Sequence[Guardado],
    solicitud: Solicitud,
    temas: Mapping[UUID, set[UUID]],
    contenido: Contenido,
    parecidos: Sequence[UUID] = (),
) -> tuple[list[Guardado], list[str]]:
    """Lo encontrado, lo vigente primero, y qué filtros hubo que aflojar (RQF-29)."""
    aflojado: list[str] = []
    intento = solicitud
    pasos = (
        ("la fecha", bool(solicitud.desde or solicitud.hasta), {"desde": None, "hasta": None}),
        ("el tema", bool(solicitud.entidades), {"entidades": ()}),
    )
    hallados = _por_texto(_exactos(guardados, intento, temas), intento, contenido, parecidos)
    for nombre, hay, sin in pasos:
        if hallados or not hay:
            continue
        intento = replace(intento, **sin)
        aflojado.append(nombre)
        # Sin ningún criterio saldría todo: eso no es una respuesta.
        if intento in (Solicitud(), Solicitud(por_envio=intento.por_envio)):
            break
        hallados = _por_texto(_exactos(guardados, intento, temas), intento, contenido, parecidos)
    if not hallados:
        return [], []
    return sorted(hallados, key=lambda g: g.anterior), aflojado
