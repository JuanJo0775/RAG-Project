"""RQF-18, RQF-21, RQF-23, RQF-41: preguntar, aprender la respuesta y deshacer."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres
from rag.adaptadores.postgres.preguntas import PreguntasPostgres
from rag.dominio.organizacion import Asignado, Catalogo, Entidad
from rag.dominio.persona import Persona
from rag.puertos.organizacion import Ficha, Pregunta, Registro
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _guardar, _persona
from tests.integracion.test_organizacion_pg import _entender, _tomar

CASTELLANO = Entidad(uuid7(), "Castellano", None, "valor")


async def _organizado(base: str, persona: Persona) -> tuple[UUID, Pregunta]:
    """Un archivo organizado con «Lengua castellana», parecido a lo que ya había."""
    repo = OrganizacionPostgres(base)
    archivo = await _guardar(base, persona, "acta.pdf", "documento", "1")
    await _entender(base)
    pregunta = Pregunta(uuid7(), "Lengua castellana", CASTELLANO, (archivo,))

    def registro(_: Catalogo, __: object) -> Registro:
        valor = Asignado(CASTELLANO, "propuesta", 0.7, "", "Lengua castellana")
        ficha = Ficha(
            archivo,
            "Acta del taller",
            "ia",
            date(2026, 7, 12),
            "dia",
            "usuario",
            "acta del taller acta.pdf",
            ((valor, "pertenece_a"),),
        )
        return Registro((ficha,), (CASTELLANO,), preguntas=(pregunta,))

    hecho = await repo.registrar(await _tomar(repo), registro)
    assert hecho is not None and hecho.preguntas == (pregunta,)
    return archivo, pregunta


def _filas(base: str, consulta: str) -> list[tuple[object, ...]]:
    consultas = {
        "relaciones": "SELECT n.nombre, r.estado FROM relacion r"
        " JOIN entidad n ON n.id = r.destino_id ORDER BY 1, 2",
        "alias": "SELECT nombre, alias FROM entidad ORDER BY 1",
        "elemento": "SELECT titulo, titulo_origen, fecha_origen FROM elemento",
        "eventos": "SELECT accion FROM evento WHERE accion = 'deshacer_organizacion'",
    }
    with psycopg.connect(base) as c:
        return c.execute(consultas[consulta]).fetchall()


def test_rqf21_si_es_lo_mismo_el_nombre_queda_como_alias(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        _, pregunta = await _organizado(base, persona)
        preguntas = PreguntasPostgres(base)
        assert [p.id for p in await preguntas.abiertas(persona)] == [pregunta.id]
        hecha = await preguntas.responder(persona, pregunta.id, True)
        assert hecha is not None and hecha.dicho == "Lengua castellana"
        assert await preguntas.responder(persona, pregunta.id, True) is None  # ya respondida
        assert await preguntas.abiertas(persona) == []

    ejecutar(caso())
    assert _filas(base, "relaciones") == [("Castellano", "confirmada")]
    assert _filas(base, "alias") == [("Castellano", ["Lengua castellana"])]


def test_rqf21_si_no_es_lo_mismo_se_separa_con_lo_suyo(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        _, pregunta = await _organizado(base, persona)
        assert await PreguntasPostgres(base).responder(persona, pregunta.id, False) is not None

    ejecutar(caso())
    assert _filas(base, "relaciones") == [
        ("Castellano", "rechazada"),
        ("Lengua castellana", "confirmada"),
    ]


def test_rqf23_deshacer_vuelve_al_nombre_y_deja_constancia(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _organizado(base, persona)
        preguntas = PreguntasPostgres(base)
        ultima = await preguntas.ultima(persona)
        assert ultima is not None and ultima.titulos == ("Acta del taller",)
        assert await preguntas.deshacer(persona, ultima.contexto_id) == 1
        assert await preguntas.deshacer(persona, ultima.contexto_id) == 0
        assert await preguntas.ultima(persona) is None
        assert await preguntas.abiertas(persona) == []

    ejecutar(caso())
    assert _filas(base, "elemento") == [("acta.pdf", "nombre", "envio")]
    assert _filas(base, "relaciones") == [("Castellano", "rechazada")]
    assert _filas(base, "eventos") == [("deshacer_organizacion",)]


def test_rqf41_se_recuerda_una_sola_vez_a_los_siete_dias(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        _, pregunta = await _organizado(base, persona)
        preguntas = PreguntasPostgres(base)
        ahora = datetime.now(UTC)
        assert await preguntas.por_recordar(ahora) == []
        proxima = await preguntas.proximo_recordatorio()
        assert proxima is not None and proxima > ahora + timedelta(days=6)
        [recordatorio] = await preguntas.por_recordar(ahora + timedelta(days=8))
        assert (recordatorio.conversacion, recordatorio.pregunta.id) == ("100", pregunta.id)
        assert await preguntas.por_recordar(ahora + timedelta(days=30)) == []
        assert await preguntas.proximo_recordatorio() is None

    ejecutar(caso())


def test_adr026_vaciar_se_lleva_las_preguntas(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _organizado(base, persona)
        objetos = {("rag-gmail", "o1")}
        assert await sistema.borrar_filas_del_espacio(base, persona.espacio_id, False, objetos)
        assert await PreguntasPostgres(base).abiertas(persona) == []

    ejecutar(caso())


def test_rnf31_a_quien_ya_no_esta_en_el_espacio_no_se_le_recuerda_nada(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _organizado(base, persona)
        with psycopg.connect(base) as c:
            c.execute("UPDATE membresia SET baja = now()")
        preguntas = PreguntasPostgres(base)
        assert await preguntas.por_recordar(datetime.now(UTC) + timedelta(days=8)) == []
        assert await preguntas.proximo_recordatorio() is None

    ejecutar(caso())
