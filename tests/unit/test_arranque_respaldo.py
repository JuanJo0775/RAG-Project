"""El respaldo es opcional: solo corre cuando se pide, y pide solo lo que necesita."""

import base64
from pathlib import Path
from typing import Any

import pytest

import rag.__main__ as arranque
from rag.respaldo import BaseNoVacia, Resumen

CLAVE = base64.b64encode(bytes(32)).decode()


@pytest.fixture(autouse=True)
def entorno(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for variable in ("RAG_TELEGRAM_TOKEN", "RAG_CUENTAS", "RAG_RCLONE"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("RAG_DATABASE_URL", "postgresql://x")
    monkeypatch.setenv("RAG_CLAVE_MAESTRA", CLAVE)
    monkeypatch.setenv("RAG_RCLONE_CONFIG", str(tmp_path / "rclone.conf"))
    monkeypatch.setattr(arranque, "configurar_registro", lambda _: None)


@pytest.mark.parametrize(("fallidos", "salida"), [(0, 0), (2, 1)])
def test_respaldar_informa_y_falla_si_falta_algo(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    fallidos: int,
    salida: int,
) -> None:
    visto: list[Any] = []

    async def falso(*argumentos: Any) -> Resumen:
        visto.extend(argumentos)
        return Resumen(3, 4, fallidos)

    class SinGuardada:
        def __init__(self, *_: Any) -> None: ...

        async def abrir_vigente(self) -> bool:
            return False

    monkeypatch.setattr(arranque, "respaldar", falso)
    monkeypatch.setattr("rag.composicion.ConfiguracionDeCuentas", SinGuardada)
    assert arranque.main(["respaldar", str(tmp_path / "disco")]) == salida
    texto = capsys.readouterr().out
    assert "3 nuevos" in texto and "4 ya estaban" in texto
    assert visto[3] == tmp_path / "disco"
    assert [c.nombre for c in visto[2]] == ["rag-gmail", "rag-mega", "rag-box"]


def test_restaurar_solo_pide_base_y_clave(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RAG_RCLONE_CONFIG")
    monkeypatch.setattr(arranque, "restaurar", lambda *_: 5)
    assert arranque.main(["restaurar", "disco", "salida"]) == 0
    assert "5" in capsys.readouterr().out

    def ocupada(*_: Any) -> int:
        raise BaseNoVacia("la base de destino ya tiene datos")

    monkeypatch.setattr(arranque, "restaurar", ocupada)
    assert arranque.main(["restaurar", "disco", "salida"]) == 2
    assert "ya tiene datos" in capsys.readouterr().err


@pytest.mark.parametrize("orden", [["respaldar"], ["restaurar", "solo-una"], ["servir", "sobra"]])
def test_las_carpetas_que_faltan_o_sobran_se_dicen(orden: list[str]) -> None:
    assert arranque.main(orden) == 2


def test_sin_clave_maestra_no_arranca(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RAG_CLAVE_MAESTRA")
    assert arranque.main(["respaldar", "disco"]) == 2
