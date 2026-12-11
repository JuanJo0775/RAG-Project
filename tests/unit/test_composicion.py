"""RNF-28, RNF-32: un fallo al arrancar la recepción no escribe el texto del error."""

import asyncio
import base64
import logging
from pathlib import Path

import pytest

from rag.composicion import ArranqueFallido, crear_aplicacion
from rag.config.ajustes import cargar


def test_el_fallo_de_arranque_no_lleva_el_texto_original(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    async def romper(_: object) -> None:
        raise RuntimeError("dato-interno-del-servidor")

    monkeypatch.setattr(
        "rag.adaptadores.postgres.credenciales.ConfiguracionDeCuentas.preparar", romper
    )
    app = crear_aplicacion(
        cargar(
            {
                "RAG_DATABASE_URL": "postgresql://x",
                "RAG_TELEGRAM_TOKEN": "123:inventado",
                "RAG_ADMIN_TELEGRAM_ID": "100",
                "RAG_CLAVE_MAESTRA": base64.b64encode(bytes(32)).decode(),
                "RAG_RCLONE_CONFIG": str(tmp_path / "no-esta.conf"),
            }
        )
    )

    async def arrancar() -> None:
        async with app.router.lifespan_context(app):
            pass

    with pytest.raises(ArranqueFallido) as error:
        asyncio.run(arrancar())
    assert error.value.__cause__ is None and error.value.__suppress_context__
    assert "dato-interno" not in str(error.value)
    [anotado] = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert anotado.msg == "credenciales_fallidas"
