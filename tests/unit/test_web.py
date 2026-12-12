import pytest
from starlette.testclient import TestClient

from rag.adaptadores.web import crear_app


def cliente(disponible: bool, llamadas: list[int]) -> TestClient:
    async def comprobar() -> bool:
        llamadas.append(1)
        return disponible

    return TestClient(crear_app(comprobar))


def test_salud_responde_sin_tocar_la_base() -> None:
    llamadas: list[int] = []
    respuesta = cliente(False, llamadas).get("/salud")
    assert (respuesta.status_code, respuesta.json()) == (200, {"estado": "ok"})
    assert llamadas == []


def test_salud_de_la_base() -> None:
    bien = cliente(True, []).get("/salud/base")
    mal = cliente(False, []).get("/salud/base")
    assert (bien.status_code, bien.json()) == (200, {"estado": "ok"})
    assert (mal.status_code, mal.json()) == (503, {"estado": "sin_base"})


def test_la_base_se_consulta_como_mucho_una_vez_por_periodo() -> None:
    """El estado se recuerda: una ruta pública no debe gastar las horas de Neon (ADR-018)."""
    llamadas: list[int] = []
    ahora = [1000.0]

    async def comprobar() -> bool:
        llamadas.append(1)
        return True

    web = TestClient(crear_app(comprobar, reloj=lambda: ahora[0]))
    for _ in range(3):
        assert web.get("/salud/base").status_code == 200
    assert len(llamadas) == 1
    ahora[0] += 899
    web.get("/salud/base")
    assert len(llamadas) == 1
    ahora[0] += 2
    web.get("/salud/base")
    assert len(llamadas) == 2


@pytest.mark.parametrize(
    ("ruta", "debe_decir"),
    [
        ("/", ['href="/privacidad"', "en construcción"]),
        (
            "/privacidad",
            ["drive.file", "Uso Limitado", "Gemini", "se borra el audio", "sensible", "cifrad"],
        ),
    ],
)
def test_paginas_publicas_sin_tocar_la_base(ruta: str, debe_decir: list[str]) -> None:
    llamadas: list[int] = []
    respuesta = cliente(True, llamadas).get(ruta)
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/html")
    assert all(texto in respuesta.text for texto in debe_decir)
    assert llamadas == []
