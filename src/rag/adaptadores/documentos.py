"""El informe en Word y PDF, y las tablas en Excel (ADR-013, ADR-034)."""

import logging
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor
from fpdf import FPDF
from fpdf.enums import Align
from openpyxl import Workbook  # type: ignore[import-untyped]
from openpyxl.styles import Font  # type: ignore[import-untyped]

from rag.adaptadores.documento_libre import libre_en_pdf, libre_en_word, preparar_imagen
from rag.adaptadores.texto_de_documento import fuente_legible as _fuente_legible
from rag.adaptadores.texto_de_documento import limpio as _limpio
from rag.dominio.documento import Documento
from rag.dominio.informe import Fuente, Informe
from rag.puertos.informes import Hoja

registro = logging.getLogger(__name__)

FOTOS_POR_SECCION = 3  # el resto va con los originales (C06 §5)
# Estilo sobrio y parejo, sin atarse a una norma: A4, margen 2,54 cm, Times 12.
LETRA, LETRA_PDF = "Times New Roman", "Times"
TAMANO, TAMANO_TITULO, TAMANO_PIE = 12, 14, 11
MARGEN, SANGRIA = 25.4, 12.7  # milímetros
LARGO_DEL_PIE = 60


@dataclass(frozen=True, slots=True)
class _Bloque:
    clase: str  # titulo, seccion, parrafo, figura, aviso o fuente
    texto: str
    imagen: Path | None = None


def _para_pdf(texto: str) -> str:
    """Las letras de base del PDF son las de Windows: lo demás (emojis) se marca con «?»."""
    return _limpio(texto).encode("cp1252", "replace").decode("cp1252")


def _bloques(
    informe: Informe,
    fuentes: Sequence[Fuente],
    avisos: Sequence[str],
    imagenes: Mapping[str, Path],
) -> Iterator[_Bloque]:
    """Lo que dice el informe y en qué orden; Word y PDF solo lo dibujan."""
    numeros = {f.clave: n for n, f in enumerate(fuentes, 1)}
    por_clave = {f.clave: f for f in fuentes}
    yield _Bloque("titulo", informe.titulo)
    puestas: set[str] = set()
    for numero, seccion in enumerate(informe.secciones, 1):
        yield _Bloque("seccion", f"{numero} {seccion.titulo}")
        for parrafo in seccion.parrafos:
            marcas = "".join(f"[{numeros[c]}]" for c in parrafo.fuentes)
            yield _Bloque("parrafo", f"{parrafo.texto} {marcas}")
        claves = dict.fromkeys(c for p in seccion.parrafos for c in p.fuentes)
        fotos = [c for c in claves if c in imagenes and c not in puestas]
        for clave in fotos[:FOTOS_POR_SECCION]:
            puestas.add(clave)
            pie = f"{por_clave[clave].titulo} [{numeros[clave]}]"
            yield _Bloque("figura", pie, imagenes[clave])
    if avisos:
        yield _Bloque("seccion", "Advertencias")
        for aviso in avisos:
            yield _Bloque("aviso", aviso)
    yield _Bloque("seccion", "Fuentes")
    for fuente in fuentes:
        yield _Bloque("fuente", _fuente_legible(numeros[fuente.clave], fuente))


def _letra(estilo: Any, tamano: int, **rasgos: bool) -> None:
    """Fija la letra quitando la del tema, que si no manda sobre el nombre."""
    estilo.font.name = LETRA
    estilo.font.size = Pt(tamano)
    estilo.font.color.rgb = RGBColor(0, 0, 0)
    for rasgo, valor in rasgos.items():
        setattr(estilo.font, rasgo, valor)
    letras = estilo.element.rPr.rFonts
    for atributo in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        letras.attrib.pop(qn(f"w:{atributo}"), None)


def _estilo_de_word(documento: Any, titulo: str) -> None:
    seccion = documento.sections[0]
    seccion.page_width, seccion.page_height = Mm(210), Mm(297)
    for lado in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(seccion, lado, Mm(MARGEN))
    normal = documento.styles["Normal"]
    _letra(normal, TAMANO)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    encabezado = documento.styles["Heading 1"]
    _letra(encabezado, TAMANO, bold=True)
    encabezado.paragraph_format.space_before = Pt(12)
    encabezado.paragraph_format.space_after = Pt(6)
    encabezado.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    leyenda = documento.styles["Caption"]
    _letra(leyenda, TAMANO_PIE, italic=True, bold=False)
    leyenda.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _pie_de_pagina(seccion, titulo)


def _pie_de_pagina(seccion: Any, titulo: str) -> None:
    """Título abreviado a la izquierda y número de página a la derecha."""
    pie = seccion.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.LEFT
    ancho = seccion.page_width - seccion.left_margin - seccion.right_margin
    pie.paragraph_format.tab_stops.add_tab_stop(ancho, WD_TAB_ALIGNMENT.RIGHT)
    pie.add_run(f"{titulo[:LARGO_DEL_PIE]}\t").font.size = Pt(10)
    pagina = OxmlElement("w:fldSimple")
    pagina.set(qn("w:instr"), "PAGE")
    pie._p.append(pagina)


