"""RQF-22: lo que se corrige seguido se pregunta antes de aplicarlo (DC-07)."""

from datetime import date
from uuid import uuid7

from rag.aplicacion.prudencia import con_prudencia
from rag.dominio.organizacion import Asignado, Entidad, conviene_preguntar
from rag.puertos.organizacion import Ficha, Pregunta, Registro

ENVIADO = date(2026, 12, 13)
TEMA = Asignado(Entidad(uuid7(), "Cuento", None, "valor"), "confirmada", 1, "")


def _ficha(origen: str = "documento") -> Ficha:
    return Ficha(
        uuid7(), "Taller", "ia", date(2026, 7, 10), "dia", origen, "taller", ((TEMA, "trata"),)
    )


def _prudente(registro: Registro, *tipos: str) -> Registro:
    enviados = {f.archivo_id: ENVIADO for f in registro.fichas}
    return con_prudencia(registro, frozenset(tipos), enviados)


def test_rqf22_hace_falta_mas_del_veinte_por_ciento_de_treinta() -> None:
    assert not conviene_preguntar(6, 30) and conviene_preguntar(7, 30)
    assert not conviene_preguntar(20, 29)  # aún no hay treinta decisiones


def test_rqf22_la_fecha_se_pregunta_antes_de_ponerla_y_una_sola_vez_por_envio() -> None:
    hecho = _prudente(Registro((_ficha(), _ficha())), "fecha")
    primera, segunda = hecho.fichas
    assert (primera.fecha, primera.fecha_origen) == (ENVIADO, "envio")
    assert segunda.fecha == date(2026, 7, 10)
    [pregunta] = hecho.preguntas
    assert (pregunta.tipo, pregunta.dicho, pregunta.antes, pregunta.asunto) == (
        "fecha",
        "2026-07-10",
        "Taller",
        "dia",
    )


def test_rqf22_lo_que_dijo_la_persona_no_se_pregunta() -> None:
    registro = Registro((_ficha("usuario"),))
    assert _prudente(registro, "fecha") == registro


def test_rqf22_los_temas_quedan_propuestos_hasta_que_se_contesta() -> None:
    hecho = _prudente(Registro((_ficha(),)), "temas")
    assert [a.estado for a, _ in hecho.fichas[0].valores] == ["propuesta"]
    assert [(p.tipo, p.dicho) for p in hecho.preguntas] == [("temas", "Cuento")]


def test_rqf22_si_el_envio_ya_pregunta_otra_cosa_no_se_suma_otra() -> None:
    otra = Pregunta(uuid7(), "x", None, (), "version")
    registro = Registro((_ficha(),), preguntas=(otra,))
    assert _prudente(registro, "fecha", "temas") == registro
