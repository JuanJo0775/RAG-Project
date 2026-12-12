"""RQF-66: los botones editan su mensaje; lo demás llega como mensaje nuevo."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from rag.aplicacion.respuesta import responder
from rag.dominio.mensaje import Boton, Mensaje
from tests.unit.dobles_canal import CanalFalso


def mensaje(toque: str = "") -> Mensaje:
    return Mensaje("telegram", "100", "42", "100", "Ana", True, "", datetime.now(UTC), (), toque)


def test_rqf66_un_toque_edita_el_mensaje_del_toque() -> None:
    canal = CanalFalso()
    asyncio.run(responder(canal, mensaje(uuid4().hex), "hola", ((Boton("Sí", "si"),),)))
    assert canal.editados == [("42", "hola")] and canal.nuevos == []
    assert canal.botones["100"] == ["si"]


def test_rqf66_un_texto_envia_uno_nuevo() -> None:
    canal = CanalFalso()
    asyncio.run(responder(canal, mensaje(), "hola"))
    assert canal.nuevos == [("100", "hola")] and canal.editados == []


def test_rqf66_si_editar_falla_se_envia_uno_nuevo() -> None:
    canal = CanalFalso()
    canal.no_edita = True  # mensaje viejo o que Telegram ya no deja editar
    asyncio.run(responder(canal, mensaje(uuid4().hex), "hola"))
    assert canal.nuevos == [("100", "hola")]


def test_rqf66_con_menu_siempre_se_envia() -> None:
    canal = CanalFalso()  # el teclado de abajo solo se cambia enviando
    asyncio.run(responder(canal, mensaje(uuid4().hex), "listo", menu=(("📊 Estado",),)))
    assert canal.nuevos == [("100", "listo")] and canal.editados == []


def test_rqf66_la_segunda_respuesta_al_mismo_toque_no_pisa_la_primera() -> None:
    canal, tocado = CanalFalso(), mensaje(uuid4().hex)

    async def caso() -> None:
        await responder(canal, tocado, "primera")
        await responder(canal, tocado, "segunda")

    asyncio.run(caso())
    assert canal.editados == [("42", "primera")] and canal.nuevos == [("100", "segunda")]
