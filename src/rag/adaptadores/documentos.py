"""El informe en Word y las tablas en Excel (ADR-013)."""

import logging
from collections.abc import Mapping, Sequence
from pathlib import Path

from docx import Document
from docx.shared import Inches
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
            fecha = f" · {fecha_legible(fuente.fecha, 'dia')}" if fuente.fecha else ""
            linea = f"[{numeros[fuente.clave]}] {fuente.titulo}{fecha} · {fuente.nombre}"
            documento.add_paragraph(_limpio(linea))
        documento.save(str(destino))
