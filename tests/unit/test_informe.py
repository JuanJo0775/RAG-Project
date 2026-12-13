"""RQF-31, RQF-33, RQF-34: reconocer el encargo y no dejar pasar nada sin fuente."""

from datetime import date
from uuid import uuid7

from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.informe import Fuente, Parrafo, advertencias, leer_informe, pide_informe, sin_apoyo


def _fuente(clave: str, texto: str) -> Fuente:
    return Fuente(clave, uuid7(), f"Título {clave}", date(2026, 7, 12), f"{clave}.pdf", texto)


PLAN = _fuente("f1", "La evaluación será el 22 de agosto. Cuesta 95.000 pesos.")
ACTA = _fuente("f2", "Se entregaron los boletines a 28 familias.")


def test_se_reconoce_un_encargo_y_queda_de_que_es() -> None:
    assert pide_informe("Hazme el informe de julio con evidencias") == "de julio"
    assert pide_informe("genera un reporte sobre el taller de lectura") == "el taller de lectura"
    assert pide_informe("necesito un resumen de castellano, con las fotos") == "de castellano"
    assert pide_informe("informe de la salida al museo") == "de la salida al museo"
    assert pide_informe("hazme un informe") == ""
    for no in ("las fotos del informe", "¿dónde está el reporte?", "acta de julio", "hazme caso"):
        assert pide_informe(no) is None, no


def _propuesta(*parrafos: tuple[str, list[str]]) -> dict[str, object]:
    return {
        "titulo": "Informe de julio",
        "secciones": [
            {"titulo": "Hechos", "parrafos": [{"texto": t, "fuentes": f} for t, f in parrafos]}
        ],
    }


def test_rqf33_sin_cita_valida_el_parrafo_no_entra() -> None:
    informe = leer_informe(
        _propuesta(
            ("Con fuente.", ["f1"]),
            ("Sin fuente.", []),
            ("Fuente inventada.", ["f9"]),
        ),
        [PLAN, ACTA],
    )
    assert informe is not None and informe.omitidos == 2
    assert informe.secciones[0].parrafos == (Parrafo("Con fuente.", ("f1",)),)


def test_rqf34_una_cifra_que_la_fuente_no_dice_no_pasa() -> None:
    informe = leer_informe(
        _propuesta(
            ("La evaluación es el 22 de agosto y cuesta 95000.", ["f1"]),
            ("La evaluación es el 23 de agosto.", ["f1"]),
            ("Asistieron 28 familias.", ["f2"]),
            ("Asistieron 28 familias.", ["f1"]),
        ),
        [PLAN, ACTA],
    )
    assert informe is not None and informe.omitidos == 2
    assert [p.fuentes for p in informe.secciones[0].parrafos] == [("f1",), ("f2",)]


def test_lo_que_el_verificador_no_apoya_se_quita() -> None:
    informe = leer_informe(_propuesta(("Uno.", ["f1"]), ("Dos.", ["f2"])), [PLAN, ACTA])
    assert informe is not None
    depurado = sin_apoyo(informe, {2})
    assert [p.texto for s in depurado.secciones for p in s.parrafos] == ["Uno."]
    assert depurado.omitidos == 1 and depurado.citadas == ("f1",)
    assert sin_apoyo(informe, {1, 2}).secciones == ()


def test_sin_nada_que_sirva_no_hay_informe() -> None:
    for datos in (None, {}, {"secciones": "no"}, _propuesta(("Sin fuente.", []))):
        assert leer_informe(datos, [PLAN]) is None, datos


def test_ac10_lo_que_no_coincide_se_advierte_con_ambas_fuentes() -> None:
    dichos = [
        Afirmacion("evaluación", "fecha", v, "en_contradiccion", f.archivo_id, f.titulo)
        for v, f in (("2026-08-15", PLAN), ("2026-08-22", ACTA))
    ]
    [aviso] = advertencias(dichos, [PLAN, ACTA])
    assert "evaluación" in aviso and "15 ago 2026 [1]" in aviso and "22 ago 2026 [2]" in aviso
    assert advertencias([dichos[0]], [ACTA]) == ()
