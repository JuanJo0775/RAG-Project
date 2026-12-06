"""Registro en JSON sin contenido del usuario (DS-09, RNF-32)."""

import json
import logging
import sys
import traceback
from datetime import UTC, datetime
from typing import TextIO

PERMITIDOS = ("espacio_id", "tarea", "duracion_ms")


class FormateadorJson(logging.Formatter):
    """Escribe la plantilla del mensaje, nunca sus argumentos ni el texto de las excepciones."""

    def format(self, record: logging.LogRecord) -> str:
        datos: dict[str, object] = {
            "fecha": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "nivel": record.levelname,
            "origen": record.name,
            "evento": str(record.msg),
        }
        datos.update({c: record.__dict__[c] for c in PERMITIDOS if c in record.__dict__})
        if record.exc_info and record.exc_info[0]:
            tipo, _, traza = record.exc_info
            datos["excepcion"] = tipo.__name__
            datos["traza"] = [f"{m.filename}:{m.lineno}" for m in traceback.extract_tb(traza)]
        return json.dumps(datos, ensure_ascii=False, default=str)


def configurar_registro(nivel: str, destino: TextIO | None = None) -> None:
    manejador = logging.StreamHandler(destino or sys.stdout)
    manejador.setFormatter(FormateadorJson())
    raiz = logging.getLogger()
    raiz.handlers[:] = [manejador]
    raiz.setLevel(nivel)
