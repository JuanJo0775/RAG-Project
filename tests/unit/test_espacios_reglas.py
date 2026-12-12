"""RQF-65: cuánto se puede crear y repartir dentro de la asignación."""

from uuid import uuid7

from rag.dominio.espacios import (
    DIAS_DE_PAPELERA,
    motivo_de_borrado,
    motivo_de_creacion,
    motivo_de_tamano,
    motivo_de_vaciado,
    plan_de_reparto,
)

GB = 10**9


def test_rqf65_crear_dentro_de_la_asignacion_y_del_maximo() -> None:
    assert motivo_de_creacion(5 * GB, 2, [], 5 * GB) is None
    assert motivo_de_creacion(5 * GB, 2, [3 * GB], 2 * GB) is None
    assert motivo_de_creacion(5 * GB, 2, [3 * GB, 2 * GB], 1) == "espacios"
    assert motivo_de_creacion(5 * GB, 3, [3 * GB], 3 * GB) == "asignacion"
    assert motivo_de_creacion(5 * GB, 2, [], 0) == "minimo"  # un espacio sin tamaño no sirve


def test_rqf65_redimensionar_no_baja_de_lo_ocupado_ni_pasa_la_asignacion() -> None:
    assert motivo_de_tamano(5 * GB, otros=2 * GB, ocupado=GB, nuevo=3 * GB) is None
    assert motivo_de_tamano(5 * GB, otros=2 * GB, ocupado=GB, nuevo=GB) is None
    assert motivo_de_tamano(5 * GB, otros=2 * GB, ocupado=GB, nuevo=GB - 1) == "ocupado"
    assert motivo_de_tamano(5 * GB, otros=2 * GB, ocupado=GB, nuevo=3 * GB + 1) == "asignacion"


def test_rqf65_una_asignacion_bajada_por_debajo_de_lo_repartido_no_deja_agrandar() -> None:
    assert motivo_de_tamano(4 * GB, otros=2 * GB, ocupado=0, nuevo=3 * GB) == "asignacion"
    assert motivo_de_creacion(4 * GB, 5, [3 * GB, 2 * GB], GB) == "asignacion"


def test_rqf65_motivos_de_borrado() -> None:
    assert motivo_de_borrado("Estudio", "Estudio", False, 2) == "dueno"
    assert motivo_de_borrado("Estudio", "Estudio", True, 1) == "unico"
    assert motivo_de_borrado("Estudio", "Otro", True, 2) == "nombre"
    assert motivo_de_borrado("Estudio", "", True, 2) == "nombre"
    assert motivo_de_borrado("Estudio", "  estudio ", True, 2) is None  # sin mayúsculas ni bordes


def test_rqf65_motivos_de_vaciado_y_vale_con_un_solo_espacio() -> None:
    assert motivo_de_vaciado("Mi espacio", "Mi espacio", False) == "dueno"
    assert motivo_de_vaciado("Mi espacio", "otro", True) == "nombre"
    assert motivo_de_vaciado("Mi espacio", "mi ESPACIO", True) is None
    assert DIAS_DE_PAPELERA == 7


A, B, C = uuid7(), uuid7(), uuid7()


def test_rqf66_el_plan_no_toca_nada_si_cabe() -> None:
    plan = plan_de_reparto([(A, "Personal", 3 * GB, 0)], 5 * GB, 2 * GB)
    assert plan is not None and plan.antes == plan.despues == ((A, "Personal", 3 * GB),)
    assert plan.nuevo == 2 * GB


def test_rqf66_el_plan_reduce_el_de_mas_holgura_lo_justo() -> None:
    espacios = [(A, "a", 2 * GB, GB), (B, "b", 3 * GB, 0)]
    plan = plan_de_reparto(espacios, 5 * GB, GB)
    assert plan is not None
    assert plan.despues == ((A, "a", 2 * GB), (B, "b", 2 * GB))


def test_rqf66_el_plan_nunca_baja_de_lo_ocupado() -> None:
    espacios = [(A, "a", 3 * GB, 2 * GB), (B, "b", 2 * GB, GB)]
    plan = plan_de_reparto(espacios, 5 * GB, 2 * GB)
    assert plan is not None
    assert plan.despues == ((A, "a", 2 * GB), (B, "b", GB))


def test_rqf66_el_plan_es_none_si_no_hay_de_donde_liberar() -> None:
    assert plan_de_reparto([(A, "a", 5 * GB, 5 * GB)], 5 * GB, GB) is None
    assert plan_de_reparto([(A, "a", 5 * GB, 0)], 5 * GB, 5 * GB) is None  # queda un mínimo
    assert plan_de_reparto([(A, "a", 5 * GB, 0)], 5 * GB, 0) is None


def test_rqf66_ningun_espacio_baja_de_500_mb() -> None:
    medio = 5 * 10**8
    assert motivo_de_creacion(5 * GB, 2, [], medio) is None
    assert motivo_de_creacion(5 * GB, 2, [], medio - 1) == "minimo"
    assert motivo_de_tamano(5 * GB, otros=0, ocupado=0, nuevo=medio - 1) == "minimo"
    assert plan_de_reparto([(A, "a", 5 * GB, 0)], 5 * GB, medio - 1) is None
    plan = plan_de_reparto([(A, "a", 5 * GB, 0)], 5 * GB, 5 * GB - medio)
    assert plan is not None and plan.despues == ((A, "a", medio),)
