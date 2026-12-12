"""RQF-16 a RQF-18: validar lo que propone la IA y reutilizar antes de crear (C05 §5)."""

from datetime import date
from uuid import uuid7

from rag.dominio.organizacion import (
    MAXIMO_DE_VALORES,
    Catalogo,
    Dimension,
    Entidad,
    Valor,
    leer_propuestas,
    resolver,
)

ASIGNATURA = Dimension(uuid7(), "Asignatura")
CASTELLANO = Entidad(uuid7(), "Castellano", ASIGNATURA.id, "valor", ("español",))
UNIDAD_1 = Entidad(uuid7(), "Unidad 1", None, "valor", ())
CATALOGO = Catalogo((ASIGNATURA,), (CASTELLANO, UNIDAD_1))


def _valor(nombre: str, dimension: str = "asignatura", origen: str = "usuario") -> Valor:
    return Valor(nombre, dimension, "valor", origen, 0.9, "lo dijo")


def test_rqf17_igual_sin_mayusculas_tildes_ni_espacios_se_reutiliza() -> None:
    for escrito in ("castellano", "  CASTELLANO ", "Espanol"):
        hecho = resolver(CATALOGO, [_valor(escrito)])
        assert [(v.entidad, v.estado) for v in hecho.valores] == [(CASTELLANO, "confirmada")]
        assert hecho.entidades_nuevas == () and hecho.alias_nuevos == ()


def test_rqf17_una_errata_evidente_se_reutiliza_y_queda_como_alias() -> None:
    hecho = resolver(CATALOGO, [_valor("Castelano")])
    assert hecho.valores[0].entidad == CASTELLANO
    assert hecho.alias_nuevos == ((CASTELLANO.id, "Castelano"),)


def test_rqf17_lo_parecido_que_no_es_errata_queda_propuesto_y_no_se_duplica() -> None:
    hecho = resolver(CATALOGO, [_valor("Lengua castellana")])
    assert [(v.entidad, v.estado) for v in hecho.valores] == [(CASTELLANO, "propuesta")]
    assert hecho.entidades_nuevas == ()


def test_los_numeros_distinguen_una_unidad_de_otra() -> None:
    hecho = resolver(CATALOGO, [_valor("Unidad 2", "")])
    assert [e.nombre for e in hecho.entidades_nuevas] == ["Unidad 2"]
    assert hecho.valores[0].entidad != UNIDAD_1


def test_rqf16_lo_nombrado_crea_su_dimension_y_lo_inferido_no() -> None:
    hecho = resolver(CATALOGO, [_valor("9B", "Grupo"), _valor("lectura", "Tema", "inferido")])
    assert [d.nombre for d in hecho.dimensiones_nuevas] == ["Grupo"]
    grupo, lectura = hecho.entidades_nuevas
    assert grupo.dimension == hecho.dimensiones_nuevas[0].id and lectura.dimension is None
    assert [v.estado for v in hecho.valores] == ["confirmada", "propuesta"]


def test_no_mas_de_tres_dimensiones_nuevas_de_una_vez() -> None:
    hecho = resolver(Catalogo((), ()), [_valor(f"v{n}", f"Eje {'abcde'[n]}") for n in range(5)])
    assert len(hecho.dimensiones_nuevas) == 3
    assert [e.dimension for e in hecho.entidades_nuevas][3:] == [None, None]


def test_dos_formas_de_lo_mismo_en_un_envio_son_una_sola_entidad() -> None:
    hecho = resolver(Catalogo((), ()), [_valor("Taller", ""), _valor("TALLER", "")])
    assert len(hecho.entidades_nuevas) == 1 and len(hecho.valores) == 1


def test_rqf16_una_propuesta_bien_formada_se_lee_entera() -> None:
    [propuesta] = leer_propuestas(
        {
            "elementos": [
                {
                    "id": "n1",
                    "titulo": "  Taller de lectura  ",
                    "fecha": {"valor": "2026-07-12", "precision": "dia", "origen": "usuario"},
                    "valores": [
                        {
                            "nombre": "Castellano",
                            "dimension": "Asignatura",
                            "clase": "valor",
                            "origen": "usuario",
                            "confianza": 0.9,
                            "evidencia": "clase de castellano",
                        }
                    ],
                }
            ]
        },
        {"n1"},
    )
    assert (propuesta.id, propuesta.titulo) == ("n1", "Taller de lectura")
    assert (propuesta.fecha, propuesta.precision, propuesta.origen_fecha) == (
        date(2026, 7, 12),
        "dia",
        "usuario",
    )
    assert propuesta.valores[0].nombre == "Castellano"


def test_adr015_lo_que_no_valida_se_descarta() -> None:
    mala = {
        "id": "n1",
        "titulo": "x" * 500,
        "fecha": {"valor": "2026-13-45", "precision": "siglo", "origen": "dios"},
        "valores": [
            {"nombre": "", "clase": "valor"},
            {"nombre": "ok", "clase": "orden", "origen": "raro", "confianza": "alta"},
            *({"nombre": f"e{n}", "clase": "valor"} for n in range(500)),
            "no soy un objeto",
        ],
    }
    [propuesta] = leer_propuestas({"elementos": [mala, {"id": "inventado"}, 7]}, {"n1"})
    assert len(propuesta.titulo) == 120 and propuesta.fecha is None
    primero = propuesta.valores[0]
    assert (primero.nombre, primero.clase, primero.origen, primero.confianza) == (
        "ok",
        "valor",
        "inferido",
        0.5,
    )
    assert len(propuesta.valores) == MAXIMO_DE_VALORES
    assert leer_propuestas({"elementos": "x"}, {"n1"}) == []
    assert leer_propuestas({}, {"n1"}) == []
