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
