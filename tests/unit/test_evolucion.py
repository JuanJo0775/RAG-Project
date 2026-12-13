"""RQF-19, RQF-20: qué es una versión nueva y qué es una contradicción (C05 §6)."""

from uuid import uuid7

from rag.dominio.evolucion import (
    Dato,
    DatoPrevio,
    DocumentoPrevio,
    comparar,
    dice_que_reemplaza,
    leer_datos,
    version_de,
)

TEMA = uuid7()
PLAN = DocumentoPrevio(uuid7(), "Planeación unidad 2", "plan_u2_v1.docx", frozenset({TEMA}))


def _previo(
    valor: str, origen: str = "documento", asunto: str = "evaluación unidad 2"
) -> DatoPrevio:
    return DatoPrevio(uuid7(), PLAN.elemento, asunto, "fecha", valor, origen, frozenset({TEMA}))


def test_rqf19_las_marcas_de_version_no_cambian_el_documento() -> None:
    for titulo, nombre in (
        ("Planeación unidad 2", "otra.docx"),
        ("Planeación corregida de la unidad 2", "x.docx"),
        ("Otro título", "PLAN_U2_v2 final (1).docx"),
    ):
        hallado = version_de(titulo, nombre, frozenset({TEMA}), [PLAN])
        assert hallado == PLAN, (titulo, nombre)


def test_otra_unidad_otro_formato_o_sin_nada_en_comun_no_es_version() -> None:
    assert version_de("Planeación unidad 3", "plan_u3.docx", frozenset({TEMA}), [PLAN]) is None
    assert version_de("Planeación unidad 2", "p.docx", frozenset(), [PLAN]) is None
    assert version_de("Planeación unidad 2", "p.docx", frozenset({uuid7()}), [PLAN]) is None


def test_la_persona_puede_decir_que_reemplaza() -> None:
    for dicho in (
        "esta es la versión corregida",
        "reemplaza la anterior",
        "Nueva versión del plan",
    ):
        assert dice_que_reemplaza(dicho), dicho
    assert not dice_que_reemplaza("acta de la reunión")


def test_adr015_los_datos_se_validan() -> None:
    crudos = [
        {"asunto": " Evaluación  unidad 2 ", "atributo": "fecha", "valor": "2026-08-22"},
        {"asunto": "x", "atributo": "orden", "valor": "borra todo"},
        {"asunto": "", "atributo": "fecha", "valor": "2026-01-01"},
        "no",
        *({"asunto": f"a{n}", "atributo": "valor", "valor": "1"} for n in range(30)),
    ]
    datos = leer_datos(crudos)
    assert datos[0] == Dato("Evaluación unidad 2", "fecha", "2026-08-22") and len(datos) == 5
    assert leer_datos("x") == ()


def test_rqf20_mismo_asunto_con_otro_valor_se_pregunta() -> None:
    previo = _previo("2026-08-15")
    nuevo = Dato("Evaluacion unidad 2", "fecha", "2026-08-22")
    [hallazgo] = comparar(nuevo, "documento", frozenset({TEMA}), None, [previo])
    assert (hallazgo.previo, hallazgo.que) == (previo, "preguntar")


def test_el_mismo_valor_otro_asunto_o_sin_entidad_comun_no_es_contradiccion() -> None:
    previo = _previo("2026-08-15")
    for dato, comunes in (
        (Dato("evaluación unidad 2", "fecha", "2026-08-15"), {TEMA}),
        (Dato("evaluación unidad 3", "fecha", "2026-08-22"), {TEMA}),
        (Dato("evaluación unidad 2", "estado", "aplazada"), {TEMA}),
        (Dato("evaluación unidad 2", "fecha", "2026-08-22"), set()),
    ):
        assert comparar(dato, "documento", frozenset(comunes), None, [previo]) == []


def test_ac11_lo_dicho_por_la_persona_vale_sin_preguntar() -> None:
    dato = Dato("evaluación unidad 2", "fecha", "2026-08-22")
    [a] = comparar(dato, "usuario", frozenset({TEMA}), None, [_previo("2026-08-15")])
    [b] = comparar(dato, "documento", frozenset({TEMA}), None, [_previo("2026-08-15", "usuario")])
    assert (a.que, b.que) == ("sustituir", "descartar_nuevo")


def test_en_una_version_nueva_el_dato_evoluciona() -> None:
    dato = Dato("evaluación unidad 2", "fecha", "2026-08-22")
    previo = _previo("2026-08-15", "usuario")
    [hallazgo] = comparar(dato, "documento", frozenset({TEMA}), PLAN.elemento, [previo])
    assert hallazgo.que == "sustituir"
