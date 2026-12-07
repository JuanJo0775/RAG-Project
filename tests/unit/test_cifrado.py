"""RNF-29 (ADR-007): nada sale sin cifrar, y solo la clave maestra lo abre."""

import os
from pathlib import Path

import pytest

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.puertos.cifrador import ErrorDeCifrado

MAESTRA = bytes(range(32))
CONTEXTO = b"espacio-1|huella"


def cifrar_en(tmp: Path, contenido: bytes) -> tuple[CifradorAesGcm, bytes, Path]:
    cifrador = CifradorAesGcm(MAESTRA)
    clave = cifrador.nueva_clave(CONTEXTO)
    (tmp / "claro").write_bytes(contenido)
    cifrador.cifrar(tmp / "claro", tmp / "cifrado", clave, CONTEXTO)
    return cifrador, clave, tmp / "cifrado"


@pytest.mark.parametrize("tamano", [0, 1, 3 * 1024 * 1024 + 7])
def test_ida_y_vuelta(tmp_path: Path, tamano: int) -> None:
    contenido = os.urandom(tamano)
    cifrador, clave, cifrado = cifrar_en(tmp_path, contenido)
    cifrador.descifrar(cifrado, tmp_path / "vuelta", clave, CONTEXTO)
    assert (tmp_path / "vuelta").read_bytes() == contenido


def test_lo_cifrado_no_contiene_el_texto_y_cambia_cada_vez(tmp_path: Path) -> None:
    texto = b"informe del taller " * 100
    cifrador, clave, cifrado = cifrar_en(tmp_path, texto)
    cifrador.cifrar(tmp_path / "claro", tmp_path / "otra", clave, CONTEXTO)
    assert b"informe" not in cifrado.read_bytes()
    assert cifrado.read_bytes() != (tmp_path / "otra").read_bytes()


def alterado(ruta: Path) -> Path:
    datos = bytearray(ruta.read_bytes())
    datos[len(datos) // 2] ^= 1
    ruta.write_bytes(bytes(datos))
    return ruta


@pytest.mark.parametrize("caso", ["byte", "maestra", "contexto", "truncado"])
def test_cualquier_cambio_falla_sin_dejar_destino(tmp_path: Path, caso: str) -> None:
    cifrador, clave, cifrado = cifrar_en(tmp_path, b"x" * 100)
    contexto = CONTEXTO
    if caso == "byte":
        alterado(cifrado)
    elif caso == "maestra":
        cifrador = CifradorAesGcm(bytes(32))
    elif caso == "contexto":
        contexto = b"espacio-2|huella"
    else:
        cifrado.write_bytes(cifrado.read_bytes()[:10])
    with pytest.raises(ErrorDeCifrado):
        cifrador.descifrar(cifrado, tmp_path / "vuelta", clave, contexto)
    assert not (tmp_path / "vuelta").exists()


def test_el_nombre_del_objeto_es_estable_y_no_revela_el_contexto() -> None:
    cifrador = CifradorAesGcm(MAESTRA)
    nombre = cifrador.nombre_de_objeto(CONTEXTO)
    assert nombre == cifrador.nombre_de_objeto(CONTEXTO)
    assert nombre != cifrador.nombre_de_objeto(b"espacio-2|huella")
    assert nombre != CifradorAesGcm(bytes(32)).nombre_de_objeto(CONTEXTO)
    assert len(nombre) == 64


def test_la_clave_maestra_debe_medir_32_bytes() -> None:
    with pytest.raises(ValueError, match="32"):
        CifradorAesGcm(b"corta")
