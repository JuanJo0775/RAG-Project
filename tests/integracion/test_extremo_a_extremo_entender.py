"""RQF-07, RQF-08: de Telegram a las nubes, a la IA simulada y de vuelta."""

import io
import json
import time
import wave
from pathlib import Path

import httpx
import psycopg

from tests.integracion import test_extremo_a_extremo_2c as base_2c
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture

DICHO = "la reunión ficticia del taller de lectura es el doce de julio"


def _wav() -> bytes:
    salida = io.BytesIO()
    with wave.open(salida, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\0\0" * 8000 * 8)
    return salida.getvalue()


class ChatConAudio(base_2c.Chat):
    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        if "/file/" in pedido.url.path:
            return httpx.Response(200, content=_wav())
        if pedido.url.host == "generativelanguage.googleapis.com":
            texto = json.dumps({"segmentos": [{"inicio": 0, "fin": 8, "texto": DICHO}]})
            candidato = {"content": {"parts": [{"text": texto}]}, "finishReason": "STOP"}
            return httpx.Response(200, json={"candidates": [candidato]})
        return super().recibir(pedido)


def test_rqf08_un_audio_termina_en_texto_y_sin_el_audio(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConAudio)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", voice={"file_id": "v1", "duration": 8, "file_size": 128_044})
        aviso, _ = chat.ver("100", "Transcripción de")
        assert DICHO in aviso and "El audio se borra" in aviso
        # El aviso sale antes de borrar (la persona ve el texto primero): se espera a la base.
        with psycopg.connect(base, autocommit=True) as c:
            limite = time.monotonic() + 60
            estado = "SELECT estado FROM analisis"
            while c.execute(estado).fetchone() != ("hecha",) and time.monotonic() < limite:
                time.sleep(0.1)
            assert c.execute(estado).fetchone() == ("hecha",)
            assert c.execute("SELECT count(*) FROM copia").fetchone() == (0,)
        assert [p for p in (tmp_path / "uno").rglob("*") if p.is_file()] == []
        antes = len(chat.salida)
        chat.enviar("100", text="taller de lectura")
        _, botones = chat.ver("100", "resultado", antes)
        ver = next(b for b in botones if b.startswith("ver:"))
        chat.tocar("100", ver)
        chat.ver("100", DICHO, antes + 1)


def test_rqf02_una_nota_se_guarda_en_el_modo_guardar_y_se_vuelve_a_leer(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConAudio)  # type: ignore[attr-defined]
    nota = "Comprar tiza para el taller ficticio"
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        chat.enviar("100", text=nota)
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Lo que escribas ahora es para buscar")
        with psycopg.connect(base, autocommit=True) as c:
            estado = "SELECT estado FROM analisis"
            limite = time.monotonic() + 60
            while c.execute(estado).fetchone() != ("hecha",) and time.monotonic() < limite:
                time.sleep(0.1)
            assert c.execute(estado).fetchone() == ("hecha",)
            assert c.execute("SELECT pendiente FROM sesion").fetchone() == (None,)
            # Guardada la nota, su contenido no queda en claro ni en lo recibido ni en la tarea;
            # solo su nombre (la primera línea), como el de cualquier archivo.
            textos = c.execute("SELECT texto FROM recepcion WHERE texto LIKE '%tiza%'").fetchall()
            assert textos == []
            assert c.execute("SELECT adjunto ->> 'referencia' FROM tarea").fetchall() == [("",)]
        antes = len(chat.salida)
        chat.enviar("100", text="tiza")
        _, botones = chat.ver("100", "resultado", antes)
        chat.tocar("100", next(b for b in botones if b.startswith("ver:")))
        chat.ver("100", nota, antes + 1)
    guardado = [p.read_bytes() for p in (tmp_path / "uno").rglob("*") if p.is_file()]
    assert len(guardado) == 1 and nota.encode() not in guardado[0]  # cifrada en la nube
