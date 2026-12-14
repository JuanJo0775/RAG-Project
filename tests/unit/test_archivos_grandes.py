"""RQF-84: archivos de más de 20 MB se reciben, se guardan, se entienden y se devuelven."""

import asyncio
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import docx
import httpx
import pypdf
import pytest

from rag.adaptadores.extraccion import DocumentoExcesivo, extraer_texto, trocear_pdf
from rag.adaptadores.gemini import IAGemini
from rag.adaptadores.telegram import CanalTelegram, traducir
from rag.adaptadores.telegram_grande import TelegramGrande
from rag.config.ajustes import ErrorDeConfiguracion, cargar
from rag.dominio.cuota import LIMITE_DEL_CANAL, LIMITE_GRANDE, Limites, decidir
from rag.dominio.mensaje import Adjunto, Boton
from rag.puertos.canal import ErrorDeCanal
from rag.puertos.ia import ErrorDeIA, Subido

MB = 1024 * 1024


def _update(tamano: int) -> dict[str, Any]:
    return {
        "message": {
            "message_id": 7,
            "date": 0,
            "chat": {"id": 100, "type": "private"},
            "from": {"id": 100, "first_name": "Ana"},
            "document": {"file_id": "abc", "file_name": "grande.pdf", "file_size": tamano},
        }
    }


def test_rqf84_un_archivo_grande_recuerda_su_mensaje() -> None:
    chico = traducir(_update(5 * MB))
    grande = traducir(_update(70 * MB))
    assert chico and chico.adjuntos[0].referencia == "abc"
    assert grande and grande.adjuntos[0].referencia == "mtproto:100:7"


def test_rqf84_el_tope_sube_solo_si_el_canal_puede() -> None:
    adjunto = Adjunto("documento", "r", "grande.pdf", 70 * MB)
    sin = Limites(10**12, 1, None, LIMITE_GRANDE, False)
    con = Limites(10**12, 1, None, LIMITE_GRANDE, False, LIMITE_GRANDE)
    assert decidir(sin, 0, [adjunto])[1][0].motivo == "tamano"
    assert decidir(con, 0, [adjunto])[0] == [adjunto]


class ClienteFalso:
    """Lo que se usa de Telethon."""

    def __init__(self, chat: int = 100, falla: bool = False) -> None:
        self.chat, self.falla = chat, falla
        self.enviados: list[dict[str, Any]] = []
        self.inicios = 0
        self.cerrado = False

    async def start(self, bot_token: str) -> None:
        self.inicios += 1
        if self.falla:
            raise ConnectionError(f"no entra {bot_token}")

    async def get_messages(self, _: None, ids: int) -> Any:
        return SimpleNamespace(chat_id=self.chat, file=object(), id=ids)

    async def download_media(self, mensaje: Any, file: Any) -> None:
        file.write(b"contenido del mensaje %d" % mensaje.id)

    async def send_file(self, chat: Any, **datos: Any) -> Any:
        self.enviados.append({"chat": chat, **datos})
        return SimpleNamespace(id=55)

    async def disconnect(self) -> None:
        self.cerrado = True


def _grandes(cliente: ClienteFalso) -> TelegramGrande:
    return TelegramGrande("token-secreto", 1, "h" * 32, lambda: cliente)


def test_rqf84_baja_por_mtproto_y_entra_una_sola_vez(tmp_path: Path) -> None:
    cliente = ClienteFalso()
    canal = CanalTelegram("t", grandes=_grandes(cliente))
    assert canal.maximo_de_entrada == LIMITE_GRANDE
    adjunto = Adjunto("documento", "mtproto:100:7", "grande.pdf", 70 * MB)

    async def caso() -> None:
        await canal.descargar(adjunto, tmp_path / "original")
        await canal.descargar(adjunto, tmp_path / "otra")
        await canal.cerrar()

    asyncio.run(caso())
    assert (tmp_path / "original").read_bytes() == b"contenido del mensaje 7"
    assert cliente.inicios == 1 and cliente.cerrado


