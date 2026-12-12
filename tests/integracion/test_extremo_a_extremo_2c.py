"""RQF-62, RQF-66, RNF-45: introducción, reparto, limpiar chat y teclado numérico."""

import asyncio
import base64
import json
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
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
GB = 10**9
FOTO = b"\xff\xd8\xff\xe0" + b"foto ficticia " * 100


class Chat:
    """Telegram simulado sobre la aplicación de verdad; el webhook procesa en segundo plano."""

    cliente: TestClient  # se pone al arrancar la aplicación

    def __init__(self) -> None:
        self.salida: list[tuple[str, str, list[str]]] = []
        self.borrados: list[list[int]] = []
        self._n = iter(range(1, 1000))
        self._cabeceras = {"x-telegram-bot-api-secret-token": secreto_de_webhook(TOKEN)}

    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if "/file/" in ruta:
            return httpx.Response(200, content=FOTO)
        datos = json.loads(pedido.content) if pedido.content else {}
        if ruta.endswith(("/sendMessage", "/editMessageText")):
            filas = datos.get("reply_markup", {}).get("inline_keyboard", [])
            botones = [b["callback_data"] for fila in filas for b in fila]
            self.salida.append((str(datos["chat_id"]), datos["text"], botones))
        if ruta.endswith("/deleteMessages"):
            self.borrados.append(datos["message_ids"])
        resultado = {"file_path": "a", "message_id": 1, "username": "mi_bot"}
        return httpx.Response(200, json={"ok": True, "result": resultado})

    def textos(self, chat: str) -> list[str]:
        return [texto for destino, texto, _ in self.salida if destino == chat]

    def ver(self, chat: str, fragmento: str, desde: int = 0) -> tuple[str, list[str]]:
        """Espera a que el bot diga algo que contenga `fragmento`."""
        limite = time.monotonic() + 60
        while time.monotonic() < limite:
            for destino, texto, botones in list(self.salida)[desde:]:
                if destino == chat and fragmento in texto:
                    return texto, botones
            time.sleep(0.05)
        raise AssertionError((fragmento, self.textos(chat)[-4:]))

    def enviar(self, chat: str, **contenido: Any) -> int:
        n = next(self._n)
        cuerpo = {
            "message_id": n,
            "date": int(datetime.now(UTC).timestamp()),
            "chat": {"id": int(chat), "type": "private"},
            "from": {"id": int(chat), "first_name": f"P{chat}"},
            **contenido,
        }
        self._publicar({"update_id": n, "message": cuerpo})
        return n

    def tocar(self, chat: str, dato: str) -> int:
        n = next(self._n)
        toque = {
            "id": f"t{n}",
            "from": {"id": int(chat), "first_name": f"P{chat}"},
            "data": dato,
            "message": {"message_id": n, "date": 1, "chat": {"id": int(chat), "type": "private"}},
        }
        self._publicar({"update_id": n, "callback_query": toque})
        return n

    def _publicar(self, cuerpo: dict[str, Any]) -> None:
        respuesta = self.cliente.post("/telegram", json=cuerpo, headers=self._cabeceras)
        assert respuesta.status_code == 200


@contextmanager
def bot(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    otras: dict[str, str] | None = None,
) -> Iterator[Chat]:
    (tmp_path / "uno").mkdir()
    semilla = tmp_path / "rclone.conf"
    semilla.write_text(f"[uno]\ntype = alias\nremote = {(tmp_path / 'uno').as_posix()}\n")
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
            **(otras or {}),
        }
    )
    chat = Chat()
    transporte = httpx.MockTransport(chat.recibir)  # ya atiende el registro del webhook
    app = crear_aplicacion(ajustes, httpx.AsyncClient(transport=transporte))
    with TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}) as cliente:
        chat.cliente = cliente
        yield chat


def _abrir_control(base: str, chat: Chat) -> str:
    """Entra a Control marcando el código en el teclado; devuelve el código usado."""
    chat.enviar("100", text="/start")
    chat.ver("100", "")
    usuario = ejecutar(sistema.usuario_de(base, "telegram", "100"))
    assert usuario is not None
    ejecutar(SegundoPasoPostgres(base, CLAVE).guardar(usuario, SECRETO, []))
    chat.enviar("100", text="🛠 Control")
    chat.ver("100", "○ ○ ○ ○ ○ ○")
    codigo = totp.codigo(SECRETO, totp.paso_de(datetime.now(UTC)))
    for puestos, digito in enumerate(codigo, start=1):
        desde = len(chat.salida)
        chat.tocar("100", f"pin:{digito}")
        if puestos < len(codigo):
            chat.ver("100", "● " * puestos, desde)
    chat.ver("100", "Control abierto")
    return codigo


def test_rnf45_el_administrador_abre_control_con_el_teclado_numerico(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    with bot(base, tmp_path, ejecutable) as chat:
        codigo = _abrir_control(base, chat)
        assert all(codigo not in texto for texto in chat.textos("100"))


def test_rqf62_una_persona_nueva_recorre_la_introduccion_reparte_y_limpia_el_chat(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    with bot(base, tmp_path, ejecutable) as chat:
        _abrir_control(base, chat)
        chat.tocar("100", "ctl:inv")
        chat.ver("100", "invit")
        chat.tocar("100", "ctl:si:inv")
        enlace, _ = chat.ver("100", "start=")
        codigo = re.search(r"start=([\w-]+)", enlace)
        assert codigo is not None

        chat.enviar("400", text=f"/start {codigo.group(1)}")
        _, botones = chat.ver("400", "dos pasos")
        assert botones == ["intro:2", "intro:no"]
        chat.tocar("400", "intro:2")
        chat.ver("400", "5 GB")
        chat.enviar("400", text="Personal")
        chat.ver("400", "Tu primer espacio")

        chat.tocar("400", "esp:nuevo")
        chat.ver("400", "ya está repartida")
        chat.tocar("400", f"esp:n:{2 * GB}")
        chat.ver("400", "¿Cómo se llamará?")
        chat.enviar("400", text="Trabajo")
        vista, botones = chat.ver("400", "Así quedaría")
        assert "5 GB → 3 GB" in vista and botones == ["esp:ok", "esp:no"]
        chat.tocar("400", "esp:ok")
        chat.ver("400", "Creé «Trabajo»")

        # Con algo guardado, Estado y Espacios tienen que seguir respondiendo.
        chat.enviar("400", photo=[{"file_id": "f", "file_size": len(FOTO)}])
        chat.ver("400", "Guardado: 1 foto")
        desde = len(chat.salida)
        chat.enviar("400", text="📊 Estado")
        chat.ver("400", "💾", desde)
        desde = len(chat.salida)
        chat.enviar("400", text="📂 Espacios")
        chat.ver("400", "Tus espacios", desde)

        chat.tocar("400", "limpiar")
        chat.ver("400", "48 horas")
        desde = len(chat.salida)
        ultimo = chat.tocar("400", "limpiar_si")
        chat.ver("400", "Chat limpio", desde)
        assert ultimo in chat.borrados[0]
