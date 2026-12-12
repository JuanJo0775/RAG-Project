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
            candidato = {
                "content": {"parts": [{"text": json.dumps(PROPUESTA)}]},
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
