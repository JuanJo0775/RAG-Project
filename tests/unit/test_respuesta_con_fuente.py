"""RQF-30, R4: un dato se responde con su valor vigente y de dónde sale."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid7

from rag.aplicacion.pantallas_archivos import PantallasDeArchivos
from rag.dominio.consulta_de_datos import Afirmacion, buscar_dato, es_pregunta
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")


def _dato(asunto: str, valor: str, vigencia: str = "vigente", titulo: str = "Plan") -> Afirmacion:
    return Afirmacion(asunto, "fecha", valor, vigencia, uuid7(), titulo)


UNIDAD2 = _dato("evaluación unidad 2", "2026-08-22", titulo="Circular")
ANTES = _dato("evaluación unidad 2", "2026-08-15", "sustituida")
UNIDAD3 = _dato("evaluación unidad 3", "2026-09-30")


def test_se_reconoce_una_pregunta_por_un_dato() -> None:
    for si in ("¿Cuándo es la evaluación?", "cuando es la entrega", "cuánto cuesta la torta?"):
        assert es_pregunta(si), si
    for no in ("las fotos del taller", "acta de julio", "que subí ayer"):
        assert not es_pregunta(no), no


def test_se_responde_lo_vigente_del_mismo_asunto() -> None:
    hallado = buscar_dato("¿cuándo es la evaluación de la unidad 2?", [ANTES, UNIDAD3, UNIDAD2])
    assert hallado is not None
    assert hallado.vigentes == (UNIDAD2,) and hallado.anteriores == (ANTES,)


def test_sin_un_asunto_que_coincida_no_se_inventa() -> None:
    for pregunta in ("¿cuándo es la reunión?", "¿cuándo es la evaluación de la unidad 5?"):
        assert buscar_dato(pregunta, [UNIDAD2, UNIDAD3]) is None, pregunta


def _preguntar(texto: str, *datos: Afirmacion) -> CanalFalso:
    catalogo, canal = CatalogoFalso(), CanalFalso()
    catalogo.datos = list(datos)
    pantallas = PantallasDeArchivos(catalogo, canal, RelojFalso())
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, texto, datetime.now(UTC))
    asyncio.run(pantallas.buscar(PERSONA, mensaje, texto))
    return canal


def test_rqf30_la_respuesta_cita_la_fuente_y_deja_verla() -> None:
    canal = _preguntar("¿cuándo es la evaluación unidad 2?", UNIDAD2, ANTES)
    [(_, texto)] = canal.nuevos
    assert "22 ago 2026" in texto and "Circular" in texto and "Antes: 15 ago 2026" in texto
    assert f"ver:{UNIDAD2.archivo_id.hex}" in canal.botones["100"]


def test_dos_fuentes_que_no_coinciden_se_muestran_las_dos() -> None:
    una = _dato("evaluación unidad 2", "2026-08-15", "en_contradiccion")
    otra = _dato("evaluación unidad 2", "2026-08-22", "en_contradiccion", "Circular")
    [(_, texto)] = _preguntar("cuándo es la evaluación unidad 2", una, otra).nuevos
    assert "no coinciden" in texto and "15 ago 2026" in texto and "22 ago 2026" in texto


def test_una_pregunta_sin_dato_sigue_siendo_una_busqueda() -> None:
    [(_, texto)] = _preguntar("¿cuándo es la reunión?", UNIDAD2).nuevos
    assert "No encontré" in texto
