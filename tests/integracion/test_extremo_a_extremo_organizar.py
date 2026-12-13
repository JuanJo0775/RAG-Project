"""RQF-14, RQF-16: de «Guardar» a «Organizado», con la IA simulada."""

import json
import time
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
    def __init__(self) -> None:
        super().__init__()
        self.paquetes: list[bytes] = []  # los envíos de documentos

    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path.endswith("/sendDocument"):
            self.paquetes.append(pedido.read())
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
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


class ChatConPlanes(base_2c.Chat):
    """Dos versiones de un plan ficticio: cambia la fecha de la evaluación."""

    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if ruta.endswith("/getFile"):
            archivo = json.loads(pedido.content)["file_id"]
            return httpx.Response(200, json={"ok": True, "result": {"file_path": archivo}})
        if "/file/" in ruta:
            marca = ruta.rsplit("/", 1)[-1]
            return httpx.Response(200, content=f"Plan de castellano {marca}".encode())
        if pedido.url.host == "generativelanguage.googleapis.com":
            fecha = "2026-08-22" if "plan-b" in pedido.content.decode() else "2026-08-15"
            elemento = PROPUESTA["elementos"][0] | {
                "titulo": "Plan de clase",
                "datos": [{"asunto": "evaluación", "atributo": "fecha", "valor": fecha}],
            }
            parte = {"text": json.dumps({"elementos": [elemento]})}
            candidato = {"content": {"parts": [parte]}, "finishReason": "STOP"}
            return httpx.Response(200, json={"candidates": [candidato]})
        return super().recibir(pedido)


def test_rqf19_una_version_nueva_se_confirma_y_su_dato_queda_vigente(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConPlanes)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        for marca, nombre in (("plan-a", "plan de clase.txt"), ("plan-b", "plan de clase v2.txt")):
            antes = len(chat.salida)
            chat.enviar("100", text="📥 Guardar")
            chat.ver("100", "Guardando en", antes)
            documento = {"file_id": marca, "file_unique_id": marca, "file_name": nombre}
            chat.enviar("100", document=documento | {"mime_type": "text/plain", "file_size": 40})
            chat.ver("100", "Guardado", antes)
            chat.enviar("100", text="✅ Terminar")
            aviso, botones = chat.ver("100", "Organizado", antes)
        assert "es una versión nueva de" in aviso and "1 más en /pendientes" in aviso
        antes = len(chat.salida)
        chat.tocar("100", next(b for b in botones if b.startswith("preg:s:")))
        chat.ver("100", "versión vigente", antes)
        antes = len(chat.salida)
        chat.enviar("100", text="/pendientes")
        chat.ver("100", "No tienes preguntas", antes)
    with psycopg.connect(base) as c:
        assert c.execute("SELECT valor, vigencia FROM afirmacion ORDER BY valor").fetchall() == [
            ("2026-08-15", "sustituida"),
            ("2026-08-22", "vigente"),
        ]


class ChatQueCorrige(ChatQueOrganiza):
    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        if "corrige cómo quedaron" in pedido.content.decode("utf-8", "ignore"):
            fecha = {"valor": "2026-07-10", "precision": "dia"}
            cambios = {"titulo": "Salida al museo", "fecha": fecha}
            parte = {"text": json.dumps(cambios)}
            candidato = {"content": {"parts": [parte]}, "finishReason": "STOP"}
            return httpx.Response(200, json={"candidates": [candidato]})
        return super().recibir(pedido)


def test_rqf42_responder_al_aviso_corrige_lo_organizado(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatQueCorrige)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        chat.enviar("100", text=NOTA)
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Organizado")
        antes = len(chat.salida)
        # El simulador da message_id 1 a todo lo que el bot envía.
        chat.enviar("100", text="fue el 10, la salida", reply_to_message={"message_id": 1})
        chat.ver("100", "Corregido", antes)
    with psycopg.connect(base) as c:
        assert c.execute("SELECT titulo, fecha::text, titulo_origen FROM elemento").fetchall() == [
            ("Salida al museo", "2026-07-10", "usuario")
        ]


