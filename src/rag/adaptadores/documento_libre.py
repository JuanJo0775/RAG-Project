"""Word y PDF de un documento pedido por un chat: tablas, fotos y el estilo que se pida."""

import logging
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from io import BytesIO
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from fpdf import FPDF
from fpdf.enums import Align
from fpdf.fonts import FontFace
from PIL import Image, ImageOps

from rag.adaptadores.texto_de_documento import limpio
from rag.dominio.documento import Bloque, Documento, Estilo

registro = logging.getLogger(__name__)

IMAGENES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff")
LADO_MAXIMO = 1600  # puntos: se ve bien impreso y no infla el archivo
PESO_MAXIMO = 25 * 1024 * 1024
PIXELES_MAXIMOS = 64_000_000  # lo que se abre en memoria no lo dice el peso del archivo
ANCHO_A4, ALTO_A4 = 210.0, 297.0


def preparar_imagen(origen: Path, dentro: str, destino: Path) -> bool:
    """Deja en `destino` un JPEG derecho y de tamaño razonable."""
    try:
        datos = _elegir(origen, dentro)
        if datos is None:
            return False
        with Image.open(BytesIO(datos)) as abierta:
            if abierta.width * abierta.height > PIXELES_MAXIMOS:
                return False
            abierta.draft("RGB", (LADO_MAXIMO, LADO_MAXIMO))  # un JPEG se lee ya reducido
            foto = ImageOps.exif_transpose(abierta).convert("RGB")
            foto.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
            foto.save(destino, "JPEG", quality=85)
    except Exception:  # cada formato falla a su manera ante un archivo dañado
        registro.warning("imagen_ilegible", exc_info=True)
        return False
    return True


def _elegir(origen: Path, dentro: str) -> bytes | None:
    """La imagen: el archivo mismo, o una de las que trae un ZIP o un Word."""
    if not zipfile.is_zipfile(origen):
        return origen.read_bytes() if origen.stat().st_size <= PESO_MAXIMO else None
    with zipfile.ZipFile(origen) as paquete:
        fotos = [i for i in paquete.infolist() if i.filename.lower().endswith(IMAGENES)]
        fotos.sort(key=lambda i: i.filename)
        nombre = dentro.lower().rsplit("/", 1)[-1]
        halladas = [i for i in fotos if i.filename.lower().rsplit("/", 1)[-1] == nombre]
        if dentro.isdigit() and 0 < int(dentro) <= len(fotos):
            halladas = [fotos[int(dentro) - 1]]
        elif not dentro and len(fotos) == 1:
            halladas = fotos
        if not halladas or halladas[0].file_size > PESO_MAXIMO:
            return None
        return paquete.read(halladas[0])


def _numerados(documento: Documento) -> Iterator[tuple[int, Bloque, str]]:
    """Cada bloque con su rótulo: «1.2», «Tabla 1» o «Figura 1»."""
    secciones = [0, 0, 0]
    cuantas = {"tabla": 0, "imagen": 0}
    for posicion, bloque in enumerate(documento.bloques):
        rotulo = ""
        if bloque.tipo == "seccion" and documento.estilo.numerar:
            secciones[bloque.nivel - 1] += 1
            secciones[bloque.nivel :] = [0] * (3 - bloque.nivel)
            rotulo = ".".join(str(max(n, 1)) for n in secciones[: bloque.nivel])
        elif bloque.tipo in cuantas:
            cuantas[bloque.tipo] += 1
            rotulo = f"{'Tabla' if bloque.tipo == 'tabla' else 'Figura'} {cuantas[bloque.tipo]}"
        yield posicion, bloque, rotulo


def _pie(rotulo: str, leyenda: str) -> str:
    return f"{rotulo}. {leyenda}" if leyenda else rotulo


# --- Word -------------------------------------------------------------------------------------


def _letra(estilo: Any, letra: str, tamano: int, color: str, negrita: bool) -> None:
    estilo.font.name = letra
    estilo.font.size = Pt(tamano)
    estilo.font.bold = negrita
    estilo.font.italic = False
    estilo.font.color.rgb = RGBColor.from_string(color)
    letras = estilo.element.rPr.rFonts
    for atributo in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        letras.attrib.pop(qn(f"w:{atributo}"), None)


