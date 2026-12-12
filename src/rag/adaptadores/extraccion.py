"""Texto de Word, Excel y texto plano, sin IA (C04 §6)."""

from collections.abc import Iterator
from pathlib import Path

import docx
import openpyxl  # type: ignore[import-untyped]

MAXIMO_DE_TEXTO = 200_000  # caracteres por archivo: la base gratuita no es infinita


def _word(ruta: Path) -> Iterator[str]:
    documento = docx.Document(str(ruta))
    yield from (p.text for p in documento.paragraphs if p.text.strip())
    for tabla in documento.tables:
        for fila in tabla.rows:
            yield " | ".join(celda.text.strip() for celda in fila.cells)


def _hoja(ruta: Path) -> Iterator[str]:
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        for hoja in libro.worksheets:
            yield f"# {hoja.title}"
            for fila in hoja.iter_rows(values_only=True):
                if any(valor is not None for valor in fila):
                    yield " | ".join("" if valor is None else str(valor) for valor in fila)
    finally:
        libro.close()


def _texto(ruta: Path) -> Iterator[str]:
    with ruta.open("rb") as archivo:
        crudo = archivo.read(MAXIMO_DE_TEXTO * 4)
    try:
        yield crudo.decode("utf-8")
    except UnicodeDecodeError:
        yield crudo.decode("latin-1")


LECTORES = {"word": _word, "hoja": _hoja, "texto": _texto}


def extraer_texto(clase: str, ruta: Path) -> str:
    partes: list[str] = []
    total = 0
    for parte in LECTORES[clase](ruta):
        partes.append(parte)
        total += len(parte) + 1
        if total >= MAXIMO_DE_TEXTO:
            break
    return "\n".join(partes)[:MAXIMO_DE_TEXTO]
