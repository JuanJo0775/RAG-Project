"""RQF-01, RQF-02, RQF-04, RQF-14: de un envío en Telegram a "Recibido", con todo real
menos Telegram (simulado) y las nubes (carpetas)."""

import asyncio
import base64
import json
import time
from pathlib import Path
from typing import Any

import httpx
from starlette.testclient import TestClient

from rag.adaptadores.telegram import secreto_de_webhook
from rag.composicion import crear_aplicacion
from rag.config.ajustes import cargar
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture

TOKEN = "123:inventado"  # noqa: S105
CONTENIDO = b"foto ficticia " * 1000


def test_un_envio_queda_cifrado_en_dos_cuentas_y_confirmado(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    for nube in ("uno", "dos"):
        (tmp_path / nube).mkdir()
    semilla = tmp_path / "rclone.conf"
    semilla.write_text(
        "".join(
            f"[{nube}]\ntype = alias\nremote = {(tmp_path / nube).as_posix()}\n"
            for nube in ("uno", "dos")
        )
    )
    enviados: list[str] = []
    webhooks: list[dict[str, Any]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if "/file/" in ruta:
            return httpx.Response(200, content=CONTENIDO)
        datos = json.loads(pedido.content)
        if ruta.endswith("/sendMessage"):
            enviados.append(datos["text"])
        if ruta.endswith("/setWebhook"):
            webhooks.append(datos)
        return httpx.Response(200, json={"ok": True, "result": {"file_path": "a"}})

    ajustes = cargar(
        {
            "RAG_DATABASE_URL": base,
            "RAG_TELEGRAM_TOKEN": TOKEN,
            "RAG_ADMIN_TELEGRAM_ID": "100",
            "RAG_CLAVE_MAESTRA": base64.b64encode(bytes(32)).decode(),
            "RAG_RCLONE_CONFIG": str(semilla),
            "RAG_RCLONE": str(ejecutable),
            "RAG_CUENTAS": "uno:uno:1,dos:dos:1",
            "RAG_COPIAS": "2",
            "RAG_URL_PUBLICA": "https://ejemplo.test",
        }
    )
    app = crear_aplicacion(ajustes, httpx.AsyncClient(transport=httpx.MockTransport(telegram)))
    entrada = {
        "update_id": 1,
        "message": {
            "message_id": 5,
            "date": 1796731200,
            "chat": {"id": 100, "type": "private"},
            "from": {"id": 100, "first_name": "Ana"},
            "photo": [{"file_id": "f", "file_size": len(CONTENIDO)}],
        },
    }
    cabeceras = {"x-telegram-bot-api-secret-token": secreto_de_webhook(TOKEN)}
    opciones = {"loop_factory": asyncio.SelectorEventLoop}
    with TestClient(app, backend_options=opciones) as cliente:
        for _ in range(2):  # Telegram puede entregar dos veces lo mismo
            assert cliente.post("/telegram", json=entrada, headers=cabeceras).status_code == 200
        limite = time.monotonic() + 60
        while not enviados and time.monotonic() < limite:
            time.sleep(0.05)
        time.sleep(0.5)

    assert enviados == ["Recibido: foto_5.jpg"]
    assert webhooks[0]["url"] == "https://ejemplo.test/telegram"
    for nube in ("uno", "dos"):
        [objeto] = (tmp_path / nube / "objetos").iterdir()
        assert CONTENIDO[:100] not in objeto.read_bytes()
