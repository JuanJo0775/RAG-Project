"""RQF-02, RQF-11, RNF-19: todo lo que se guarda vuelve byte por byte, cifrado en la nube."""

import io
import json
import time
import zipfile
from pathlib import Path
from uuid import UUID

import httpx
import psycopg

from tests.integracion import test_extremo_a_extremo_2c as base_2c
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture


def _zip() -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as paquete:
        paquete.writestr("uno.txt", "primera hoja ficticia")
        paquete.writestr("carpeta/dos.txt", "segunda hoja ficticia")
    return salida.getvalue()


# Lo que la persona envía: cada uno con un contenido que no se parece a ningún otro.
ENVIOS = {
    "foto1": b"\xff\xd8\xff\xe0" + bytes(range(256)) * 40,
    "pdf1": b"%PDF-1.4\n" + b"contenido ficticio del acta " * 500,
    "zip1": _zip(),
    "txt1": b"Lista ficticia: tiza, borrador y cartulina.\n" * 3,
    "grande": b"%PDF-1.4\n" + bytes(range(256)) * 40_000,  # unos 10 MB
}
NOMBRES = {"pdf1": "acta.pdf", "zip1": "material.zip", "txt1": "lista.txt", "grande": "libro.pdf"}


class ChatConArchivos(base_2c.Chat):
    def __init__(self) -> None:
        super().__init__()
        self.entregados: list[bytes] = []

    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if "/file/" in ruta:
            return httpx.Response(200, content=ENVIOS[ruta.rsplit("/", 1)[-1]])
        if ruta.endswith("/getFile"):
            archivo = json.loads(pedido.content)["file_id"]
            return httpx.Response(200, json={"ok": True, "result": {"file_path": archivo}})
        if ruta.endswith("/sendDocument"):
            self.entregados.append(pedido.read())
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
        if pedido.url.host == "generativelanguage.googleapis.com":
            datos = {"descripcion": "algo ficticio", "resumen": "algo ficticio", "texto": ""}
            candidato = {
                "content": {"parts": [{"text": json.dumps(datos)}]},
                "finishReason": "STOP",
            }
            return httpx.Response(200, json={"candidates": [candidato]})
        return super().recibir(pedido)


def _enviar(chat: base_2c.Chat, clave: str) -> None:
    tamano = len(ENVIOS[clave])
    if clave.startswith("foto"):
        chat.enviar("100", photo=[{"file_id": clave, "file_size": tamano}])
        return
    documento = {"file_id": clave, "file_name": NOMBRES[clave], "file_size": tamano}
    chat.enviar("100", document=documento)


def _esperar(c: psycopg.Connection, consulta: str, esperado: int) -> None:
    limite = time.monotonic() + 90
    consultas = {
        "guardadas": "SELECT count(*) FROM tarea WHERE estado = 'hecha'",
        "archivos": "SELECT count(*) FROM archivo",
    }
    while (fila := c.execute(consultas[consulta]).fetchone()) != (esperado,):
        assert time.monotonic() < limite, (consulta, fila)
        time.sleep(0.1)


def test_rqf11_todo_lo_guardado_vuelve_byte_por_byte(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConArchivos)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        assert isinstance(chat, ChatConArchivos)
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        for clave in ENVIOS:
            _enviar(chat, clave)
        _enviar(chat, "pdf1")  # el mismo otra vez: no se guarda dos veces
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Lo que escribas ahora es para buscar")
        with psycopg.connect(base, autocommit=True) as c:
            _esperar(c, "guardadas", len(ENVIOS) + 1)
            _esperar(c, "archivos", len(ENVIOS))
            filas = c.execute(
                "SELECT DISTINCT adjunto ->> 'referencia', archivo_id FROM tarea"
            ).fetchall()
        archivos: dict[str, UUID] = dict(filas)
        for clave, contenido in ENVIOS.items():
            antes = len(chat.entregados)
            chat.tocar("100", f"orig:{archivos[clave].hex}")
            limite = time.monotonic() + 90
            while len(chat.entregados) == antes and time.monotonic() < limite:
                time.sleep(0.05)
            assert len(chat.entregados) > antes, clave
            assert contenido in chat.entregados[-1], clave
    nube = [p.read_bytes() for p in (tmp_path / "uno").rglob("*") if p.is_file()]
    assert len(nube) == len(ENVIOS)
    for contenido in ENVIOS.values():  # en la nube nada va en claro
        assert not any(contenido[:200] in objeto for objeto in nube)
