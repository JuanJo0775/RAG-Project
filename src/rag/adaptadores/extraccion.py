"""Texto de Word, Excel, presentaciones y texto plano, y lo que trae un ZIP, sin IA (C04 §6)."""

import os
import re
import shutil
import struct
import zipfile
import zlib
from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from typing import BinaryIO
from xml.parsers import expat

import docx
import openpyxl  # type: ignore[import-untyped]
import pypdf

MAXIMO_DE_TEXTO = 200_000  # caracteres por archivo: la base gratuita no es infinita
# Un Word o un Excel es un ZIP: poco en disco puede ser enorme al abrirlo (hay 512 MB).
MAXIMO_DESCOMPRIMIDO = 20 * 1024 * 1024  # el XML ocupa varias veces más en memoria
TROZO = 65_536
MAXIMO_DE_PARTES = 2000
MAXIMO_DE_FILAS = 20_000  # entre todas las hojas o tablas, también las vacías
MAXIMO_DE_COLUMNAS = 100
MAXIMO_EN_UN_ZIP = 250 * 1024 * 1024  # de un ZIP se escribe a disco, no a memoria
MAXIMO_DE_PAGINAS = 2000
MAXIMO_DE_TRAMOS = 15  # de un PDF escaneado: cada uno es una llamada del cupo diario
MAXIMO_DE_INTENTOS = 40  # escrituras al partirlo, quepan o no: un PDF no decide cuánto se trabaja
MAXIMO_DE_ARCHIVOS_EN_ZIP = 100
# Solo el nombre canónico, sin ceros delante: cada diapositiva tiene una única forma de llamarse.
_DIAPOSITIVA = re.compile(r"ppt/slides/slide([1-9][0-9]{0,3})\.xml")
MAXIMO_DE_HONDURA = 200
# Una real pesa decenas de KB. El tope va antes de analizar: el lector guarda cada nombre
# distinto de elemento y atributo, y eso ya no se puede frenar desde sus avisos.
MAXIMO_POR_DIAPOSITIVA = 2 * 1024 * 1024


class DocumentoExcesivo(ValueError):
    """Al abrirlo ocuparía demasiado: se conserva sin leer."""


def _peso_real(archivo: BinaryIO, parte: zipfile.ZipInfo, tope: int) -> int:
    """Descomprime por trozos y cuenta: lo que el ZIP declara puede ser mentira."""
    if parte.compress_type == zipfile.ZIP_STORED:
        return parte.compress_size
    if parte.compress_type != zipfile.ZIP_DEFLATED:
        raise DocumentoExcesivo()
    archivo.seek(parte.header_offset)
    cabecera = archivo.read(30)
    largo_nombre, largo_extra = struct.unpack("<HH", cabecera[26:30])
    archivo.seek(largo_nombre + largo_extra, os.SEEK_CUR)
    descompresor = zlib.decompressobj(-zlib.MAX_WBITS)
    pendiente, peso = parte.compress_size, 0
    while pendiente > 0 and not descompresor.eof:
        entrada = archivo.read(min(pendiente, TROZO))
        if not entrada:
            break
        pendiente -= len(entrada)
        while True:
            salida = descompresor.decompress(entrada, TROZO)
            peso += len(salida)
            if peso > tope:
                raise DocumentoExcesivo()
            entrada = descompresor.unconsumed_tail
            if not entrada and len(salida) < TROZO:
                break
    return peso


def _comprobar_tamano(ruta: Path, tope: int = MAXIMO_DESCOMPRIMIDO, medios: bool = True) -> None:
    """Sin `medios` no cuenta la carpeta de imágenes.

    Solo para los lectores propios, que abren partes de nombre fijo fuera de ella.
    """
    with zipfile.ZipFile(ruta) as paquete:
        partes = paquete.infolist()
    # Entradas que comparten octetos harían descomprimir lo mismo miles de veces.
    comprimido = sum(parte.compress_size for parte in partes)
    if len(partes) > MAXIMO_DE_PARTES or comprimido > ruta.stat().st_size:
        raise DocumentoExcesivo()
    total = 0
    try:
        with ruta.open("rb") as archivo:
            for parte in partes:
                if parte.flag_bits & 1:  # con contraseña: no se va a abrir
                    continue
                if not medios and "/media/" in parte.filename:
                    continue
                peso = _peso_real(archivo, parte, tope - total)
                total += peso
                if peso != parte.file_size or total > tope:
                    raise DocumentoExcesivo()
    except struct.error, zlib.error:
        raise DocumentoExcesivo() from None