class ChatQueInterpreta(ChatQueOrganiza):
    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        if "Convierte lo que alguien pide" in pedido.content.decode("utf-8", "ignore"):
            consulta = {"entidades": ["Castellano"], "desde": "2026-01-01", "hasta": "2026-01-31"}
            parte = {"text": json.dumps(consulta)}
            candidato = {"content": {"parts": [parte]}, "finishReason": "STOP"}
            return httpx.Response(200, json={"candidates": [candidato]})
        return super().recibir(pedido)


def test_rqf24_una_frase_encuentra_por_tema_y_dice_lo_que_aflojo(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatQueInterpreta)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        chat.enviar("100", text=NOTA)
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Organizado")
        antes = len(chat.salida)
        chat.enviar("100", text="lo de esa materia en enero pasado")
        texto, botones = chat.ver("100", "1 resultado", antes)
        assert "Castellano" in texto and "aflojé la fecha" in texto
        assert any(b.startswith("ver:") for b in botones)


def test_rqf28_lo_encontrado_llega_junto_en_un_zip(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    monkeypatch.setattr(base_2c, "Chat", ChatQueOrganiza)  # type: ignore[attr-defined]
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        assert isinstance(chat, ChatQueOrganiza)
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        for n, nota in enumerate(("primera nota ficticia", "segunda nota ficticia"), 1):
            chat.enviar("100", text=nota)
            chat.ver("100", f"{n} nota")
        chat.enviar("100", text="✅ Terminar")
        antes = len(chat.salida)
        chat.enviar("100", text="notas")
        _, botones = chat.ver("100", "2 resultados", antes)
        chat.tocar("100", next(b for b in botones if b.startswith("zip:")))
        limite = time.monotonic() + 60
        while not chat.paquetes and time.monotonic() < limite:
            time.sleep(0.2)
    assert len(chat.paquetes) == 1 and b".zip" in chat.paquetes[0]


class ChatQueRedacta(ChatQueOrganiza):
    def recibir(self, pedido: httpx.Request) -> httpx.Response:
        cuerpo = pedido.content.decode("utf-8", "ignore")
        if "Redacta el informe" in cuerpo:
            parrafo = {"texto": "Hubo un taller de castellano.", "fuentes": ["f1"]}
            informe = {"titulo": "Taller", "secciones": [{"titulo": "Q", "parrafos": [parrafo]}]}
            parte = {"text": json.dumps(informe)}
        elif "Comprueba un informe" in cuerpo:
            parte = {"text": json.dumps({"sin_apoyo": []})}
        else:
            return super().recibir(pedido)
        candidato = {"content": {"parts": [parte]}, "finishReason": "STOP"}
        return httpx.Response(200, json={"candidates": [candidato]})


def test_rqf31_un_informe_pedido_se_entrega_sin_esperar_otro_envio(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatQueRedacta)  # type: ignore[attr-defined]
    entorno = {"RAG_GEMINI_API_KEY_TRANSCRIBIR": "clave-inventada"}
    with base_2c.bot(base, tmp_path, ejecutable, entorno) as chat:
        chat.enviar("100", text="/start")
        chat.ver("100", "Hola")
        chat.enviar("100", text="📥 Guardar")
        chat.ver("100", "Guardando en")
        chat.enviar("100", text=NOTA)
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Organizado")
        time.sleep(1)  # que las colas queden dormidas
        chat.enviar("100", text="hazme un informe de castellano")
        chat.ver("100", "Preparo el informe")
        assert isinstance(chat, ChatQueRedacta)
        limite = time.monotonic() + 20
        while len(chat.paquetes) < 2 and time.monotonic() < limite:
            time.sleep(0.1)
        assert len(chat.paquetes) == 2  # Word y PDF
