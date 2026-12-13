"""RQF-18, RQF-23, RQF-41: la pregunta, sus botones, /pendientes, /deshacer y el recordatorio."""

import asyncio
from datetime import datetime
from uuid import UUID, uuid7

from rag.aplicacion.pantallas_preguntas import PantallasDePreguntas, recordar
from rag.dominio.mensaje import Mensaje
from rag.dominio.organizacion import Entidad
from rag.dominio.persona import Persona
from rag.puertos.organizacion import Pregunta
from rag.puertos.preguntas import Organizacion, Recordatorio
from tests.unit.dobles_canal import CanalFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")
CASTELLANO = Entidad(uuid7(), "Castellano", None, "valor")


def _pregunta(dicho: str = "Lengua castellana") -> Pregunta:
    return Pregunta(uuid7(), dicho, CASTELLANO, (uuid7(),))


def _mensaje(toque: str = "") -> Mensaje:
    return Mensaje(
        "telegram", "100", "7", "100", "Ana", True, "", datetime.now(), (), toque=toque, dato=""
    )


class Preguntas:
    def __init__(self, *abiertas: Pregunta) -> None:
        self.lista = list(abiertas)
        self.respuestas: list[tuple[UUID, bool]] = []
        self.organizacion: Organizacion | None = None
        self.deshechas: list[UUID] = []
        self.recordatorios: list[Recordatorio] = []
        self.sueltas: list[str] = []

    async def abiertas(self, persona: Persona) -> list[Pregunta]:
        return self.lista

    async def responder(self, persona: Persona, pregunta_id: UUID, si: bool) -> Pregunta | None:
        hallada = next((p for p in self.lista if p.id == pregunta_id), None)
        if hallada:
            self.lista.remove(hallada)
            self.respuestas.append((pregunta_id, si))
        return hallada

    async def ultima(self, persona: Persona) -> Organizacion | None:
        return self.organizacion

    async def deshacer(self, persona: Persona, contexto_id: UUID) -> int:
        if contexto_id in self.deshechas:
            return 0
        self.deshechas.append(contexto_id)
        return 2

    async def volver_a_aplicar(self, persona: Persona, tipo: str) -> None:
        self.sueltas.append(tipo)

    async def por_recordar(self, ahora: datetime) -> list[Recordatorio]:
        return self.recordatorios

    async def proximo_recordatorio(self) -> datetime | None:
        return None


def _pantallas(repo: Preguntas) -> tuple[PantallasDePreguntas, CanalFalso]:
    canal = CanalFalso()
    return PantallasDePreguntas(repo, canal), canal


def test_rqf41_pendientes_muestra_una_con_sus_botones() -> None:
    primera, segunda = _pregunta(), _pregunta("Ana F.")
    pantallas, canal = _pantallas(Preguntas(primera, segunda))
    assert asyncio.run(pantallas.orden(PERSONA, _mensaje(), "/pendientes")) is True
    [(_, texto)] = canal.nuevos
    assert "«Lengua castellana»" in texto and "«Castellano»" in texto and "1 más" in texto
    assert canal.botones["100"] == [
        f"preg:s:{primera.id.hex}",
        f"preg:n:{primera.id.hex}",
        "preg:l:",
    ]


def test_sin_preguntas_se_dice() -> None:
    pantallas, canal = _pantallas(Preguntas())
    asyncio.run(pantallas.orden(PERSONA, _mensaje(), "/pendientes"))
    assert "No tienes preguntas" in canal.nuevos[0][1]
    assert asyncio.run(pantallas.orden(PERSONA, _mensaje(), "/archivos")) is False


def test_rqf21_responder_una_vez_y_la_segunda_ya_no() -> None:
    pregunta = _pregunta()
    repo = Preguntas(pregunta)
    pantallas, canal = _pantallas(repo)
    for n in ("t1", "t2"):
        asyncio.run(pantallas.toque(PERSONA, _mensaje(n), "preg", f"s:{pregunta.id.hex}"))
    assert repo.respuestas == [(pregunta.id, True)]
    assert "es lo mismo" in canal.vistos[0][1] and "ya estaba respondida" in canal.vistos[1][1]