def abrir_zip(ruta: Path, carpeta: Path) -> list[tuple[str, Path | None]]:
    """Cada archivo que trae, ya fuera del ZIP; None si no se puede abrir sin contraseña."""
    _comprobar_tamano(ruta, MAXIMO_EN_UN_ZIP)
    partes: list[tuple[str, Path | None]] = []
    with zipfile.ZipFile(ruta) as paquete:
        archivos = (p for p in paquete.infolist() if not p.is_dir())
        for numero, parte in enumerate(islice(archivos, MAXIMO_DE_ARCHIVOS_EN_ZIP)):
            # El nombre lo puso quien lo armó: solo sirve para mostrarlo, nunca como ruta.
            nombre = "/".join(t for t in parte.filename.split("/") if t not in ("", ".", ".."))
            if parte.flag_bits & 1:
                partes.append((nombre, None))
                continue
            destino = carpeta / f"parte{numero}"
            with paquete.open(parte) as origen, destino.open("wb") as salida:
                shutil.copyfileobj(origen, salida, TROZO)
            partes.append((nombre, destino))
    return partes


class _Diapositiva:
    """Lee el XML de corrido: cada texto una sola vez, sin armar el árbol en memoria."""

    def __init__(self) -> None:
        self.parrafos: list[str] = []
        self._actual: list[str] = []
        self._hondo = 0
        self._en_texto = False
        self._largo = 0

    def leer(self, datos: bytes) -> list[str]:
        # Sin resolver espacios de nombres: copiaría su dirección, del largo que quieran, en
        # cada elemento. Y con los trozos de texto juntos: cada salto de línea sería uno.
        lector = expat.ParserCreate()
        lector.buffer_text = True
        # Office no usa DTD, y son la puerta de las entidades que se inflan. Lo decide el
        # analizador, no una búsqueda de octetos: en UTF-16 no se verían.
        lector.StartDoctypeDeclHandler = self._rechazar
        lector.StartElementHandler = self._abre
        lector.EndElementHandler = self._cierra
        lector.CharacterDataHandler = self._letras
        lector.Parse(datos, True)
        return self.parrafos

    def _rechazar(self, *_: object) -> None:
        raise DocumentoExcesivo()

    def _abre(self, nombre: str, _: dict[str, str]) -> None:
        self._hondo += 1
        if self._hondo > MAXIMO_DE_HONDURA:
            raise DocumentoExcesivo()
        self._en_texto = nombre.rpartition(":")[2] == "t"

    def _cierra(self, nombre: str) -> None:
        self._hondo -= 1
        self._en_texto = False
        if nombre.rpartition(":")[2] == "p":
            if texto := "".join(self._actual).strip():
                self.parrafos.append(texto)
            self._actual = []

    def _letras(self, letras: str) -> None:
        if self._en_texto and self._largo < MAXIMO_DE_TEXTO:
            self._largo += len(letras)
            self._actual.append(letras)


def _xml(paquete: zipfile.ZipFile, nombre: str) -> list[str]:
    """Los párrafos de una diapositiva."""
    if paquete.getinfo(nombre).file_size > MAXIMO_POR_DIAPOSITIVA:
        raise DocumentoExcesivo()
    return _Diapositiva().leer(paquete.read(nombre))


def _diapositivas(ruta: Path) -> Iterator[str]:
    _comprobar_tamano(ruta, medios=False)
    with zipfile.ZipFile(ruta) as paquete:
        nombres = set(paquete.namelist())
        # ponytail: por el número del archivo; el orden real está en presentation.xml
        numeros = sorted(int(m[1]) for n in nombres if (m := _DIAPOSITIVA.fullmatch(n)))
        for numero in numeros:
            yield f"# Diapositiva {numero}"
            yield from _xml(paquete, f"ppt/slides/slide{numero}.xml")
            notas = f"ppt/notesSlides/notesSlide{numero}.xml"
            if notas in nombres:
                yield from (f"Notas: {linea}" for linea in _xml(paquete, notas))


