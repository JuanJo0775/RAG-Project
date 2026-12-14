"""RQF-01, RQF-02, RQF-04, RQF-14: de un envío en Telegram a "Guardado" y de vuelta, con todo real
menos Telegram (simulado) y las nubes (carpetas)."""

import asyncio
import base64
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import psycopg
from starlette.testclient import TestClient

from rag.adaptadores.telegram import secreto_de_webhook
from rag.composicion import crear_aplicacion
from rag.config.ajustes import cargar
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture

TOKEN = "123:inventado"  # noqa: S105
CONTENIDO = b"\xff\xd8\xff\xe0" + b"foto ficticia " * 1000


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

    devueltos: list[bytes] = []
    botones: list[str] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if "/file/" in ruta:
            return httpx.Response(200, content=CONTENIDO)
        if ruta.endswith("/sendDocument"):
            devueltos.append(pedido.content)
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 3}})
        datos = json.loads(pedido.content) if pedido.content else {}
        if ruta.endswith(("/sendMessage", "/editMessageText")):
            enviados.append(datos["text"])
            filas = datos.get("reply_markup", {}).get("inline_keyboard", [])
            botones.extend(b["callback_data"] for fila in filas for b in fila)
        if ruta.endswith("/setWebhook"):
            webhooks.append(datos)
        resultado = {"file_path": "a", "message_id": 1, "username": "mi_bot"}
        return httpx.Response(200, json={"ok": True, "result": resultado})

    def esperar(cumplido: Callable[[], object]) -> None:
        limite = time.monotonic() + 60
        while not cumplido() and time.monotonic() < limite:
            time.sleep(0.05)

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
        esperar(lambda: "✅ Guardado: 1 foto" in enviados)
        # El aviso sale antes de cerrar la tarea (RQF-13): hay que esperar a la base.
        with psycopg.connect(base, autocommit=True) as c:
            hechas = "SELECT count(*) FROM tarea WHERE estado = 'hecha'"
            esperar(lambda: c.execute(hechas).fetchone() == (1,))

        def tocar(dato: str) -> None:
            toque = {
                "id": "t",
                "from": {"id": 100, "first_name": "Ana"},
                "data": dato,
                "message": {"message_id": 6, "date": 1796731200, "chat": entrada_chat},
            }
            cuerpo = {"update_id": 2, "callback_query": toque}
            assert cliente.post("/telegram", json=cuerpo, headers=cabeceras).status_code == 200

        entrada_chat = {"id": 100, "type": "private"}
        tocar("arch:t:0")
        esperar(lambda: any(b.startswith("ver:") for b in botones))
        assert any(b.startswith("ver:") for b in botones), enviados  # qué se vio si no hay lista
        tocar(next(b for b in botones if b.startswith("ver:")))  # su ficha
        esperar(lambda: any(b.startswith("orig:") for b in botones))
        tocar(next(b for b in botones if b.startswith("orig:")))
        esperar(lambda: devueltos)

    assert enviados[:2] == ["⏳ Guardando 1 archivo…", "✅ Guardado: 1 foto"]
    assert CONTENIDO in devueltos[0] and b'filename="foto_5.jpg"' in devueltos[0]
    assert webhooks[0]["url"] == "https://ejemplo.test/telegram"
    for nube in ("uno", "dos"):
        [objeto] = (tmp_path / nube / "objetos").iterdir()
        assert CONTENIDO[:100] not in objeto.read_bytes()
