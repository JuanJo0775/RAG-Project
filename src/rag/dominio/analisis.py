"""Qué se hace con cada archivo y cuándo una transcripción es de fiar (C04 §6, AC-12).

La duración se mide en el archivo, no se le cree al modelo. Ante cualquier duda, el audio se queda.
"""

import re
import struct
import wave
from contextlib import suppress
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from rag.dominio.archivo import categoria
from rag.dominio.busqueda import llano

MAXIMO_A_LA_IA = 14 * 1024 * 1024  # la petición admite 20 MB y en base64 crece un tercio
SILENCIO_EN_LOS_EXTREMOS_S = 10.0
HUECO_MAXIMO_S = 60.0
INAUDIBLE_MAXIMO = 0.05
REPETICIONES_MAXIMAS = 5
COINCIDENCIA_MINIMA = 0.90
MARCA_INAUDIBLE = "[inaudible]"

_POR_EXTENSION = {"pdf": "pdf", "docx": "word", "xlsx": "hoja", "csv": "texto", "txt": "texto"}
_POR_EXTENSION["md"] = "texto"


def clase_de(tipo: str, nombre: str) -> str | None:
    """Cómo se lee; None si todavía no se sabe leer."""
    vista = categoria(tipo, nombre)
    if vista == "audio":
        return "audio"
    if vista == "foto":
        return "imagen"
    return _POR_EXTENSION.get(nombre.rsplit(".", 1)[-1].lower())


def _wav(ruta: Path) -> float | None:
    with suppress(wave.Error, EOFError), wave.open(str(ruta), "rb") as audio:
        return audio.getnframes() / audio.getframerate()
    return None


def _ogg(datos: bytes) -> float | None:
    """La última página dice cuántas muestras van; Opus siempre cuenta a 48 kHz."""
    ultima = datos.rfind(b"OggS")
    if ultima < 0 or ultima + 14 > len(datos) or b"OpusHead" not in datos[:200]:
        return None
    muestras = struct.unpack_from("<q", datos, ultima + 6)[0]
    return muestras / 48000 if muestras > 0 else None


def _m4a(datos: bytes) -> float | None:
    inicio = datos.find(b"mvhd")
    if inicio < 0 or inicio + 36 > len(datos):
        return None
    if datos[inicio + 4] == 1:  # versión 1: fechas y duración de 64 bits
        escala, largo = struct.unpack_from(">IQ", datos, inicio + 24)
    else:
        escala, largo = struct.unpack_from(">II", datos, inicio + 16)
    return largo / escala if escala and largo else None


def duracion_de(ruta: Path) -> float | None:
    with ruta.open("rb") as archivo:
        cabecera = archivo.read(12)
    if cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WAVE":
        return _wav(ruta)
    if cabecera[:4] == b"OggS":
        return _ogg(ruta.read_bytes())
    if cabecera[4:8] == b"ftyp":
        return _m4a(ruta.read_bytes())
    return None


@dataclass(frozen=True)
class Segmento:
    inicio: float  # segundos
    fin: float
    texto: str


@dataclass(frozen=True)
class Transcripcion:
    segmentos: tuple[Segmento, ...]
    completa: bool  # el modelo terminó por sí mismo, no por el límite de salida

    @property
    def texto(self) -> str:
        return " ".join(s.texto.strip() for s in self.segmentos if s.texto.strip())


def _palabras(texto: str) -> list[str]:
    return re.findall(r"\w+", llano(texto))


def _cubre(segmentos: tuple[Segmento, ...], duracion: float) -> bool:
    margen = max(SILENCIO_EN_LOS_EXTREMOS_S, duracion * 0.05)
    if segmentos[0].inicio > margen or segmentos[-1].fin < duracion - margen:
        return False
    return all(b.inicio - a.fin <= HUECO_MAXIMO_S for a, b in zip(segmentos, segmentos[1:]))


def _repetida(segmentos: tuple[Segmento, ...]) -> bool:
    seguidas, anterior = 1, ""
    for segmento in segmentos:
        actual = " ".join(_palabras(segmento.texto))
        seguidas = seguidas + 1 if actual and actual == anterior else 1
        if seguidas >= REPETICIONES_MAXIMAS:
            return True
        anterior = actual
    return False


def verificar(primera: Transcripcion, segunda: Transcripcion, duracion: float | None) -> list[str]:
    """Por qué no se puede dar por buena; una lista vacía autoriza a borrar el audio."""
    motivos = []
    if not (primera.completa and segunda.completa):
        motivos.append("cortada")
    palabras = _palabras(primera.texto)
    if not palabras:
        return [*motivos, "vacia"]
    if duracion is None:
        motivos.append("sin_duracion")
    elif not _cubre(primera.segmentos, duracion):
        motivos.append("no_cubre")
    if _repetida(primera.segmentos):
        motivos.append("repetida")
    if primera.texto.lower().count(MARCA_INAUDIBLE) > len(palabras) * INAUDIBLE_MAXIMO:
        motivos.append("ininteligible")
    parecido = SequenceMatcher(None, palabras, _palabras(segunda.texto), autojunk=False).ratio()
    if parecido < COINCIDENCIA_MINIMA:
        motivos.append("no_coincide")
    return motivos
