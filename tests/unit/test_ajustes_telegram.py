"""RNF-28, RNF-45: la recepción se activa con el token y entonces exige todo lo demás."""

import base64
from pathlib import Path

import pytest

from rag.config.ajustes import CuentaConfigurada, ErrorDeConfiguracion, cargar

CLAVE = base64.b64encode(bytes(range(32))).decode()
ENTORNO = {
    "RAG_DATABASE_URL": "postgresql://x",
    "RAG_TELEGRAM_TOKEN": "123:inventado",
    "RAG_ADMIN_TELEGRAM_ID": "100",
    "RAG_CLAVE_MAESTRA": CLAVE,
    "RAG_RCLONE_CONFIG": "secrets/rclone.conf",
}


def test_sin_token_no_hay_recepcion() -> None:
    assert cargar({}).recepcion is None


def test_con_token_carga_la_recepcion_sin_mostrar_secretos() -> None:
    ajustes = cargar({**ENTORNO, "RENDER_EXTERNAL_URL": "https://ejemplo.test/"})
    recepcion = ajustes.recepcion
    assert recepcion is not None
    assert recepcion.almacen.clave_maestra == bytes(range(32))
    assert recepcion.admin == "100"
    assert recepcion.almacen.rclone_config == Path("secrets/rclone.conf")
    assert recepcion.url_publica == "https://ejemplo.test"
    assert recepcion.almacen.cuentas[2] == CuentaConfigurada(
        "rag-box", "box", 10 * 10**9, 250 * 10**6
    )
    for secreto in ("123:inventado", CLAVE, str(bytes(range(32)))):
        assert secreto not in repr(ajustes)


def test_las_cuentas_se_pueden_cambiar() -> None:
    recepcion = cargar({**ENTORNO, "RAG_CUENTAS": "a:uno:15, b:dos:1:5"}).recepcion
    assert recepcion is not None
    assert recepcion.almacen.cuentas == (
        CuentaConfigurada("a", "uno", 15 * 10**9, 15 * 10**9),
        CuentaConfigurada("b", "dos", 10**9, 5 * 10**6),
    )


@pytest.mark.parametrize(
    "cambio",
    [
        {"RAG_DATABASE_URL": ""},
        {"RAG_ADMIN_TELEGRAM_ID": ""},
        {"RAG_ADMIN_TELEGRAM_ID": "@ana"},
        {"RAG_CLAVE_MAESTRA": ""},
        {"RAG_CLAVE_MAESTRA": "corta"},
        {"RAG_CLAVE_MAESTRA": base64.b64encode(bytes(16)).decode()},
        {"RAG_COPIAS": "2", "RAG_CUENTAS": "a:uno:15"},
        {"RAG_COPIAS": "2", "RAG_CUENTAS": "a:uno:15,b:uno:15"},
        {"RAG_COPIAS": "3"},
        {"RAG_CUENTAS": "a:uno:mucho,b:dos:1"},
    ],
)
def test_una_configuracion_incompleta_se_dice_sin_repetir_valores(
    cambio: dict[str, str],
) -> None:
    with pytest.raises(ErrorDeConfiguracion) as error:
        cargar({**ENTORNO, **cambio})
    for valor in cambio.values():
        assert len(valor) < 4 or valor not in str(error.value)


def test_adr022_una_copia_por_defecto_y_dos_si_se_pide() -> None:
    una = cargar(ENTORNO).recepcion
    dos = cargar({**ENTORNO, "RAG_COPIAS": "2"}).recepcion
    assert una is not None and dos is not None
    assert (una.almacen.copias, dos.almacen.copias) == (1, 2)


def test_la_ia_se_activa_con_su_clave_y_no_la_muestra() -> None:
    sin = cargar(ENTORNO).recepcion
    assert sin is not None and sin.ia is None
    for variable in ("RAG_GEMINI_API_KEY_TRANSCRIBIR", "RAG_GEMINI_API_KEY"):
        ajustes = cargar({**ENTORNO, variable: " clave-inventada "})
        assert ajustes.recepcion is not None and ajustes.recepcion.ia is not None
        assert ajustes.recepcion.ia.clave == "clave-inventada"
        assert "clave-inventada" not in repr(ajustes)
    ia = cargar({**ENTORNO, "RAG_GEMINI_API_KEY": "x", "RAG_IA_MODELO": "otro"}).recepcion
    assert ia is not None and ia.ia is not None
    assert (ia.ia.modelo, ia.ia.verificador) == ("otro", "gemini-flash-latest")


def test_rqf83_sin_archivo_de_cuentas_se_arranca_sin_nubes() -> None:
    """Todas se conectan desde el bot (ADR-052), también con doble copia pedida."""
    ajustes = cargar({**ENTORNO, "RAG_RCLONE_CONFIG": "", "RAG_COPIAS": "2"})
    assert ajustes.recepcion is not None
    assert ajustes.recepcion.almacen.cuentas == ()
    assert ajustes.recepcion.almacen.rclone_config is None