def _preparar_word(hoja: Any, estilo: Estilo, titulo: str) -> None:
    seccion = hoja.sections[0]
    seccion.page_width, seccion.page_height = Mm(ANCHO_A4), Mm(ALTO_A4)
    for lado in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(seccion, lado, Mm(estilo.margen_mm))
    normal = hoja.styles["Normal"]
    _letra(normal, estilo.letra, estilo.tamano, "000000", False)
    normal.paragraph_format.line_spacing = estilo.interlineado
    normal.paragraph_format.space_after = Pt(4)
    for nombre in ("Heading 1", "Heading 2", "Heading 3"):
        encabezado = hoja.styles[nombre]
        _letra(encabezado, estilo.letra, estilo.tamano, estilo.color_titulos, True)
        encabezado.paragraph_format.space_before = Pt(12)
        encabezado.paragraph_format.space_after = Pt(6)
    pie = seccion.footer.paragraphs[0]
    ancho = seccion.page_width - seccion.left_margin - seccion.right_margin
    pie.paragraph_format.tab_stops.add_tab_stop(ancho, WD_TAB_ALIGNMENT.RIGHT)
    pie.add_run(f"{titulo[:60]}\t").font.size = Pt(10)
    pagina = OxmlElement("w:fldSimple")
    pagina.set(qn("w:instr"), "PAGE")
    pie._p.append(pagina)


def _sombrear(celda: Any) -> None:
    fondo = OxmlElement("w:shd")
    fondo.set(qn("w:val"), "clear")
    fondo.set(qn("w:fill"), "D9D9D9")
    celda._tc.get_or_add_tcPr().append(fondo)


def _tabla_en_word(hoja: Any, bloque: Bloque) -> None:
    tabla = hoja.add_table(rows=1 + len(bloque.filas), cols=len(bloque.columnas))
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    for numero, fila in enumerate((bloque.columnas, *bloque.filas)):
        for columna, celda in enumerate(tabla.rows[numero].cells):
            celda.text = limpio(fila[columna]) if columna < len(fila) else ""
            celda.paragraphs[0].paragraph_format.line_spacing = 1.0
            if numero == 0:
                _sombrear(celda)
                for corrida in celda.paragraphs[0].runs:
                    corrida.font.bold = True


def _centrado(hoja: Any, texto: str) -> Any:
    parrafo = hoja.add_paragraph(limpio(texto))
    parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return parrafo


def _figura_en_word(hoja: Any, ruta: Path, estilo: Estilo) -> None:
    with Image.open(ruta) as foto:
        proporcion = foto.height / foto.width
    ancho = min(ANCHO_A4 - 2 * estilo.margen_mm, 150.0, 170.0 / proporcion)
    hoja.add_picture(str(ruta), width=Mm(ancho))
    hoja.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


def libre_en_word(
    documento: Documento, fuentes: Sequence[str], imagenes: Mapping[int, Path], destino: Path
) -> None:
    estilo = documento.estilo
    hoja = Document()
    _preparar_word(hoja, estilo, limpio(documento.titulo))
    corrida = _centrado(hoja, "").add_run(limpio(documento.titulo).upper())
    corrida.font.size, corrida.font.bold = Pt(estilo.tamano + 2), True
    corrida.font.color.rgb = RGBColor.from_string(estilo.color_titulos)
    for posicion, bloque, rotulo in _numerados(documento):
        if bloque.tipo == "seccion":
            hoja.add_heading(limpio(f"{rotulo} {bloque.texto}".strip()), bloque.nivel)
        elif bloque.tipo == "parrafo":
            parrafo = hoja.add_paragraph(limpio(bloque.texto))
            parrafo.paragraph_format.first_line_indent = Mm(estilo.sangria_mm)
            if estilo.justificado:
                parrafo.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif bloque.tipo == "lista":
            for elemento in bloque.elementos:
                hoja.add_paragraph(limpio(elemento), style="List Bullet")
        elif bloque.tipo == "tabla":
            _tabla_en_word(hoja, bloque)
            _centrado(hoja, _pie(rotulo, bloque.leyenda))
        elif posicion in imagenes:
            _figura_en_word(hoja, imagenes[posicion], estilo)
            _centrado(hoja, _pie(rotulo, bloque.leyenda))
    if fuentes:
        hoja.add_heading("Fuentes", 1)
        for fuente in fuentes:
            hoja.add_paragraph(fuente)
    hoja.save(str(destino))


# --- PDF --------------------------------------------------------------------------------------


def _para_pdf(texto: str) -> str:
    """Las letras de base del PDF son las de Windows: lo demás se marca con «?»."""
    return limpio(texto).encode("cp1252", "replace").decode("cp1252")


