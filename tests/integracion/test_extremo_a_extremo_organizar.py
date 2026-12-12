"""RQF-14, RQF-16: de «Guardar» a «Organizado», con la IA simulada."""

import json
from pathlib import Path

import httpx
import psycopg

from tests.integracion import test_extremo_a_extremo_2c as base_2c
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture

NOTA = "El 12 de julio hicimos el taller ficticio de castellano"
PROPUESTA = {
    "elementos": [
        {
            "id": "n1",
            "titulo": "Taller de lectura",
            "fecha": {"valor": "2026-07-12", "precision": "dia", "origen": "usuario"},
            "valores": [
                {
                    "nombre": "Castellano",
                    "dimension": "Asignatura",
                    "clase": "valor",
                    "origen": "usuario",
                    "confianza": 0.9,
                }
            ],
        }
    ]
}


class ChatQueOrganiza(base_2c.Chat):
    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        if pedido.url.host == "generativelanguage.googleapis.com":
            respuesta = json.dumps(PROPUESTA)
            if "lengua castellana" in pedido.content.decode():  # el segundo envío
                respuesta = respuesta.replace('"Castellano"', '"Lengua castellana"')
            candidato = {
                "content": {"parts": [{"text": respuesta}]},
                "finishReason": "STOP",
            }
            return httpx.Response(200, json={"candidates": [candidato]})
        return super().recibir(pedido)


def test_rqf14_al_terminar_de_guardar_se_organiza_y_se_avisa(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatQueOrganiza)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        chat.enviar("100", text=NOTA)
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        aviso, _ = chat.ver("100", "Organizado")
        assert "Taller de lectura · 12 jul 2026" in aviso
        assert "Asignatura: Castellano (nuevo)" in aviso
        for pedido in ("castellano", "asignatura julio", "talleres de lectura 12 julio"):
            antes = len(chat.salida)
            chat.enviar("100", text=pedido)
            _, botones = chat.ver("100", "1 resultado", antes)
            assert any(b.startswith("ver:") for b in botones), pedido
    with psycopg.connect(base) as c:
        assert c.execute("SELECT titulo, fecha_origen FROM elemento").fetchall() == [
            ("Taller de lectura", "usuario")
        ]
        assert c.execute("SELECT estado FROM contexto").fetchall() == [("hecha",)]


def test_rqf21_una_duda_se_pregunta_se_responde_y_lo_ultimo_se_deshace(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatQueOrganiza)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        envios = ((NOTA, "1 nota"), ("Otra actividad de lengua castellana", "2 notas"))
        for texto, guardado in envios:  # el aviso de «Guardado» suma lo de hace poco
            antes = len(chat.salida)
            chat.enviar("100", text="📥 Guardar")
            chat.ver("100", "Guardando en", antes)
            chat.enviar("100", text=texto)
            chat.ver("100", guardado, antes)
            chat.enviar("100", text="✅ Terminar")
            aviso, botones = chat.ver("100", "Organizado", antes)
        assert "«Lengua castellana» es lo mismo que «Castellano»" in aviso
        antes = len(chat.salida)
        chat.tocar("100", next(b for b in botones if b.startswith("preg:s:")))
        chat.ver("100", "es lo mismo que", antes)
        antes = len(chat.salida)
        chat.enviar("100", text="/deshacer")
        _, botones = chat.ver("100", "¿Deshago", antes)
        chat.tocar("100", botones[0])
        chat.ver("100", "Deshecho: 1 archivo", antes)
    with psycopg.connect(base) as c:
        assert c.execute("SELECT alias FROM entidad WHERE nombre = 'Castellano'").fetchone() == (
            ["Lengua castellana"],
        )
        assert c.execute("SELECT count(*) FROM elemento WHERE titulo_origen = 'ia'").fetchone() == (
            1,
        )
