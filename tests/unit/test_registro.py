"""RNF-32: los registros no llevan contenido del usuario."""

import io
import json
import logging
from collections.abc import Iterator

import pytest

from rag.adaptadores.registro import configurar_registro


@pytest.fixture
def salida() -> Iterator[io.StringIO]:
    raiz = logging.getLogger()
    antes, nivel = raiz.handlers[:], raiz.level
    destino = io.StringIO()
    configurar_registro("INFO", destino)
    yield destino
    raiz.handlers[:], raiz.level = antes, nivel


def linea(destino: io.StringIO) -> dict[str, object]:
    registro: dict[str, object] = json.loads(destino.getvalue().strip())
    return registro


def test_escribe_json_con_los_campos_basicos(salida: io.StringIO) -> None:
    logging.getLogger("rag.prueba").info("tarea_terminada")
    registro = linea(salida)
    assert registro["nivel"] == "INFO"
    assert registro["origen"] == "rag.prueba"
    assert registro["evento"] == "tarea_terminada"
    assert str(registro["fecha"]).endswith("+00:00")


def test_solo_pasan_los_extras_permitidos(salida: io.StringIO) -> None:
    logging.getLogger("rag.prueba").info(
        "tarea_terminada",
        extra={"espacio_id": "e1", "tarea": "t1", "duracion_ms": 5, "texto": "privado"},
    )
    registro = linea(salida)
    assert (registro["espacio_id"], registro["tarea"], registro["duracion_ms"]) == ("e1", "t1", 5)
    assert "privado" not in salida.getvalue()


def test_de_una_excepcion_salen_tipo_y_lineas_no_su_texto(salida: io.StringIO) -> None:
    try:
        raise ValueError("el documento decía: privado")
    except ValueError:
        logging.getLogger("rag.prueba").exception("tarea_fallida")
    registro = linea(salida)
    assert registro["excepcion"] == "ValueError"
    assert "test_registro.py" in str(registro["traza"])
    assert "privado" not in salida.getvalue()


def test_los_argumentos_del_mensaje_no_se_interpolan(salida: io.StringIO) -> None:
    logging.getLogger("libreria").info("recibido %s", "privado")
    assert linea(salida)["evento"] == "recibido %s"
    assert "privado" not in salida.getvalue()
