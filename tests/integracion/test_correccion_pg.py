"""RQF-21, RQF-42: de qué habla un mensaje, y corregirlo en la base."""

from datetime import date

import psycopg

from rag.adaptadores.postgres.correccion import CorreccionesPostgres
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres
from rag.dominio.correccion import Correccion
from rag.dominio.organizacion import Catalogo, Resolucion, Valor, resolver
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _persona
from tests.integracion.test_organizacion_pg import _despues
from tests.integracion.test_preguntas_pg import _organizado

CIENCIAS = Valor("Ciencias", "Asignatura", "valor", "usuario", 1.0, "")


def _resolver(catalogo: Catalogo) -> Resolucion:
    return resolver(catalogo, (CIENCIAS,))


def test_rqf42_se_corrige_lo_del_mensaje_citado_y_se_recuerda(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        archivo, pregunta = await _organizado(base, persona)
        repo = CorreccionesPostgres(base)
        await repo.ligar(persona.espacio_id, "100", "55", [archivo], pregunta.id)
        assert await repo.referido(persona, "100", "999") is None
        referido = await repo.referido(persona, "100", "55")
        assert referido is not None and referido.pregunta is not None
        [elemento] = referido.elementos
        assert [t.nombre for t in elemento.temas] == ["Castellano"]
        with psycopg.connect(base) as c:
            [mensaje] = c.execute("SELECT mensaje FROM recepcion LIMIT 1").fetchone() or [""]
        propio = await repo.referido(persona, "100", mensaje)  # citando su propio envío
        assert propio is not None and propio.elementos[0].id == elemento.id

        cambios = Correccion("Salida", date(2026, 7, 10), "dia", ("castellano",), (CIENCIAS,))
        await repo.corregir(persona, [elemento.id], cambios, "era de ciencias", _resolver)
        despues = await repo.referido(persona, "100", "55")
        assert despues is not None
        [corregido] = despues.elementos
        assert (corregido.titulo, corregido.fecha) == ("Salida", date(2026, 7, 10))
        assert [t.nombre for t in corregido.temas] == ["Ciencias"]

        organizacion = OrganizacionPostgres(base)
        with psycopg.connect(base) as c:
            c.execute("UPDATE contexto SET estado = 'pendiente'")
        contexto = await organizacion.tomar(_despues())
        assert contexto is not None
        material = await organizacion.material(contexto)
        assert material.aclaraciones == ("era de ciencias",)

    ejecutar(caso())
    with psycopg.connect(base) as c:
        assert c.execute("SELECT count(*) FROM evento WHERE accion = 'correccion'").fetchone() == (
            1,
        )
        assert c.execute("SELECT autor FROM relacion WHERE estado = 'rechazada'").fetchall() == [
            ("usuario",)
        ]


def test_ds10_lo_corregido_en_un_espacio_sensible_no_llega_despues_a_la_ia(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        archivo, _ = await _organizado(base, persona)
        repo = CorreccionesPostgres(base)
        await repo.ligar(persona.espacio_id, "100", "55", [archivo])
        referido = await repo.referido(persona, "100", "55")
        assert referido is not None
        with psycopg.connect(base) as c:
            c.execute("UPDATE espacio SET sensible = true")
        ids = [referido.elementos[0].id]
        await repo.corregir(
            persona, ids, Correccion("Dato reservado"), "título: Dato reservado", _resolver
        )
        with psycopg.connect(base) as c:
            c.execute("UPDATE espacio SET sensible = false")
            c.execute("UPDATE contexto SET estado = 'pendiente'")
        organizacion = OrganizacionPostgres(base)
        contexto = await organizacion.tomar(_despues())
        assert contexto is not None
        assert (await organizacion.material(contexto)).aclaraciones == ()

    ejecutar(caso())
