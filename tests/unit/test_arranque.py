import logging
from collections.abc import Iterator
from typing import Any

import pytest
from starlette.testclient import TestClient

import rag.__main__ as arranque


@pytest.fixture(autouse=True)
def entorno_limpio(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for variable in ("RAG_DATABASE_URL", "RAG_HOST", "PORT", "RAG_MIGRAR_AL_ARRANCAR"):
        monkeypatch.delenv(variable, raising=False)
    raiz = logging.getLogger()
    antes, nivel = raiz.handlers[:], raiz.level
    yield
    raiz.handlers[:], raiz.level = antes, nivel


@pytest.fixture
def servidor(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    visto: dict[str, Any] = {}

    def falso(app: Any, **opciones: Any) -> None:
        visto.update(opciones, app=app)

    monkeypatch.setattr("uvicorn.run", falso)
    return visto


@pytest.fixture
def migraciones(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    hechas: list[str] = []
    monkeypatch.setattr(arranque, "migrar", hechas.append)
    return hechas


def test_migrar_sin_url_sale_con_2_y_lo_dice(capsys: pytest.CaptureFixture[str]) -> None:
    assert arranque.main(["migrar"]) == 2
    assert "RAG_DATABASE_URL" in capsys.readouterr().err


def test_configuracion_invalida_sale_con_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PORT", "abc")
    assert arranque.main([]) == 2
    assert "PORT" in capsys.readouterr().err


def test_migrar_aplica_las_migraciones(
    monkeypatch: pytest.MonkeyPatch, migraciones: list[str]
) -> None:
    monkeypatch.setenv("RAG_DATABASE_URL", "postgresql://u@h/d")
    assert arranque.main(["migrar"]) == 0
    assert migraciones == ["postgresql://u@h/d"]


def test_servir_es_lo_predeterminado(
    monkeypatch: pytest.MonkeyPatch, servidor: dict[str, Any], migraciones: list[str]
) -> None:
    monkeypatch.setenv("PORT", "9000")
    assert arranque.main([]) == 0
    assert (servidor["host"], servidor["port"]) == ("127.0.0.1", 9000)
    assert servidor["access_log"] is False
    assert servidor["log_config"] is None
    assert servidor["loop"] == "asyncio:SelectorEventLoop"
    assert migraciones == []
    assert TestClient(servidor["app"]).get("/salud/base").status_code == 503


def test_puede_migrar_al_arrancar(
    monkeypatch: pytest.MonkeyPatch, servidor: dict[str, Any], migraciones: list[str]
) -> None:
    monkeypatch.setenv("RAG_DATABASE_URL", "postgresql://u@h/d")
    monkeypatch.setenv("RAG_MIGRAR_AL_ARRANCAR", "1")
    assert arranque.main(["servir"]) == 0
    assert migraciones == ["postgresql://u@h/d"]
    assert servidor["port"] == 8000


@pytest.mark.parametrize("orden", ["migrar", "servir"])
def test_rnf28_un_fallo_al_migrar_no_filtra_su_texto(
    orden: str,
    monkeypatch: pytest.MonkeyPatch,
    servidor: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    def falla(_: str) -> None:
        raise ValueError('invalid percent-encoded token: "clave-secreta"')

    monkeypatch.setattr(arranque, "migrar", falla)
    monkeypatch.setenv("RAG_DATABASE_URL", "postgresql://u:x@h/d")
    monkeypatch.setenv("RAG_MIGRAR_AL_ARRANCAR", "1")
    assert arranque.main([orden]) == 1
    salida = capsys.readouterr()
    assert "clave-secreta" not in salida.out + salida.err
    assert "ValueError" in salida.out
    assert servidor == {}
