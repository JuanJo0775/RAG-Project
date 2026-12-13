"""El informe en Word y PDF, y las tablas en Excel (ADR-013, ADR-034)."""

import logging
from collections.abc import Mapping, Sequence
from pathlib import Path

from docx import Document
from docx.shared import Inches
from fpdf import FPDF
from openpyxl import Workbook  # type: ignore[import-untyped]
from openpyxl.styles import Font  # type: ignore[import-untyped]

from rag.dominio.informe import Fuente, Informe
from rag.dominio.organizacion import fecha_legible
from rag.puertos.informes import Hoja

registro = logging.getLogger(__name__)

FOTOS_POR_SECCION = 3  # el resto va con los originales (C06 §5)
# Los caracteres de control no caben en el XML del documento.
_CONTROL = dict.fromkeys(c for c in range(32) if c not in (9, 10, 13))


def _limpio(texto: str) -> str:
    return texto.translate(_CONTROL)


def _para_pdf(texto: str) -> str:
    """Las letras de base del PDF son las de Windows: lo demás (emojis) se marca con «?»."""
    return _limpio(texto).encode("cp1252", "replace").decode("cp1252")


def _fuente_legible(numero: int, fuente: Fuente) -> str:
    fecha = f" · {fecha_legible(fuente.fecha, 'dia')}" if fuente.fecha else ""
    return f"[{numero}] {fuente.titulo}{fecha} · {fuente.nombre}"


class Word:
    def excel(self, hojas: Sequence[Hoja], destino: Path) -> None:
        libro = Workbook()
        libro.remove(libro.worksheets[0])
        for nombre, encabezados, filas in hojas:
            hoja = libro.create_sheet(nombre)
            for fila in (encabezados, *filas):
                hoja.append([_limpio(str(v)) for v in fila])
            for celda in (c for fila in hoja.iter_rows() for c in fila):
                celda.data_type = "s"  # nada de lo guardado se vuelve fórmula
            for celda in hoja[1]:
                celda.font = Font(bold=True)
            hoja.freeze_panes = "A2"
            for columna in hoja.columns:
                largo = max(len(str(c.value or "")) for c in columna)
                hoja.column_dimensions[columna[0].column_letter].width = min(largo + 2, 60)
        libro.save(destino)

    def word(
        self,
        informe: Informe,
        fuentes: Sequence[Fuente],
        avisos: Sequence[str],
        imagenes: Mapping[str, Path],
        destino: Path,
    ) -> None:
        numeros = {f.clave: n for n, f in enumerate(fuentes, 1)}
        por_clave = {f.clave: f for f in fuentes}
        documento = Document()
        documento.add_heading(_limpio(informe.titulo), 0)
        puestas: set[str] = set()
        for seccion in informe.secciones:
            documento.add_heading(_limpio(seccion.titulo), 1)
            for parrafo in seccion.parrafos:
                marcas = "".join(f"[{numeros[c]}]" for c in parrafo.fuentes)
                documento.add_paragraph(_limpio(f"{parrafo.texto} {marcas}"))
            claves = dict.fromkeys(c for p in seccion.parrafos for c in p.fuentes)
            fotos = [c for c in claves if c in imagenes and c not in puestas]
            for clave in fotos[:FOTOS_POR_SECCION]:
                try:
                    documento.add_picture(str(imagenes[clave]), width=Inches(5))
                except Exception:  # una imagen dañada no debe tumbar el informe
                    registro.warning("imagen_no_insertada", exc_info=True)
                    continue
                pie = f"[{numeros[clave]}] {por_clave[clave].titulo}"
                documento.add_paragraph(_limpio(pie), style="Caption")
                puestas.add(clave)
        if avisos:
            documento.add_heading("Advertencias", 1)
            for aviso in avisos:
                documento.add_paragraph(_limpio(aviso))
        documento.add_heading("Fuentes", 1)
        for fuente in fuentes:
            documento.add_paragraph(_limpio(_fuente_legible(numeros[fuente.clave], fuente)))
        documento.save(str(destino))

    def pdf(
        self,
        informe: Informe,
        fuentes: Sequence[Fuente],
        avisos: Sequence[str],
        imagenes: Mapping[str, Path],
        destino: Path,
    ) -> None:
        numeros = {f.clave: n for n, f in enumerate(fuentes, 1)}
        por_clave = {f.clave: f for f in fuentes}
        hoja = FPDF(format="A4")
        hoja.core_fonts_encoding = "windows-1252"
        hoja.set_auto_page_break(True, margin=18)
        hoja.add_page()

        def escribir(texto: str, tamano: int = 11, estilo: str = "", aire: float = 2) -> None:
            hoja.set_font("Helvetica", estilo, tamano)
            hoja.multi_cell(0, tamano / 2, _para_pdf(texto), new_x="LMARGIN", new_y="NEXT")
            hoja.ln(aire)

        escribir(informe.titulo, 18, "B", 5)
        puestas: set[str] = set()
        for seccion in informe.secciones:
            escribir(seccion.titulo, 14, "B")
            for parrafo in seccion.parrafos:
                marcas = "".join(f"[{numeros[c]}]" for c in parrafo.fuentes)
                escribir(f"{parrafo.texto} {marcas}")
            claves = dict.fromkeys(c for p in seccion.parrafos for c in p.fuentes)
            fotos = [c for c in claves if c in imagenes and c not in puestas]
            for clave in fotos[:FOTOS_POR_SECCION]:
                try:
                    hoja.image(str(imagenes[clave]), w=110, h=110, keep_aspect_ratio=True)
                except Exception:  # una imagen dañada no debe tumbar el informe
                    registro.warning("imagen_no_insertada", exc_info=True)
                    continue
                escribir(f"[{numeros[clave]}] {por_clave[clave].titulo}", 9, "I")
                puestas.add(clave)
        if avisos:
            escribir("Advertencias", 14, "B")
            for aviso in avisos:
                escribir(aviso)
        escribir("Fuentes", 14, "B")
        for fuente in fuentes:
            escribir(_fuente_legible(numeros[fuente.clave], fuente), 10, aire=1)
        hoja.output(str(destino))
