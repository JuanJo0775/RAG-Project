"""AC-11, RQF-30: el mismo dato dicho con o sin su materia y su curso es el mismo asunto."""

from uuid import UUID, uuid7

from rag.dominio.evolucion import Dato, DatoPrevio, asunto_conocido

CASTELLANO, NOVENO, OCTAVO = uuid7(), uuid7(), uuid7()
NOMBRES = {CASTELLANO: ("Castellano",), NOVENO: ("9B", "noveno b"), OCTAVO: ("8A",)}
TEMAS = frozenset({CASTELLANO, NOVENO})


def _previo(asunto: str, atributo: str = "fecha") -> DatoPrevio:
    return DatoPrevio(uuid7(), uuid7(), asunto, atributo, "2026-08-15", "documento", TEMAS)


def _conocido(asunto: str, anterior: str, temas: frozenset[UUID] = TEMAS) -> str:
    return asunto_conocido(Dato(asunto, "fecha", "x"), temas, [_previo(anterior)], NOMBRES)


def test_lo_que_solo_anade_sus_temas_es_el_mismo_asunto() -> None:
    assert _conocido("evaluación unidad 2 Castellano 9B", "evaluación unidad 2") == (
        "evaluación unidad 2"
    )
    assert _conocido("fecha reunión de padres", "reunión de padres de 9B") == (
        "reunión de padres de 9B"
    )


def test_otro_numero_otra_cosa_u_otro_curso_no_se_funden() -> None:
    for nuevo, anterior, temas in (
        ("evaluación unidad 3", "evaluación unidad 2", TEMAS),
        ("entrega unidad 2", "evaluación unidad 2", TEMAS),
        ("evaluación unidad 2 8A", "evaluación unidad 2", frozenset({CASTELLANO, OCTAVO})),
        ("evaluación unidad 2 Castellano", "evaluación unidad 2 9B", TEMAS),
    ):
        assert _conocido(nuevo, anterior, temas) == nuevo, nuevo
