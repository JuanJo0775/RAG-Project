"""RQF-38, RQF-43, RNF-28: traducir Telegram, hablarle sin filtrar el token y la ruta de entrada."""

import asyncio
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from rag.adaptadores.telegram import CanalTelegram, secreto_de_webhook, traducir
from rag.adaptadores.web import crear_app
from rag.dominio.mensaje import Adjunto
from rag.puertos.canal import ErrorDeCanal

TOKEN = "123:token-de-prueba"  # noqa: S105 - inventado
SECRETO = "secreto"


def actualizacion(tipo_de_chat: str = "private", **mensaje: Any) -> dict[str, Any]:
    return {
        "update_id": 1,
        "message": {
            "message_id": 7,
            "date": 1796731200,
            "chat": {"id": 100, "type": tipo_de_chat},
            "from": {"id": 100, "first_name": "Ana", "last_name": "Ruiz"},
            **mensaje,
        },
    }


def test_traduce_texto_con_el_identificador_numerico() -> None:
    mensaje = traducir(actualizacion(text="/start abc"))
    assert mensaje is not None
    assert (mensaje.canal, mensaje.conversacion, mensaje.id) == ("telegram", "100", "7")
    assert (mensaje.remitente, mensaje.nombre, mensaje.privado) == ("100", "Ana Ruiz", True)
    assert mensaje.texto == "/start abc"
    assert mensaje.fecha == datetime.fromtimestamp(1796731200, UTC)
    assert mensaje.adjuntos == ()


def test_rqf43_de_una_foto_toma_la_mayor_y_la_marca_recomprimida() -> None:
    tamanos = [{"file_id": "chica", "file_size": 1}, {"file_id": "grande", "file_size": 9}]
    mensaje = traducir(actualizacion(photo=tamanos, caption="taller"))
    assert mensaje is not None
    assert mensaje.adjuntos == (Adjunto("foto", "grande", "foto_7.jpg", 9, True),)
    assert mensaje.texto == "taller"


@pytest.mark.parametrize(
    ("campo", "dato", "tipo", "nombre"),
    [
        ("document", {"file_id": "d", "file_name": "plan.pdf", "file_size": 3}, "documento", None),
        ("document", {"file_id": "d", "mime_type": "video/mp4", "file_size": 3}, "video", None),
        ("voice", {"file_id": "d", "file_size": 3}, "voz", "voz_7.ogg"),
        ("audio", {"file_id": "d", "file_size": 3}, "audio", "audio_7"),
        ("video", {"file_id": "d", "file_size": 3}, "video", "video_7"),
        ("video_note", {"file_id": "d", "file_size": 3}, "video", "video_7"),
    ],
)
def test_reconoce_cada_tipo_de_archivo(
    campo: str, dato: dict[str, Any], tipo: str, nombre: str | None
) -> None:
    datos = actualizacion()
    datos["message"][campo] = dato
    mensaje = traducir(datos)
    assert mensaje is not None
    [adjunto] = mensaje.adjuntos
    assert (adjunto.tipo, adjunto.recomprimido) == (tipo, False)
    if nombre:
        assert adjunto.nombre == nombre


def test_marca_los_grupos_e_ignora_lo_que_no_entiende() -> None:
    grupo = traducir(actualizacion("group", text="hola"))
    assert grupo is not None and not grupo.privado
    basuras: tuple[object, ...] = ({}, {"edited_message": {}}, {"message": {"chat": 1}}, [], "x")
    for basura in basuras:
        assert traducir(basura) is None


def canal_con(responder: Any) -> CanalTelegram:
    return CanalTelegram(TOKEN, httpx.AsyncClient(transport=httpx.MockTransport(responder)))


def test_envia_y_descarga(tmp_path: Path) -> None:
    pedidos: list[tuple[str, bytes]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        pedidos.append((pedido.url.path, pedido.content))
        if pedido.url.path.endswith("/getFile"):
            return httpx.Response(200, json={"ok": True, "result": {"file_path": "docs/a.pdf"}})
        if "/file/" in pedido.url.path:
            return httpx.Response(200, content=b"contenido")
        return httpx.Response(200, json={"ok": True, "result": True})

    canal = canal_con(telegram)
    destino = tmp_path / "original"

    async def caso() -> None:
        await canal.enviar("100", "Recibido: a.pdf")
        await canal.descargar(Adjunto("documento", "ref", "a.pdf", 9), destino)
        await canal.registrar_webhook("https://ejemplo.test/telegram", SECRETO)

    asyncio.run(caso())
    assert destino.read_bytes() == b"contenido"
    assert json.loads(pedidos[0][1]) == {"chat_id": "100", "text": "Recibido: a.pdf"}
    assert pedidos[2][0] == f"/file/bot{TOKEN}/docs/a.pdf"
    assert json.loads(pedidos[3][1])["secret_token"] == SECRETO
    assert json.loads(pedidos[3][1])["allowed_updates"] == ["message"]


@pytest.mark.parametrize("falla", ["estado", "red", "cuerpo"])
def test_rnf28_ningun_fallo_ni_registro_lleva_el_token(
    falla: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def telegram(pedido: httpx.Request) -> httpx.Response:
        if falla == "red":
            raise httpx.ConnectError(f"no llego a {pedido.url}")
        return httpx.Response(401 if falla == "estado" else 200, content=b"<html>")

    canal = canal_con(telegram)
    caplog.set_level(logging.DEBUG)
    for operacion in (
        canal.enviar("100", "hola"),
        canal.descargar(Adjunto("documento", "ref", "a", 1), tmp_path / "x"),
    ):
        with pytest.raises(ErrorDeCanal) as error:
            asyncio.run(operacion)
        assert TOKEN not in str(error.value)
        assert error.value.__cause__ is None and error.value.__suppress_context__
    assert TOKEN not in caplog.text


def test_rqf38_la_ruta_exige_el_secreto_de_telegram() -> None:
    recibidos: list[object] = []

    async def atender(datos: object) -> None:
        recibidos.append(datos)

    async def sin_base() -> bool:
        return False

    secreto = secreto_de_webhook(TOKEN)
    assert TOKEN not in secreto
    cliente = TestClient(crear_app(sin_base, telegram=(secreto, atender)))
    cabecera = "x-telegram-bot-api-secret-token"
    assert cliente.post("/telegram", json={"a": 1}).status_code == 403
    assert cliente.post("/telegram", json={}, headers={cabecera: "otro"}).status_code == 403
    assert recibidos == []
    assert cliente.post("/telegram", json={"a": 1}, headers={cabecera: secreto}).status_code == 200
    mal = cliente.post("/telegram", content=b"{", headers={cabecera: secreto})
    assert mal.status_code == 200  # repetirlo no lo arreglaría
    assert recibidos == [{"a": 1}]


def test_si_no_se_puede_registrar_telegram_debe_reenviar() -> None:
    async def atender(datos: object) -> None:
        raise RuntimeError("sin base")

    async def sin_base() -> bool:
        return False

    cliente = TestClient(
        crear_app(sin_base, telegram=("s", atender)), raise_server_exceptions=False
    )
    respuesta = cliente.post("/telegram", json={}, headers={"x-telegram-bot-api-secret-token": "s"})
    assert respuesta.status_code == 500


def test_sin_token_no_existe_la_ruta() -> None:
    async def sin_base() -> bool:
        return False

    assert TestClient(crear_app(sin_base)).post("/telegram", json={}).status_code == 404
