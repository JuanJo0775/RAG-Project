"""El mismo estilo sobrio en Word y PDF, sin atarse a una norma como APA (RQF-31)."""

import re
import struct
import zlib
from contextlib import suppress
from datetime import date
from pathlib import Path
from uuid import uuid7

from docx import Document

from rag.adaptadores.documentos import Word
from rag.dominio.informe import Fuente, Informe, Parrafo, Seccion

PLAN = Fuente("f1", uuid7(), "Plan de la unidad", date(2026, 7, 3), "plan.docx", "")
FOTO = Fuente("f2", uuid7(), "Los niños leyendo", None, "a.png", "")
INFORME = Informe(
    "Informe de julio",
    (
        Seccion("Planificación", (Parrafo("Hubo tres talleres.", ("f1",)),)),
        Seccion("Actividades", (Parrafo("Los niños leyeron.", ("f2",)),)),
    ),
)


def _png(ruta: Path) -> Path:
    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return (
            struct.pack(">I", len(datos))
            + tipo
            + datos
            + struct.pack(">I", zlib.crc32(tipo + datos))
        )

    cabecera = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    pixeles = zlib.compress(b"".join(b"\x00" + b"\x80" * 6 for _ in range(2)))
    ruta.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + trozo(b"IHDR", cabecera)
        + trozo(b"IDAT", pixeles)
        + trozo(b"IEND", b"")
    )
    return ruta


def test_rqf31_el_word_sigue_el_estilo(tmp_path: Path) -> None:
    destino = tmp_path / "i.docx"
    imagenes = {"f2": _png(tmp_path / "a.png")}
    Word().word(INFORME, [PLAN, FOTO], ["Las fechas no coinciden."], imagenes, destino)
    documento = Document(str(destino))
    textos = [p.text for p in documento.paragraphs]
    assert "1 Planificación" in textos and "2 Actividades" in textos
    assert "Figura 1. Los niños leyendo [2]" in textos
    assert "Advertencias" in textos and "Fuentes" in textos
    normal = documento.styles["Normal"]
    assert normal.font.name == "Times New Roman" and normal.font.size.pt == 12
    for nombre in ("Heading 1", "Caption"):
        assert documento.styles[nombre].font.name == "Times New Roman"
    cuerpo = next(p for p in documento.paragraphs if p.text.startswith("Hubo"))
    assert round(cuerpo.paragraph_format.first_line_indent.cm, 2) == 1.27
    pie = documento.sections[0].footer._element.xml
    assert "Informe de julio" in pie and "PAGE" in pie


def test_rqf31_el_pdf_sigue_el_mismo_estilo(tmp_path: Path) -> None:
    destino = tmp_path / "i.pdf"
    imagenes = {"f2": _png(tmp_path / "a.png")}
    Word().pdf(INFORME, [PLAN, FOTO], [], imagenes, destino)
    datos = destino.read_bytes()
    paginas = []
    for flujo in re.findall(rb"stream\n(.*?)\nendstream", datos, re.DOTALL):
        with suppress(zlib.error):
            paginas.append(zlib.decompress(flujo).decode("cp1252", "replace"))
    texto = "\n".join(paginas)
    assert "INFORME DE JULIO" in texto
    assert "(1 Planificación)" in texto and "(Figura 1. Los niños leyendo [2])" in texto
    assert "(Informe de julio)" in texto and "(1)" in texto  # pie con título y página
    assert b"Times" in datos and b"Helvetica" not in datos


def test_rqf31_un_informe_largo_numera_cada_pagina(tmp_path: Path) -> None:
    destino = tmp_path / "largo.pdf"
    parrafo = Parrafo("Una frase del informe que se repite para llenar la hoja. " * 6, ("f1",))
    informe = Informe("Informe largo", (Seccion("Todo", (parrafo,) * 30),))
    Word().pdf(informe, [PLAN], [], {}, destino)
    assert len(re.findall(rb"/Type /Page\b", destino.read_bytes())) > 2
