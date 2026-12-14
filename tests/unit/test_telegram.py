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

from rag.adaptadores.telegram import (
    ORDENES,
    ORDENES_ADMIN,
    CanalTelegram,
    secreto_de_webhook,
    traducir,
)
from rag.adaptadores.web import crear_app
from rag.dominio.mensaje import Adjunto, Boton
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


def test_traduce_un_boton_tocado() -> None:
    toque = {
        "update_id": 2,
        "callback_query": {
            "id": "abc",
            "from": {"id": 200, "first_name": "Beto"},
            "data": "ver:123",
            "message": {
                "message_id": 9,
                "date": 1796731200,
                "chat": {"id": 200, "type": "private"},
            },
        },
    }
    mensaje = traducir(toque)
    assert mensaje is not None
    assert (mensaje.remitente, mensaje.conversacion, mensaje.id) == ("200", "200", "9")
    assert (mensaje.toque, mensaje.dato, mensaje.texto, mensaje.privado) == (
        "abc",
        "ver:123",
        "",
        True,
    )
    assert traducir({"callback_query": {"id": "x", "from": {"id": 1}}}) is None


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
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 31}})

    canal = canal_con(telegram)
    destino = tmp_path / "original"

    async def caso() -> None:
        await canal.enviar("100", "Recibido: a.pdf")
        await canal.descargar(Adjunto("documento", "ref", "a.pdf", 9), destino)
        await canal.registrar_webhook("https://ejemplo.test/telegram", SECRETO)

    asyncio.run(caso())
    assert destino.read_bytes() == b"contenido"
    assert json.loads(pedidos[0][1]) == {
        "chat_id": "100",
        "text": "Recibido: a.pdf",
        "parse_mode": "HTML",
    }
    assert pedidos[2][0] == f"/file/bot{TOKEN}/docs/a.pdf"
    assert json.loads(pedidos[3][1])["secret_token"] == SECRETO
    assert json.loads(pedidos[3][1])["allowed_updates"] == [
        "message",
        "callback_query",
        "channel_post",
    ]


def test_botones_menu_edicion_archivo_y_enlace(tmp_path: Path) -> None:
    pedidos: list[tuple[str, bytes]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        metodo = pedido.url.path.rsplit("/", 1)[-1]
        pedidos.append((metodo, pedido.content))
        if metodo == "editMessageText":
            cuerpo = {"ok": False, "description": "Bad Request: message is not modified"}
            return httpx.Response(400, json=cuerpo)
        if metodo == "answerCallbackQuery":
            return httpx.Response(400, json={"ok": False, "description": "query is too old"})
        resultado = {"message_id": 31, "username": "mi_bot"}
        return httpx.Response(200, json={"ok": True, "result": resultado})

    canal = canal_con(telegram)
    original = tmp_path / "o"
    original.write_bytes(b"acta ficticia")

    async def caso() -> None:
        botones = ((Boton("Sí", "prop_si"),),)
        assert await canal.enviar("1", "¿?", botones) == "31"
        await canal.enviar("1", "hola", menu=(("📁 Mis archivos",),))
        await canal.editar("1", "31", "igual", botones)  # sin cambios no es un fallo
        await canal.atender_toque("viejo")  # un toque vencido tampoco
        await canal.enviar_archivo("1", original, "acta.pdf", "pie")
        for _ in range(2):
            assert await canal.enlace_de_invitacion("c0d") == "https://t.me/mi_bot?start=c0d"
        await canal.presentarse("1")

    asyncio.run(caso())
    assert json.loads(pedidos[0][1])["reply_markup"] == {
        "inline_keyboard": [[{"text": "Sí", "callback_data": "prop_si"}]]
    }
    assert json.loads(pedidos[1][1])["reply_markup"]["keyboard"] == [[{"text": "📁 Mis archivos"}]]
    [archivo] = [cuerpo for metodo, cuerpo in pedidos if metodo == "sendDocument"]
    assert b'filename="acta.pdf"' in archivo and b"acta ficticia" in archivo
    metodos = [metodo for metodo, _ in pedidos]
    assert metodos.count("getMe") == 1
    assert metodos.count("setMyCommands") == 2  # para todos y para la administración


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


def test_rqf67_borra_un_mensaje_y_un_fallo_no_filtra_el_token() -> None:
    pedidos: list[tuple[str, bytes]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        metodo = pedido.url.path.rsplit("/", 1)[-1]
        pedidos.append((metodo, pedido.content))
        if json.loads(pedido.content)["message_id"] == 9:
            return httpx.Response(400, json={"ok": False, "description": "can't be deleted"})
        return httpx.Response(200, json={"ok": True, "result": True})

    canal = canal_con(telegram)

    async def caso() -> None:
        await canal.borrar("100", "7")
        with pytest.raises(ErrorDeCanal) as error:
            await canal.borrar("100", "9")
        assert TOKEN not in str(error.value)

    asyncio.run(caso())
    assert pedidos[0][0] == "deleteMessage"
    assert json.loads(pedidos[0][1]) == {"chat_id": "100", "message_id": 7}


def test_rqf66_editar_tambien_va_con_html_y_un_html_roto_se_reenvia_como_texto() -> None:
    cuerpos: list[dict[str, Any]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        cuerpo = json.loads(pedido.content)
        cuerpos.append(cuerpo)
        if cuerpo.get("parse_mode") == "HTML" and cuerpo["text"].startswith("<roto"):
            return httpx.Response(400, json={"ok": False, "description": "can't parse entities"})
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 5}})

    canal = canal_con(telegram)

    async def caso() -> None:
        await canal.editar("100", "7", "<b>hola</b>")
        await canal.enviar("100", "<roto sin cerrar")

    asyncio.run(caso())
    assert cuerpos[0]["parse_mode"] == "HTML"
    assert "parse_mode" not in cuerpos[-1] and cuerpos[-1]["text"] == "<roto sin cerrar"


def test_rqf66_escribiendo_avisa_la_accion_y_un_fallo_no_se_propaga() -> None:
    cuerpos: list[tuple[str, dict[str, Any]]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        cuerpos.append((pedido.url.path.rsplit("/", 1)[-1], json.loads(pedido.content)))
        return httpx.Response(500)

    asyncio.run(canal_con(telegram).escribiendo("100"))
    assert cuerpos == [("sendChatAction", {"chat_id": "100", "action": "typing"})]


def test_rqf66_las_ordenes_incluyen_limpiar() -> None:
    assert "limpiar" in [orden for orden, _ in ORDENES]
    assert "limpiar" in [orden for orden, _ in ORDENES_ADMIN]


def test_rqf66_borrar_varios_usa_delete_messages() -> None:
    cuerpos: list[tuple[str, dict[str, Any]]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        cuerpos.append((pedido.url.path.rsplit("/", 1)[-1], json.loads(pedido.content)))
        return httpx.Response(200, json={"ok": True, "result": True})

    asyncio.run(canal_con(telegram).borrar_varios("100", [3, 2, 1]))
    assert cuerpos == [("deleteMessages", {"chat_id": "100", "message_ids": [3, 2, 1]})]


def test_un_envio_rechazado_dice_con_que_codigo() -> None:
    def telegram(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    with pytest.raises(ErrorDeCanal, match="429"):
        asyncio.run(canal_con(telegram).enviar("100", "hola"))
