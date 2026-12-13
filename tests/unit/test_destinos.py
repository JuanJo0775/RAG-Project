"""A dónde puede volver una conexión OAuth (RQF-37)."""

import pytest

from rag.aplicacion.acceso_externo import destino_aceptable


@pytest.mark.parametrize(
    "destino",
    [
        "https://claude.ai/api/mcp/auth_callback",
        "http://127.0.0.1:19876/mcp/oauth/callback",
        "cursor://anysphere.cursor-mcp/oauth/callback",
        "vscode://publisher.ext/callback",
    ],
)
def test_rqf37_vuelve_a_un_chat_o_a_un_programa_conocido(destino: str) -> None:
    assert destino_aceptable(destino)


@pytest.mark.parametrize(
    "destino",
    ["intent://x#Intent;end", "ms-word:ofe|u|https://a", "tel:123", "http://otro.example/cb"],
)
def test_rqf37_no_abre_programas_desconocidos(destino: str) -> None:
    assert not destino_aceptable(destino)
