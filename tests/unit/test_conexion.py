"""Conectar una IA desde el bot y llevar las fuentes en un archivo (RQF-37)."""

import pytest

from rag.aplicacion.acceso_externo import destino_aceptable
from rag.aplicacion.pantallas_conexion import tema_para_ia


@pytest.mark.parametrize(
    ("escrito", "tema"),
    [
        ("el informe de julio para mi IA", "julio"),
        ("hazme el informe de julio para otra ia", "julio"),
        ("dame lo de castellano para mi chat", "castellano"),
        ("para mi IA: las fotos del río", "las fotos del río"),
        ("fuentes para una IA", ""),
        ("para mi ia", ""),
    ],
)
def test_rqf37_de_que_son_las_fuentes(escrito: str, tema: str) -> None:
    assert tema_para_ia(escrito) == tema


def test_rqf37_sin_pedirlo_para_una_ia_es_otra_cosa() -> None:
    assert tema_para_ia("el informe de julio") is None
    assert tema_para_ia("la foto para mi mamá") is None


@pytest.mark.parametrize(
    "destino",
    [
        "https://claude.ai/api/mcp/auth_callback",
        "https://chatgpt.com/connector/oauth/abc",
        "http://127.0.0.1:19876/mcp/oauth/callback",
        "http://localhost:3000/callback",
        "cursor://anysphere.cursor-mcp/oauth/callback",
    ],
)
def test_rqf37_se_puede_volver_a_un_chat(destino: str) -> None:
    assert destino_aceptable(destino)


@pytest.mark.parametrize(
    "destino",
    [
        "http://atacante.example/cb",
        "javascript:alert(1)",
        "data:text/html,x",
        "https:///sin-servidor",
        "https://a.example/cb#trozo",
        "/relativo",
        "https://a.example/" + "x" * 500,
    ],
)
def test_rqf37_no_se_vuelve_a_cualquier_parte(destino: str) -> None:
    assert not destino_aceptable(destino)
