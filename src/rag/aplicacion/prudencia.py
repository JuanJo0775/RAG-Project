"""Lo que se corrige seguido pasa a preguntarse antes de darlo por hecho (RQF-22, DC-07)."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import date
from uuid import UUID, uuid7

from rag.puertos.organizacion import Ficha, Pregunta, Registro

_FIRMES = ("usuario", "envio")  # lo que dijo la persona y la fecha de envío no son una apuesta


def _la_fecha(ficha: Ficha, enviado: date) -> tuple[Ficha, Pregunta] | None:
    if ficha.fecha is None or ficha.fecha_origen in _FIRMES:
        return None
    pregunta = Pregunta(
        uuid7(),
        ficha.fecha.isoformat(),
        None,
        (ficha.archivo_id,),
        "fecha",
        ficha.titulo,
        ficha.precision or "dia",
    )
    return replace(ficha, fecha=enviado, precision="dia", fecha_origen="envio"), pregunta


def _los_temas(ficha: Ficha) -> tuple[Ficha, Pregunta] | None:
    if not ficha.valores:
        return None
    nombres = ", ".join(asignado.entidad.nombre for asignado, _ in ficha.valores)
    propuestos = tuple((replace(a, estado="propuesta", dicho=""), t) for a, t in ficha.valores)
    pregunta = Pregunta(uuid7(), nombres, None, (ficha.archivo_id,), "temas", ficha.titulo)
    return replace(ficha, valores=propuestos), pregunta


def con_prudencia(
    registro: Registro, preguntar: frozenset[str], enviados: Mapping[UUID, date]
) -> Registro:
    """Como mucho una pregunta más, y solo si el envío no pregunta ya otra cosa (AC-19)."""
    if registro.preguntas:
        return registro
    for posicion, ficha in enumerate(registro.fichas):
        cambio = None
        if "fecha" in preguntar:
            cambio = _la_fecha(ficha, enviados[ficha.archivo_id])
        if cambio is None and "temas" in preguntar:
            cambio = _los_temas(ficha)
        if cambio:
            fichas = (*registro.fichas[:posicion], cambio[0], *registro.fichas[posicion + 1 :])
            return replace(registro, fichas=fichas, preguntas=(cambio[1],))
    return registro