def test_rqf84_no_baja_el_mensaje_de_otro_chat_ni_repite_el_token(tmp_path: Path) -> None:
    ajeno = CanalTelegram("t", grandes=_grandes(ClienteFalso(chat=999)))
    adjunto = Adjunto("documento", "mtproto:100:7", "g.pdf", 70 * MB)
    with pytest.raises(ErrorDeCanal):
        asyncio.run(ajeno.descargar(adjunto, tmp_path / "o"))
    caido = CanalTelegram("t", grandes=_grandes(ClienteFalso(falla=True)))
    with pytest.raises(ErrorDeCanal) as error:
        asyncio.run(caido.descargar(adjunto, tmp_path / "o"))
    assert "token-secreto" not in str(error.value) and error.value.__cause__ is None


def test_rqf84_sin_mtproto_el_tope_sigue_en_20_mb(tmp_path: Path) -> None:
    canal = CanalTelegram("t")
    assert canal.maximo_de_entrada == LIMITE_DEL_CANAL
    adjunto = Adjunto("documento", "mtproto:100:7", "g.pdf", 70 * MB)
    with pytest.raises(ErrorDeCanal):
        asyncio.run(canal.descargar(adjunto, tmp_path / "o"))


def test_rqf84_devuelve_por_mtproto_lo_que_pasa_de_50_mb(tmp_path: Path) -> None:
    cliente = ClienteFalso()
    canal = CanalTelegram("t", grandes=_grandes(cliente))
    ruta = tmp_path / "enorme"
    with ruta.open("wb") as salida:
        salida.truncate(51 * MB)
    botones = ((Boton("Ver", "ver:1"),),)
    enviado = asyncio.run(canal.enviar_archivo("100", ruta, "enorme.pdf", "pie <x>", botones))
    assert enviado == "55"
    dado = cliente.enviados[0]
    assert dado["caption"] == "pie <x>" and dado["parse_mode"] is None and dado["buttons"]


def _pdf(paginas: int) -> bytes:
    escritor = pypdf.PdfWriter()
    for _ in range(paginas):
        escritor.add_blank_page(width=200, height=200)
    salida = io.BytesIO()
    escritor.write(salida)
    return salida.getvalue()


def test_rqf84_un_pdf_se_parte_en_tramos_que_caben(tmp_path: Path) -> None:
    ruta = tmp_path / "o.pdf"
    ruta.write_bytes(_pdf(40))
    tope = ruta.stat().st_size // 3
    tramos = trocear_pdf(ruta, tmp_path, tope)
    assert len(tramos) > 1 and all(parte.stat().st_size <= tope for _, parte in tramos)
    assert sum(len(pypdf.PdfReader(parte).pages) for _, parte in tramos) == 40
    assert tramos[0][0].startswith("páginas 1-")


def test_rqf84_el_texto_de_un_pdf_se_saca_aqui_con_su_pagina(tmp_path: Path) -> None:
    ruta = tmp_path / "o.pdf"
    ruta.write_bytes(_pdf(3))
    assert extraer_texto("pdf", ruta).count("[página ") == 0  # sin texto no se inventan páginas


def test_rqf84_un_word_grande_con_imagenes_se_lee(tmp_path: Path) -> None:
    documento = docx.Document()
    documento.add_paragraph("acta de la reunión ficticia")
    ruta = tmp_path / "grande.docx"
    documento.save(str(ruta))
    with zipfile.ZipFile(ruta, "a", zipfile.ZIP_STORED) as paquete:
        paquete.writestr("word/media/foto.bin", b"\0" * (21 * MB))
    assert "acta de la reunión ficticia" in extraer_texto("word", ruta)


