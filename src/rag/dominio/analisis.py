"""Qué se hace con cada archivo y cuándo una transcripción es de fiar (C04 §6, AC-12).

La duración se mide en el archivo, no se le cree al modelo. Ante cualquier duda, el audio se queda.
"""

import math
import re
import struct
import wave
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import pairwise
from mmap import ACCESS_READ, mmap
from pathlib import Path

from rag.dominio.archivo import categoria
from rag.dominio.busqueda import llano
from rag.dominio.cuota import LIMITE_DEL_CANAL

MAXIMO_A_LA_IA = LIMITE_DEL_CANAL  # medido el 2026-12-12: la petición admite 22 MB de archivo
SILENCIO_EN_LOS_EXTREMOS_S = 10.0
HUECO_MAXIMO_S = 60.0
INAUDIBLE_MAXIMO = 0.05
REPETICIONES_MAXIMAS = 5
COINCIDENCIA_MINIMA = 0.90
MARCA_INAUDIBLE = "[inaudible]"
HOLGURA_DE_TIEMPOS_S = 2.0
# Se habla a 2 o 3 palabras por segundo; muy por debajo, falta texto.
PALABRAS_POR_SEGUNDO_MINIMAS = 0.5
AUDIO_CORTO_S = 10.0
VENTANA_S = 60.0  # y en cada minuto, no solo en total
PALABRAS_POR_SEGUNDO_EN_VENTANA = 0.25

_POR_EXTENSION = {"pdf": "pdf", "docx": "word", "xlsx": "hoja", "csv": "texto", "txt": "texto"}
_POR_EXTENSION |= {"md": "texto", "pptx": "diapositivas", "zip": "zip"}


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


def _ogg(datos: mmap) -> float | None:
    """La última página dice cuántas muestras van; Opus siempre cuenta a 48 kHz."""
    ultima = datos.rfind(b"OggS")
    if ultima < 0 or ultima + 14 > len(datos) or datos[:200].find(b"OpusHead") < 0:
        return None
    muestras = struct.unpack_from("<q", datos, ultima + 6)[0]
    return muestras / 48000 if muestras > 0 else None


def _m4a(datos: mmap) -> float | None:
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
        return _sin_copiar(ruta, _ogg)
    if cabecera[4:8] == b"ftyp":
        return _sin_copiar(ruta, _m4a)
    return None


def _sin_copiar(ruta: Path, leer: Callable[[mmap], float | None]) -> float | None:
    """Un audio largo no se carga entero en memoria."""
    with ruta.open("rb") as archivo, mmap(archivo.fileno(), 0, access=ACCESS_READ) as datos:
        return leer(datos)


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


def _con_palabras(segmentos: tuple[Segmento, ...]) -> tuple[Segmento, ...]:
    """Un tramo vacío o que solo dice «[inaudible]» no cubre nada."""
    return tuple(s for s in segmentos if _palabras(s.texto.lower().replace(MARCA_INAUDIBLE, " ")))


def _repartida(segmentos: tuple[Segmento, ...], duracion: float) -> bool:
    """Si cada minuto trae sus palabras; las de un tramo se reparten por lo que dura."""
    for numero in range(int(duracion // VENTANA_S)):
        desde, hasta = numero * VENTANA_S, (numero + 1) * VENTANA_S
        dichas = 0.0
        for s in segmentos:
            largo = max(s.fin - s.inicio, 1.0)
            comun = max(0.0, min(s.fin, hasta) - max(s.inicio, desde))
            dichas += len(_palabras(s.texto)) * comun / largo
        if dichas < VENTANA_S * PALABRAS_POR_SEGUNDO_EN_VENTANA:
            return False
    return True


def _cubre(segmentos: tuple[Segmento, ...], duracion: float) -> bool:
    """Ante un tiempo imposible, desordenado o un tramo enorme, se entiende que no cubre."""
    if not segmentos:
        return False
    for s in segmentos:
        if not (math.isfinite(s.inicio) and math.isfinite(s.fin)):
            return False
        if not 0 <= s.inicio <= s.fin <= duracion + HOLGURA_DE_TIEMPOS_S:
            return False
        if s.fin - s.inicio > HUECO_MAXIMO_S:
            return False
    margen = max(SILENCIO_EN_LOS_EXTREMOS_S, duracion * 0.05)
    if segmentos[0].inicio > margen or segmentos[-1].fin < duracion - margen:
        return False
    return all(
        a.inicio <= b.inicio and b.inicio - a.fin <= HUECO_MAXIMO_S for a, b in pairwise(segmentos)
    )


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
    if duracion is None or not math.isfinite(duracion) or duracion <= 0:
        motivos.append("sin_duracion")
    else:
        utiles = [_con_palabras(t.segmentos) for t in (primera, segunda)]
        if not all(_cubre(tramos, duracion) for tramos in utiles):
            motivos.append("no_cubre")
        densa = len(palabras) >= duracion * PALABRAS_POR_SEGUNDO_MINIMAS
        if duracion > AUDIO_CORTO_S and not (densa and _repartida(utiles[0], duracion)):
            motivos.append("poca_densidad")
    if _repetida(primera.segmentos):
        motivos.append("repetida")
    if primera.texto.lower().count(MARCA_INAUDIBLE) > len(palabras) * INAUDIBLE_MAXIMO:
        motivos.append("ininteligible")
    parecido = SequenceMatcher(None, palabras, _palabras(segunda.texto), autojunk=False).ratio()
    if parecido < COINCIDENCIA_MINIMA:
        motivos.append("no_coincide")
    return motivos
