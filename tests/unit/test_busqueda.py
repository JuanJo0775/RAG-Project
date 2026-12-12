"""RQF-24: una frase se convierte en una consulta por nombre, fecha y tipo."""

from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import uuid7

from rag.dominio.archivo import Guardado
from rag.dominio.busqueda import buscar, interpretar

HOY = date(2026, 12, 11)


def _g(nombre: str, fecha: str, tipo: str = "documento") -> Guardado:
    momento = datetime.fromisoformat(fecha).replace(tzinfo=UTC)
    return Guardado(uuid7(), nombre, tipo, momento, "Ana")


ARCHIVOS = [
    _g("Contrato de Arriendo.pdf", "2026-07-12T15:00:00"),
    _g("foto_3.jpg", "2026-07-12T16:00:00", "foto"),
    _g("acta julio.docx", "2026-05-02T12:00:00"),
    _g("nota.ogg", "2026-12-11T13:00:00", "voz"),
    _g("evaluación.pdf", "2025-07-30T12:00:00"),
    _g("noche.jpg", "2026-07-13T02:00:00", "foto"),  # 12 de julio a las 9 p. m. en Colombia
]


def nombres(texto: str) -> list[str]:
    return [g.nombre for g in buscar(ARCHIVOS, interpretar(texto, HOY))]


def test_rqf24_por_parte_del_nombre_sin_importar_tildes_ni_mayusculas() -> None:
    assert nombres("contrato") == ["Contrato de Arriendo.pdf"]
    assert nombres("EVALUACION") == ["evaluación.pdf"]
    assert nombres("busca el contrato de arriendo por favor") == ["Contrato de Arriendo.pdf"]
    assert nombres("pdf") == ["Contrato de Arriendo.pdf", "evaluación.pdf"]  # lo nuevo primero


def test_rqf24_por_tipo_y_por_fecha_en_hora_local() -> None:
    assert nombres("fotos 12 jul") == ["noche.jpg", "foto_3.jpg"]
    assert nombres("12 de julio") == ["noche.jpg", "foto_3.jpg", "Contrato de Arriendo.pdf"]
    assert nombres("julio 2025") == ["evaluación.pdf"]
    assert nombres("audios de hoy") == ["nota.ogg"]
    assert nombres("mayo") == ["acta julio.docx"]


def test_rqf24_un_mes_abreviado_solo_cuenta_detras_de_un_dia() -> None:
    assert interpretar("mar", HOY).mes is None
    assert interpretar("2 mar", HOY).mes == 3


def test_rqf24_una_frase_sin_criterios_no_es_una_busqueda() -> None:
    assert interpretar("muéstrame mis archivos", HOY).vacia
    assert not interpretar("julio", HOY).vacia


def test_rqf07_una_palabra_vale_si_esta_en_el_nombre_o_en_el_contenido() -> None:
    contenido = {"arriendo": {ARCHIVOS[1].archivo_id}}
    hallados = buscar(ARCHIVOS, interpretar("arriendo", HOY), contenido)
    assert [g.nombre for g in hallados] == ["foto_3.jpg", "Contrato de Arriendo.pdf"]
    assert buscar(ARCHIVOS, interpretar("arriendo mayo", HOY), contenido) == []


def test_rqf24_las_notas_se_piden_por_su_tipo() -> None:
    nota = replace(ARCHIVOS[0], nombre="Reunión.txt", tipo="nota")
    assert buscar([*ARCHIVOS, nota], interpretar("mis notas", HOY)) == [nota]
