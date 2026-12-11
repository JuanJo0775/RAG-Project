"""El adaptador de rclone contra carpetas locales (remotos `alias`), con el binario real."""

import asyncio
import os
import shutil
from pathlib import Path

import pytest

from rag.adaptadores.rclone import CuentaRclone
from rag.puertos.cuenta import ErrorDeCuenta

RAIZ = Path(__file__).parents[2]


@pytest.fixture
def ejecutable() -> Path:
    candidatos = [os.environ.get("RAG_RCLONE"), str(RAIZ / ".herramientas" / "rclone.exe")]
    for candidato in [*candidatos, shutil.which("rclone")]:
        if candidato and Path(candidato).is_file():
            return Path(candidato)
    if os.environ.get("CI"):
        pytest.fail("en CI hace falta rclone (RAG_RCLONE)")
    pytest.skip("sin rclone: scripts/instalar-rclone.ps1")


def cuenta(tmp: Path, ejecutable: Path, remoto: str = "falsa") -> CuentaRclone:
    (tmp / "nube").mkdir(exist_ok=True)
    config = tmp / "rclone.conf"
    config.write_text(f"[falsa]\ntype = alias\nremote = {(tmp / 'nube').as_posix()}\n")
    return CuentaRclone("falsa", "local", remoto, 10**9, 10**9, ejecutable, config)


def test_subir_bajar_y_borrar(tmp_path: Path, ejecutable: Path) -> None:
    destino = cuenta(tmp_path, ejecutable)
    (tmp_path / "uno").write_bytes(b"primero!")

    async def caso() -> None:
        await destino.subir(tmp_path / "uno", "abc")
        # Mismo tamaño, otro contenido: debe reemplazarlo, no saltárselo.
        (tmp_path / "uno").write_bytes(b"segundo!")
        await destino.subir(tmp_path / "uno", "abc")
        await destino.bajar("abc", tmp_path / "vuelta")
        assert (tmp_path / "vuelta").read_bytes() == b"segundo!"
        await destino.borrar("abc")
        with pytest.raises(ErrorDeCuenta):
            await destino.bajar("abc", tmp_path / "otra")

    asyncio.run(caso())


def test_un_fallo_no_repite_el_texto_de_rclone(tmp_path: Path, ejecutable: Path) -> None:
    rota = cuenta(tmp_path, ejecutable, remoto="no-existe")
    (tmp_path / "uno").write_bytes(b"x")
    with pytest.raises(ErrorDeCuenta) as error:
        asyncio.run(rota.subir(tmp_path / "uno", "abc"))
    assert "no-existe" not in str(error.value)


def test_un_programa_que_no_existe_es_un_fallo_de_la_cuenta(tmp_path: Path) -> None:
    rota = cuenta(tmp_path, tmp_path / "no-hay-rclone")
    with pytest.raises(ErrorDeCuenta):
        asyncio.run(rota.borrar("abc"))


def test_rqf65_borrar_un_objeto_que_ya_no_esta_no_es_un_fallo(
    tmp_path: Path, ejecutable: Path
) -> None:
    destino = cuenta(tmp_path, ejecutable)

    async def caso() -> None:
        await destino.borrar("nunca-existio")  # la depuración se puede repetir sin trabarse
        await destino.borrar("nunca-existio")

    asyncio.run(caso())


def test_rqf65_borrar_en_una_cuenta_rota_si_es_un_fallo(tmp_path: Path, ejecutable: Path) -> None:
    rota = cuenta(tmp_path, ejecutable, remoto="no-existe")
    with pytest.raises(ErrorDeCuenta):
        asyncio.run(rota.borrar("abc"))