def _centrado(documento: Any, texto: str, tamano: int, negrita: bool) -> Any:
    parrafo = documento.add_paragraph()
    parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    parrafo.paragraph_format.space_after = Pt(18)
    letra = parrafo.add_run(texto).font
    letra.size, letra.bold = Pt(tamano), negrita
    return parrafo


class _Hoja(FPDF):
    """Página A4 con los márgenes, la letra y el pie del estilo."""

    def __init__(self, titulo: str) -> None:
        super().__init__(format="A4")
        self.core_fonts_encoding = "windows-1252"
        self._titulo = titulo[:LARGO_DEL_PIE]
        self.set_margins(MARGEN, MARGEN, MARGEN)
        self.set_auto_page_break(True, margin=MARGEN)
        self.add_page()

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font(LETRA_PDF, "", 10)
        self.cell(0, 5, self._titulo)
        self.set_x(self.l_margin)
        self.cell(0, 5, str(self.page_no()), align="R")

    def escribir(
        self,
        texto: str,
        tamano: int,
        estilo: str = "",
        alineado: str = "L",
        antes: float = 0,
        despues: float = 2,
    ) -> None:
        self.ln(antes)
        self.set_font(LETRA_PDF, estilo, tamano)
        self.multi_cell(
            0, tamano / 2, _para_pdf(texto), align=alineado, new_x="LMARGIN", new_y="NEXT"
        )
        self.ln(despues)

    def parrafo(self, texto: str) -> None:
        self.set_font(LETRA_PDF, "", TAMANO)
        with (
            self.text_columns(text_align="J", line_height=1.4) as columnas,
            columnas.paragraph(first_line_indent=SANGRIA, bottom_margin=2) as parrafo,
        ):
            parrafo.write(_para_pdf(texto))


class Word:
    def imagen(self, origen: Path, dentro: str, destino: Path) -> bool:
        return preparar_imagen(origen, dentro, destino)

    def libre(
        self,
        documento: Documento,
        fuentes: Sequence[Fuente],
        imagenes: Mapping[int, Path],
        destino: Path,
    ) -> None:
        listadas = [_limpio(_fuente_legible(n, f)) for n, f in enumerate(fuentes, 1)]
        armar = libre_en_word if documento.formato == "word" else libre_en_pdf
        armar(documento, listadas, imagenes, destino)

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
        documento = Document()
        _estilo_de_word(documento, _limpio(informe.titulo))
        figura = 0
        for bloque in _bloques(informe, fuentes, avisos, imagenes):
            texto = _limpio(bloque.texto)
            if bloque.clase == "titulo":
                _centrado(documento, texto, TAMANO_TITULO, negrita=True).runs[
                    0
                ].font.all_caps = True
            elif bloque.clase == "seccion":
                documento.add_heading(texto, 1)
            elif bloque.imagen:
                try:
                    documento.add_picture(str(bloque.imagen), width=Inches(5))
                except Exception:  # una imagen dañada no debe tumbar el informe
                    registro.warning("imagen_no_insertada", exc_info=True)
                    continue
                documento.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                documento.paragraphs[-1].paragraph_format.first_line_indent = 0
                figura += 1
                documento.add_paragraph(f"Figura {figura}. {texto}", style="Caption")
            else:
                parrafo = documento.add_paragraph(texto)
                if bloque.clase == "parrafo":
                    parrafo.paragraph_format.first_line_indent = Mm(SANGRIA)
                else:
                    parrafo.alignment = WD_ALIGN_PARAGRAPH.LEFT
        documento.save(str(destino))

    def pdf(
        self,
        informe: Informe,
        fuentes: Sequence[Fuente],
        avisos: Sequence[str],
        imagenes: Mapping[str, Path],
        destino: Path,
    ) -> None:
        hoja = _Hoja(_para_pdf(informe.titulo))
        figura = 0
        for bloque in _bloques(informe, fuentes, avisos, imagenes):
            if bloque.clase == "titulo":
                hoja.escribir(bloque.texto.upper(), TAMANO_TITULO, "B", "C", despues=6)
            elif bloque.clase == "seccion":
                if hoja.will_page_break(30):  # un título no se queda solo al pie
                    hoja.add_page()
                hoja.escribir(bloque.texto, TAMANO, "B", antes=3)
            elif bloque.imagen:
                try:
                    hoja.image(str(bloque.imagen), x=Align.C, w=110, h=110, keep_aspect_ratio=True)
                except Exception:  # una imagen dañada no debe tumbar el informe
                    registro.warning("imagen_no_insertada", exc_info=True)
                    continue
                figura += 1
                hoja.escribir(f"Figura {figura}. {bloque.texto}", TAMANO_PIE, "I", "C", antes=1)
            elif bloque.clase == "parrafo":
                hoja.parrafo(bloque.texto)
            else:
                hoja.escribir(bloque.texto, TAMANO, "", "L", despues=1)
        hoja.output(str(destino))
