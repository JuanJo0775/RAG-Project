"""RQF-84: el texto que se dice sobre un archivo queda ligado a él."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import psycopg

from rag.adaptadores.postgres.acceso_externo import AccesoExternoPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.exportacion import ExportacionPostgres
from rag.adaptadores.postgres.migrar import migrar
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


def _duenos(base: str) -> tuple[Persona, UUID]:
    with psycopg.connect(base) as c:
        espacio, usuario = (
            c.execute("SELECT espacio_id, usuario_id FROM recepcion").fetchone() or ()
        )
        archivo = c.execute("SELECT id FROM archivo").fetchone() or ()
    return Persona(usuario, espacio, "administrador"), archivo[0]


def _sql(base: str, orden: str) -> None:
    with psycopg.connect(base) as c:
        c.execute(orden)


def _para_ia(base: str) -> str:
    """El texto de todos los archivos tal como lo recibiría una IA externa."""
    with psycopg.connect(base) as c:
        espacio, usuario = (
            c.execute("SELECT espacio_id, usuario_id FROM recepcion").fetchone() or ()
        )
        archivos = [f[0] for f in c.execute("SELECT id FROM archivo").fetchall()]
    persona = Persona(usuario, espacio, "administrador")
    externas = ejecutar(AccesoExternoPostgres(base).fuentes(persona, archivos))
    return "\n".join(f.texto for f in externas)


def test_ds10_lo_dicho_siendo_sensible_no_llega_despues_a_una_ia(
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
        _sql(base, "UPDATE espacio SET sensible = true")
        antes = len(chat.salida)
        chat.enviar("100", text="Dato reservado", reply_to_message={"message_id": foto})
        chat.ver("100", "como descripción", antes)
        _sql(base, "UPDATE espacio SET sensible = false")
        _buscar(chat, "reservado", "1 resultado")  # la persona sí lo sigue encontrando
    externo = _para_ia(base)
    assert "una foto" in externo and "reservado" not in externo
    persona, archivo = _duenos(base)
    original = ejecutar(CatalogoPostgres(base).original(persona, archivo))
    assert original is not None and original[1] == ""  # tampoco viaja al mover


def test_ds10_un_texto_sobre_un_archivo_sensible_no_sale_por_su_vecino(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: object,
) -> None:
    monkeypatch.setattr(base_2c, "Chat", ChatConIA)  # type: ignore[attr-defined]
    with base_2c.bot(base, tmp_path, ejecutable, IA) as chat:
        _guardar_foto(chat)
        chat.enviar("100", text="Otra cosa del taller")
        chat.ver("100", "1 nota")
        chat.enviar("100", text="✅ Terminar")
        chat.ver("100", "Organizado")
        _sql(base, "UPDATE elemento SET sensible = true WHERE titulo = 'Riego'")
        antes = len(chat.salida)
        # El aviso «Organizado» nombra los dos (el simulador da message_id 1 a lo del bot).
        chat.enviar("100", text="Dato reservado", reply_to_message={"message_id": 1})
        chat.ver("100", "como descripción", antes)
    externo = _para_ia(base)
    assert "reservado" not in externo


def test_ds10_un_pie_enviado_siendo_sensible_queda_reservado(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    with base_2c.bot(base, tmp_path, ejecutable) as chat:
        _guardar_foto(chat)
        _sql(base, "UPDATE espacio SET sensible = true")
        chat.enviar("100", photo=FOTO, caption="Dato reservado")  # la misma foto, otra vez
        chat.ver("100", "2 fotos")
        _sql(base, "UPDATE espacio SET sensible = false")
    with psycopg.connect(base) as c:
        filas = c.execute("SELECT texto, reservado FROM recepcion WHERE texto = 'Dato reservado'")
        assert filas.fetchall() == [("Dato reservado", True)]


def test_ds10_la_migracion_reserva_lo_que_ya_era_sensible(base_vacia: str) -> None:
    migrar(base_vacia, "0028")
    espacio, usuario = uuid4(), uuid4()
    with psycopg.connect(base_vacia) as c:
        c.execute(
            "INSERT INTO espacio (id, nombre, tamano_bytes, sensible) VALUES (%s, 'e', 1, true)",
            (espacio,),
        )
        c.execute(
            "INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 'telegram', '1')", (usuario,)
        )
        c.execute(
            "INSERT INTO recepcion (id, espacio_id, usuario_id, canal, conversacion, mensaje,"
            " texto, fecha) VALUES (%s, %s, %s, 'telegram', '1', '1', 'pie', now())",
            (uuid4(), espacio, usuario),
        )
    migrar(base_vacia)
    with psycopg.connect(base_vacia) as c:
        assert c.execute("SELECT reservado FROM recepcion").fetchall() == [(True,)]