def _word(ruta: Path) -> Iterator[str]:
    try:
        _comprobar_tamano(ruta)
    except DocumentoExcesivo:
        # Pesa por sus imágenes: se lee solo el texto, sin cargarlas en memoria.
        _comprobar_tamano(ruta, medios=False)
        with zipfile.ZipFile(ruta) as paquete:
            yield from _Diapositiva().leer(paquete.read("word/document.xml"))
        return
    documento = docx.Document(str(ruta))
    yield from (p.text for p in documento.paragraphs if p.text.strip())
    filas = (fila for tabla in documento.tables for fila in tabla.rows)
    for fila in islice(filas, MAXIMO_DE_FILAS):
        # Las celdas que hay, no las que dice abarcar cada una: «fila.cells» las repite.
        celdas = fila._tr.tc_lst[:MAXIMO_DE_COLUMNAS]
        yield " | ".join("".join(celda.itertext()).strip() for celda in celdas)


def _hoja(ruta: Path) -> Iterator[str]:
    _comprobar_tamano(ruta)  # entero: openpyxl abre lo que diga el índice, esté donde esté
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        quedan = MAXIMO_DE_FILAS
        for hoja in libro.worksheets:
            yield f"# {hoja.title}"
            filas = hoja.iter_rows(max_col=MAXIMO_DE_COLUMNAS, values_only=True)
            for fila in islice(filas, quedan):
                quedan -= 1
                if any(valor is not None for valor in fila):
                    yield " | ".join("" if v is None else str(v) for v in fila).rstrip(" |")
            if quedan <= 0:
                return
    finally:
        libro.close()


def _texto(ruta: Path) -> Iterator[str]:
    with ruta.open("rb") as archivo:
        crudo = archivo.read(MAXIMO_DE_TEXTO * 4)
    try:
        yield crudo.decode("utf-8")
    except UnicodeDecodeError:
        yield crudo.decode("latin-1")


def _abrir_pdf(archivo: BinaryIO) -> pypdf.PdfReader:
    lector = pypdf.PdfReader(archivo)  # con el archivo abierto no lo copia entero a memoria
    if lector.is_encrypted and not lector.decrypt(""):
        raise DocumentoExcesivo()
    return lector


def _pdf(ruta: Path) -> Iterator[str]:
    with ruta.open("rb") as archivo:
        lector = _abrir_pdf(archivo)
        for numero, pagina in enumerate(islice(lector.pages, MAXIMO_DE_PAGINAS), 1):
            texto = pagina.extract_text().strip()
            lector.resolved_objects.clear()  # lo leído no se acumula: hay 512 MB
            if texto:
                yield f"[página {numero}] {texto}"


def trocear_pdf(ruta: Path, carpeta: Path, tope: int) -> list[tuple[str, Path]]:
    """Un PDF escaneado, en tramos de páginas que quepan en un pedido (ADR-053)."""
    tramos: list[tuple[str, Path]] = []
    with ruta.open("rb") as archivo:
        lector = _abrir_pdf(archivo)
        paginas = lector.pages
        total = min(len(paginas), MAXIMO_DE_PAGINAS)
        por_tramo = max(1, int(total * tope * 0.8 / ruta.stat().st_size))
        desde = intentos = 0
        while desde < total and len(tramos) < MAXIMO_DE_TRAMOS and intentos < MAXIMO_DE_INTENTOS:
            cuantas = min(por_tramo, total - desde)
            destino = carpeta / f"tramo{len(tramos)}.pdf"
            while True:
                intentos += 1
                escritor = pypdf.PdfWriter()
                for numero in range(desde, desde + cuantas):
                    escritor.add_page(paginas[numero])
                escritor.write(destino)
                if destino.stat().st_size <= tope:
                    tramos.append((f"páginas {desde + 1}-{desde + cuantas}", destino))
                    break
                destino.unlink()
                if cuantas == 1 or intentos >= MAXIMO_DE_INTENTOS:
                    break  # una página que no cabe sola se salta
                cuantas = por_tramo = cuantas // 2
            desde += cuantas
            lector.resolved_objects.clear()  # las imágenes ya escritas no se guardan
    return tramos


LECTORES = {
    "pdf": _pdf,
    "word": _word,
    "hoja": _hoja,
    "texto": _texto,
    "diapositivas": _diapositivas,
}


def extraer_texto(clase: str, ruta: Path) -> str:
    partes: list[str] = []
    total = 0
    for parte in LECTORES[clase](ruta):
        partes.append(parte)
        total += len(parte) + 1
        if total >= MAXIMO_DE_TEXTO:
            break
    return "\n".join(partes)[:MAXIMO_DE_TEXTO]