def _letra_de_pdf(letra: str) -> str:
    """El PDF trae tres familias: con serifa, sin ella y de ancho fijo."""
    nombre = letra.lower()
    if any(p in nombre for p in ("courier", "mono", "consolas")):
        return "Courier"
    con_serifa = ("times", "georgia", "garamond", "cambria", "roman")
    return "Times" if any(p in nombre for p in con_serifa) else "Helvetica"


class _Hoja(FPDF):
    def __init__(self, estilo: Estilo, titulo: str) -> None:
        super().__init__(format="A4")
        self.core_fonts_encoding = "windows-1252"
        self.estilo, self.letra = estilo, _letra_de_pdf(estilo.letra)
        self._titulo = _para_pdf(titulo)[:60]
        self.set_margins(estilo.margen_mm, estilo.margen_mm, estilo.margen_mm)
        self.set_auto_page_break(True, margin=estilo.margen_mm)
        self.add_page()

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font(self.letra, "", 10)
        self.set_text_color(0, 0, 0)
        self.cell(0, 5, self._titulo)
        self.set_x(self.l_margin)
        self.cell(0, 5, str(self.page_no()), align="R")

    def linea(self, texto: str, tamano: int, estilo: str = "", alineado: str = "L") -> None:
        self.set_font(self.letra, estilo, tamano)
        alto = tamano * 0.3528 * self.estilo.interlineado  # de puntos a milímetros
        self.multi_cell(0, alto, _para_pdf(texto), align=alineado, new_x="LMARGIN", new_y="NEXT")

    def titular(self, texto: str, alineado: str = "L", tamano: int = 0) -> None:
        color = self.estilo.color_titulos
        self.set_text_color(*(int(color[i : i + 2], 16) for i in (0, 2, 4)))
        self.ln(3)
        if self.will_page_break(30):  # un título no se queda solo al pie
            self.add_page()
        self.linea(texto, tamano or self.estilo.tamano, "B", alineado)
        self.ln(2)
        self.set_text_color(0, 0, 0)

    def parrafo(self, texto: str) -> None:
        self.set_font(self.letra, "", self.estilo.tamano)
        alineado = "J" if self.estilo.justificado else "L"
        with (
            self.text_columns(text_align=alineado, line_height=self.estilo.interlineado) as cols,
            cols.paragraph(first_line_indent=self.estilo.sangria_mm, bottom_margin=2) as parrafo,
        ):
            parrafo.write(_para_pdf(texto))

    def tabular(self, bloque: Bloque) -> None:
        self.set_font(self.letra, "", self.estilo.tamano)
        encabezado = FontFace(emphasis="BOLD", fill_color=(217, 217, 217))
        with self.table(headings_style=encabezado, text_align="CENTER") as tabla:
            for fila in (bloque.columnas, *bloque.filas):
                linea = tabla.row()
                for columna in range(len(bloque.columnas)):
                    linea.cell(_para_pdf(fila[columna]) if columna < len(fila) else "")
        self.ln(1)

    def figura(self, ruta: Path) -> None:
        with Image.open(ruta) as foto:
            proporcion = foto.height / foto.width
        ancho = min(self.epw, 150.0, 170.0 / proporcion)
        if self.will_page_break(ancho * proporcion + 12):
            self.add_page()
        self.ln(3)
        self.image(str(ruta), x=Align.C, w=ancho)
        self.ln(2)


def libre_en_pdf(
    documento: Documento, fuentes: Sequence[str], imagenes: Mapping[int, Path], destino: Path
) -> None:
    estilo = documento.estilo
    hoja = _Hoja(estilo, documento.titulo)
    hoja.titular(documento.titulo.upper(), "C", estilo.tamano + 2)
    for posicion, bloque, rotulo in _numerados(documento):
        if bloque.tipo == "seccion":
            hoja.titular(f"{rotulo} {bloque.texto}".strip())
        elif bloque.tipo == "parrafo":
            hoja.parrafo(bloque.texto)
        elif bloque.tipo == "lista":
            for elemento in bloque.elementos:
                hoja.linea(f"• {elemento}", estilo.tamano)
        elif bloque.tipo == "tabla":
            hoja.tabular(bloque)
            hoja.linea(_pie(rotulo, bloque.leyenda), estilo.tamano - 1, "I", "C")
        elif posicion in imagenes:
            hoja.figura(imagenes[posicion])
            hoja.linea(_pie(rotulo, bloque.leyenda), estilo.tamano - 1, "I", "C")
    if fuentes:
        hoja.titular("Fuentes")
        for fuente in fuentes:
            hoja.linea(fuente, estilo.tamano)
    hoja.output(str(destino))