def test_un_dato_que_no_es_nuestro_no_hace_nada() -> None:
    pantallas, canal = _pantallas(Preguntas())
    for resto in ("s:zz", "x", ""):
        assert asyncio.run(pantallas.toque(PERSONA, _mensaje("a"), "preg", resto)) is True
    assert canal.nuevos == []
    assert asyncio.run(pantallas.toque(PERSONA, _mensaje("b"), "arc", "res")) is False


def test_rqf23_deshacer_pide_confirmar_y_solo_una_vez() -> None:
    repo = Preguntas()
    repo.organizacion = Organizacion(uuid7(), ("Taller", "Foto <1>"))
    pantallas, canal = _pantallas(repo)
    asyncio.run(pantallas.orden(PERSONA, _mensaje(), "/deshacer"))
    assert "Taller" in canal.nuevos[0][1] and "Foto &lt;1&gt;" in canal.nuevos[0][1]
    assert repo.deshechas == []
    dato = repo.organizacion.contexto_id.hex
    asyncio.run(pantallas.toque(PERSONA, _mensaje("u1"), "desh", dato))
    asyncio.run(pantallas.toque(PERSONA, _mensaje("u2"), "desh", dato))
    assert repo.deshechas == [repo.organizacion.contexto_id]
    assert "Deshecho" in canal.vistos[-2][1] and "ya no se puede" in canal.vistos[-1][1]


def test_rqf41_el_recordatorio_va_a_su_conversacion() -> None:
    repo, canal = Preguntas(), CanalFalso()
    repo.recordatorios = [Recordatorio("100", _pregunta())]
    asyncio.run(recordar(repo, canal, datetime.now()))
    [(conversacion, texto)] = canal.nuevos
    assert conversacion == "100" and "Sigue pendiente" in texto


def test_rqf20_la_contradiccion_ofrece_los_dos_valores() -> None:
    pregunta = Pregunta(
        uuid7(), "2026-08-22", None, (), "contradiccion", "2026-08-15", "evaluación unidad 2"
    )
    repo = Preguntas(pregunta)
    pantallas, canal = _pantallas(repo)
    asyncio.run(pantallas.orden(PERSONA, _mensaje(), "/pendientes"))
    assert "evaluación unidad 2" in canal.nuevos[0][1] and "15 ago 2026" in canal.nuevos[0][1]
    asyncio.run(pantallas.toque(PERSONA, _mensaje("v1"), "preg", f"n:{pregunta.id.hex}"))
    assert "Vale «15 ago 2026»" in canal.vistos[-1][1]


def test_rqf19_la_version_se_confirma_o_se_separa() -> None:
    preguntas = [Pregunta(uuid7(), "Plan v2", None, (), "version", "Plan") for _ in range(2)]
    repo = Preguntas(*preguntas)
    pantallas, canal = _pantallas(repo)
    asyncio.run(pantallas.toque(PERSONA, _mensaje("w1"), "preg", f"s:{preguntas[0].id.hex}"))
    asyncio.run(pantallas.toque(PERSONA, _mensaje("w2"), "preg", f"n:{preguntas[1].id.hex}"))
    assert "versión vigente" in canal.vistos[0][1] and "distintos" in canal.vistos[1][1]


def test_rqf22_lo_que_ahora_se_pregunta_se_puede_volver_a_aplicar_solo() -> None:
    pregunta = Pregunta(uuid7(), "2026-07-10", None, (uuid7(),), "fecha", "Taller", "dia")
    repo = Preguntas(pregunta)
    pantallas, canal = _pantallas(repo)
    asyncio.run(pantallas.orden(PERSONA, _mensaje(), "/pendientes"))
    assert "¿La fecha de «Taller» es 10 jul 2026?" in canal.nuevos[0][1]
    assert f"preg:a:{pregunta.id.hex}" in canal.botones["100"]
    asyncio.run(pantallas.toque(PERSONA, _mensaje("t"), "preg", f"a:{pregunta.id.hex}"))
    assert repo.respuestas == [(pregunta.id, True)] and repo.sueltas == ["fecha"]
