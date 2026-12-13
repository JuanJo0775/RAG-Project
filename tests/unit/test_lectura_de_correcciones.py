"""RQF-42: de la corrección se aplica solo lo que cambia (medido con la IA real)."""

from datetime import date

from rag.dominio.correccion import Correccion, leer_correccion, solo_lo_que_cambia
from rag.dominio.organizacion import Valor


def _valor(nombre: str) -> Valor:
    return Valor(nombre, "", "valor", "usuario", 1.0, "")


def test_un_mes_o_un_anio_se_entienden_sin_el_dia() -> None:
    mes = leer_correccion({"fecha": {"valor": "2026-08", "precision": "mes"}})
    anio = leer_correccion({"fecha": {"valor": "2025", "precision": "anio"}})
    assert (mes.fecha, mes.precision) == (date(2026, 8, 1), "mes")
    assert (anio.fecha, anio.precision) == (date(2025, 1, 1), "anio")
    assert leer_correccion({"fecha": {"valor": "2026-08", "precision": "dia"}}).fecha is None


def test_lo_que_la_ia_repite_del_archivo_no_es_un_cambio() -> None:
    dicha = Correccion("Guía", date(2026, 7, 28), "dia", ("Taller",), (_valor("castellano"),))
    temas = {"Castellano": "Asignatura", "Taller": "Acontecimiento"}
    limpia = solo_lo_que_cambia(
        dicha, [("Guía", date(2026, 7, 28), "dia", temas)], "no es del taller"
    )
    assert limpia == Correccion(quitar=("Taller",))


def test_con_varios_archivos_cambia_lo_que_a_alguno_le_falte() -> None:
    dicha = Correccion(fecha=date(2026, 7, 10), precision="dia", poner=(_valor("9B"),))
    actuales = [
        ("a", date(2026, 7, 10), "dia", {"9B": "Grupo"}),
        ("b", date(2026, 7, 11), "dia", {}),
    ]
    assert solo_lo_que_cambia(dicha, actuales, "es del 10, de 9B") == dicha


def test_sin_pedirlo_solo_se_reemplaza_algo_de_la_misma_clase() -> None:
    temas = {"Castellano": "Asignatura", "Taller": "Acontecimiento"}
    museo = Valor("Museo", "Acontecimiento", "acontecimiento", "usuario", 1.0, "")
    dicha = Correccion(quitar=("Castellano", "Taller"), poner=(museo,))
    actuales = [("a", None, None, temas)]
    assert solo_lo_que_cambia(dicha, actuales, "era de la salida al museo").quitar == ("Taller",)
    assert solo_lo_que_cambia(dicha, actuales, "también es del museo").quitar == ()
    negada = solo_lo_que_cambia(dicha, actuales, "es del museo, no de castellano ni del taller")
    assert negada.quitar == ("Castellano", "Taller")