def test_rqf84_gemini_sube_por_partes_usa_y_borra(tmp_path: Path) -> None:
    pedidos: list[tuple[str, str]] = []
    cuerpos: list[bytes] = []
    estados = iter(["PROCESSING", "ACTIVE"])

    async def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append((pedido.method, pedido.url.path))
        cuerpos.append(await pedido.aread())
        if pedido.url.path == "/upload/v1beta/files":
            return httpx.Response(200, headers={"x-goog-upload-url": "https://sube.test/u"})
        if pedido.url.host == "sube.test":
            ficha = {"name": "files/f1", "uri": "https://g.test/files/f1", "state": next(estados)}
            return httpx.Response(200, json={"file": ficha})
        if pedido.method == "GET":
            ficha = {"name": "files/f1", "uri": "https://g.test/files/f1", "state": next(estados)}
            return httpx.Response(200, json=ficha)
        if pedido.method == "DELETE":
            return httpx.Response(200, json={})
        texto = {"candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": "STOP"}]}
        return httpx.Response(200, json=texto)

    ruta = tmp_path / "audio"
    ruta.write_bytes(b"ID3" + b"x" * (2 * MB))

    async def caso() -> None:
        cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
        ia = IAGemini("clave", cliente, espera_de_estado_s=0)
        subido = await ia.subir(ruta, "audio/mp3")
        assert subido == Subido("files/f1", "https://g.test/files/f1")
        await ia.generar("lee", "m", subido, "audio/mp3")
        await ia.olvidar(subido)

    asyncio.run(caso())
    assert cuerpos[1] == ruta.read_bytes()
    pedido = json.loads(cuerpos[-2])
    assert pedido["contents"][0]["parts"][1]["file_data"]["file_uri"].endswith("/f1")
    assert pedidos[-1] == ("DELETE", "/v1beta/files/f1")
    assert b"audio" not in cuerpos[0]  # el nombre del archivo no viaja


def test_rqf84_gemini_no_usa_un_archivo_que_no_quedo_listo(tmp_path: Path) -> None:
    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path == "/upload/v1beta/files":
            return httpx.Response(200, headers={"x-goog-upload-url": "https://sube.test/u"})
        ficha = {"name": "files/f1", "uri": "u", "state": "FAILED"}
        return httpx.Response(200, json={"file": ficha})

    ruta = tmp_path / "audio"
    ruta.write_bytes(b"ID3")
    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    with pytest.raises(ErrorDeIA):
        asyncio.run(IAGemini("clave", cliente).subir(ruta, "audio/mp3"))


def test_rqf84_la_api_de_telegram_va_completa_o_no_va() -> None:
    base = {
        "RAG_TELEGRAM_TOKEN": "t",
        "RAG_DATABASE_URL": "postgresql://x",
        "RAG_ADMIN_TELEGRAM_ID": "1",
        "RAG_CLAVE_MAESTRA": "A" * 43 + "=",
        "RAG_CUENTAS": "",
    }
    assert cargar(base).recepcion.api_de_telegram is None  # type: ignore[union-attr]
    ambas = base | {"RAG_TELEGRAM_API_ID": "123", "RAG_TELEGRAM_API_HASH": "a" * 32}
    assert cargar(ambas).recepcion.api_de_telegram == (123, "a" * 32)  # type: ignore[union-attr]
    for una in ({"RAG_TELEGRAM_API_ID": "123"}, {"RAG_TELEGRAM_API_HASH": "a" * 32}):
        with pytest.raises(ErrorDeConfiguracion):
            cargar(base | una)


def test_rqf84_un_excel_no_esconde_su_peso_en_la_carpeta_de_medios(tmp_path: Path) -> None:
    """openpyxl busca sus partes por lo que dice el índice, no por la carpeta."""
    ruta = tmp_path / "trampa.xlsx"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as paquete:
        paquete.writestr("xl/media/sharedStrings.xml", bytes(21 * MB))
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("hoja", ruta)


def test_rqf84_partir_un_pdf_tiene_un_tope_de_trabajo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Con un recurso enorme compartido por todas las páginas, ningún tramo cabe."""
    ruta = tmp_path / "o.pdf"
    ruta.write_bytes(_pdf(300))
    escrituras: list[int] = []
    escribir = pypdf.PdfWriter.write

    def contar(escritor: pypdf.PdfWriter, destino: Any) -> Any:
        escrituras.append(1)
        return escribir(escritor, destino)

    monkeypatch.setattr(pypdf.PdfWriter, "write", contar)
    assert trocear_pdf(ruta, tmp_path, 10) == []
    assert len(escrituras) <= 40
