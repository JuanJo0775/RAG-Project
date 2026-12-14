"""RQF-84: el texto que se dice sobre un archivo queda ligado a él."""

import json
from pathlib import Path

import httpx
import psycopg

from rag.adaptadores.postgres.exportacion import ExportacionPostgres
from rag.dominio.persona import Persona
from tests.integracion import test_extremo_a_extremo_2c as base_2c
from tests.integracion.conftest import ejecutar
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture

FOTO = [{"file_id": "a", "file_unique_id": "a", "file_size": 1404, "width": 9, "height": 9}]
IA = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}


def _respuesta(datos: object) -> httpx.Response:
    parte = {"text": json.dumps(datos)}
    candidato = {"content": {"parts": [parte]}, "finishReason": "STOP"}
    return httpx.Response(200, json={"candidates": [candidato]})


class ChatConIA(base_2c.Chat):
    """Organiza una foto y una nota que habla de ella; describir no cambia nada."""

    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        if pedido.url.host != "generativelanguage.googleapis.com":
            return super().recibir(pedido)
        cuerpo = pedido.content.decode("utf-8", "ignore")
        if "corrige cómo quedaron" in cuerpo:
            if "fue el 10" in cuerpo:
                return _respuesta({"fecha": {"valor": "2026-07-10", "precision": "dia"}})
            return _respuesta({})
        if "Organiza los archivos" in cuerpo:
            elementos: list[dict[str, object]] = [{"id": "n1", "titulo": "Huerta escolar"}]
            if '\\"id\\": \\"n2\\"' in cuerpo:
                elementos.append({"id": "n2", "titulo": "Riego", "describe": ["n1", "n9"]})
            return _respuesta({"elementos": elementos})
        return _respuesta({"descripcion": "una foto", "texto": ""})


def _buscar(chat: base_2c.Chat, palabra: str, cuantos: str) -> None:
    antes = len(chat.salida)
    chat.enviar("100", text=palabra)
    chat.ver("100", cuantos, antes)


def _dicho(base: str) -> list[tuple[str, str]]:
    with psycopg.connect(base) as c:
        return c.execute(
            "SELECT t.adjunto ->> 'tipo', r.texto FROM tarea t"
            " JOIN recepcion r ON r.id = t.recepcion_id ORDER BY r.fecha, t.id"
        ).fetchall()


def _guardar_foto(chat: base_2c.Chat) -> int:
    chat.enviar("100", text="/start")
    chat.ver("100", "Hola")
    chat.enviar("100", text="📥 Guardar")
    chat.ver("100", "Guardando en")
    foto = chat.enviar("100", photo=FOTO)
    chat.ver("100", "Guardado")
    return foto


def test_rqf84_responder_a_un_archivo_lo_describe_guardando_o_no(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    with base_2c.bot(base, tmp_path, ejecutable) as chat:
        foto = _guardar_foto(chat)
        antes = len(chat.salida)
        chat.enviar("100", text="Siembra de cilantro", reply_to_message={"message_id": foto})
        chat.ver("100", "como descripción", antes)
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Listo")
        antes = len(chat.salida)
        chat.enviar("100", text="Con los de quinto", reply_to_message={"message_id": foto})
        chat.ver("100", "como descripción", antes)
        _buscar(chat, "cilantro", "1 resultado")
        _buscar(chat, "quinto", "1 resultado")
    with psycopg.connect(base) as c:
        espacio, usuario = (
            c.execute("SELECT espacio_id, usuario_id FROM recepcion").fetchone() or ()
        )
    persona = Persona(usuario, espacio, "administrador")
    filas = ejecutar(ExportacionPostgres(base).filas(persona))
    assert "Siembra de cilantro" in filas["archivo"][0]  # lo dicho también se exporta
    # No quedó ninguna nota suelta: todo está junto a la foto.
    assert _dicho(base) == [("foto", "Siembra de cilantro\nCon los de quinto")]


def test_rqf84_una_correccion_respondiendo_sigue_corrigiendo(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConIA)  # type: ignore[attr-defined]
    with base_2c.bot(base, tmp_path, ejecutable, IA) as chat:
        foto = _guardar_foto(chat)
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Organizado")
        antes = len(chat.salida)
        chat.enviar("100", text="fue el 10", reply_to_message={"message_id": foto})
        chat.ver("100", "Corregido", antes)
        antes = len(chat.salida)
        chat.enviar("100", text="Semillero de lechuga", reply_to_message={"message_id": foto})
        chat.ver("100", "como descripción", antes)
        _buscar(chat, "lechuga", "1 resultado")
    with psycopg.connect(base) as c:
        assert c.execute("SELECT fecha::text FROM elemento").fetchall() == [("2026-07-10",)]
    assert _dicho(base) == [("foto", "Semillero de lechuga")]


def test_rqf84_la_nota_que_habla_de_la_foto_queda_ligada_a_ella(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConIA)  # type: ignore[attr-defined]
    with base_2c.bot(base, tmp_path, ejecutable, IA) as chat:
        _guardar_foto(chat)
        chat.enviar("100", text="Aprendimos riego por goteo")
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        aviso, _ = chat.ver("100", "Organizado")
        assert "Ligué tu texto a «Huerta escolar»" in aviso
        _buscar(chat, "goteo", "2 resultados")  # la nota y la foto
    assert _dicho(base) == [("foto", "Aprendimos riego por goteo"), ("nota", "")]
