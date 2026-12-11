"""RQF-62, RQF-67, RNF-45: Alba entra por invitación, envía y la administración no lo ve."""

import asyncio
import base64
import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from starlette.testclient import TestClient

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.segundo_paso import SegundoPasoPostgres
from rag.adaptadores.telegram import secreto_de_webhook
from rag.composicion import crear_aplicacion
from rag.config.ajustes import cargar
from rag.dominio import totp
from tests.integracion.conftest import ejecutar
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture

TOKEN = "123:inventado"  # noqa: S105
CLAVE = bytes(32)
SECRETO = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
FOTO = b"\xff\xd8\xff\xe0" + b"foto ficticia " * 100


def test_alba_entra_por_invitacion_envia_y_la_administracion_no_ve_su_archivo(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    (tmp_path / "uno").mkdir()
    semilla = tmp_path / "rclone.conf"
    semilla.write_text(f"[uno]\ntype = alias\nremote = {(tmp_path / 'uno').as_posix()}\n")
    salida: list[tuple[str, str]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if "/file/" in ruta:
            return httpx.Response(200, content=FOTO)
        datos = json.loads(pedido.content) if pedido.content else {}
        if ruta.endswith(("/sendMessage", "/editMessageText")):
            salida.append((str(datos["chat_id"]), datos["text"]))
        resultado = {"file_path": "a", "message_id": 1, "username": "mi_bot"}
        return httpx.Response(200, json={"ok": True, "result": resultado})

    def esperar(cumplido: Callable[[], object]) -> None:
        limite = time.monotonic() + 60
        while not cumplido() and time.monotonic() < limite:
            time.sleep(0.05)

    def textos(chat: str) -> list[str]:
        return [texto for destino, texto in salida if destino == chat]

    ajustes = cargar(
        {
            "RAG_DATABASE_URL": base,
            "RAG_TELEGRAM_TOKEN": TOKEN,
            "RAG_ADMIN_TELEGRAM_ID": "100",
            "RAG_CLAVE_MAESTRA": base64.b64encode(CLAVE).decode(),
            "RAG_RCLONE_CONFIG": str(semilla),
            "RAG_RCLONE": str(ejecutable),
            "RAG_CUENTAS": "uno:uno:1",
            "RAG_URL_PUBLICA": "https://ejemplo.test",
        }
    )
    app = crear_aplicacion(ajustes, httpx.AsyncClient(transport=httpx.MockTransport(telegram)))
    cabeceras = {"x-telegram-bot-api-secret-token": secreto_de_webhook(TOKEN)}
    contador = iter(range(1, 1000))

    def mensaje(chat: str, **contenido: Any) -> dict[str, Any]:
        n = next(contador)
        cuerpo = {
            "message_id": n,
            "date": int(datetime.now(UTC).timestamp()),
            "chat": {"id": int(chat), "type": "private"},
            "from": {"id": int(chat), "first_name": f"P{chat}"},
            **contenido,
        }
        return {"update_id": n, "message": cuerpo}

    with TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}) as cliente:

        def enviar(chat: str, **contenido: Any) -> None:
            respuesta = cliente.post(
                "/telegram", json=mensaje(chat, **contenido), headers=cabeceras
            )
            assert respuesta.status_code == 200

        def tocar(chat: str, dato: str) -> None:
            n = next(contador)
            toque = {
                "id": f"t{n}",
                "from": {"id": int(chat), "first_name": f"P{chat}"},
                "data": dato,
                "message": {
                    "message_id": n,
                    "date": 1,
                    "chat": {"id": int(chat), "type": "private"},
                },
            }
            cuerpo = {"update_id": n, "callback_query": toque}
            assert cliente.post("/telegram", json=cuerpo, headers=cabeceras).status_code == 200

        enviar("100", text="/start")
        usuario = ejecutar(sistema.usuario_de(base, "telegram", "100"))
        assert usuario is not None
        ejecutar(SegundoPasoPostgres(base, CLAVE).guardar(usuario, SECRETO, []))
        enviar("100", text="🛠 Control")
        enviar("100", text=totp.codigo(SECRETO, totp.paso_de(datetime.now(UTC))))
        esperar(lambda: any("🛠 Control" in t for t in textos("100")[-1:]))
        tocar("100", "ctl:inv")
        tocar("100", "ctl:si:inv")
        esperar(lambda: any("start=" in t for t in textos("100")))
        codigo = re.search(r"start=(\S+)", next(t for t in textos("100") if "start=" in t))
        assert codigo is not None

        enviar("400", text=f"/start {codigo.group(1)}")
        esperar(lambda: any("Hola" in t for t in textos("400")))
        enviar("400", photo=[{"file_id": "f", "file_size": len(FOTO)}])
        esperar(lambda: any("Guardado: 1 foto" in t for t in textos("400")))

        # Alba no ve Control; la administración ve cifras, no su archivo (RNF-45).
        enviar("400", text="🛠 Control")
        tocar("400", "ctl:usr")
        antes = len(textos("400"))
        tocar("100", "ctl:usr")
        esperar(lambda: any("👥 Usuarios" in t for t in textos("100")))
        usuarios = next(t for t in textos("100") if "👥 Usuarios" in t)
        assert "P400" in usuarios and "foto_" not in usuarios
        tocar("100", "arch:t:0")
        esperar(lambda: any("Mis archivos" in t for t in textos("100")))
        assert "· 0" in next(t for t in textos("100") if "Mis archivos" in t)
        time.sleep(0.3)
        assert len(textos("400")) == antes  # nada le respondió a Alba sobre Control
