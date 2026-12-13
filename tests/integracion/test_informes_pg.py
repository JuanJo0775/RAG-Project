"""RQF-31: el encargo en PostgreSQL, con sus fuentes y lo que nunca sale."""

from datetime import UTC, datetime, timedelta

import psycopg

from rag.adaptadores.postgres.informes import InformesPostgres
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _persona
from tests.integracion.test_evolucion_pg import _dato, _envio


def test_rqf31_un_encargo_se_toma_se_termina_y_recuerda_sus_citas(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        with psycopg.connect(base) as c:
            [archivo] = c.execute("SELECT id FROM archivo").fetchone()  # type: ignore[misc]
        repo = InformesPostgres(base)
        ahora = datetime.now(UTC) + timedelta(seconds=5)
        assert await repo.proxima() is None
        await repo.encargar(persona, "100", "informe de julio", [archivo])
        encargo = await repo.tomar(ahora)
        assert encargo is not None and encargo.intentos == 1 and encargo.archivos == (archivo,)
        assert await repo.puede_recibir(encargo) and await repo.permitido(persona.espacio_id)
        material = await repo.material(encargo)
        assert [f.nombre for f in material.fuentes] == ["plan.docx"]
        assert [a.valor for a in material.afirmaciones] == ["2026-08-15"]
        await repo.reintentar(encargo, ahora + timedelta(hours=1))
        assert await repo.tomar(ahora) is None and await repo.proxima() is not None
        await repo.terminar(encargo, "Informe", "m", [archivo], '{"titulo": "Informe"}')
        assert await repo.citados(persona, encargo.id) == [archivo]
        assert await repo.proxima() is None
        with psycopg.connect(base) as c:
            fila = c.execute("SELECT contenido ->> 'titulo' FROM resultado").fetchone()
            assert fila == ("Informe",)
            c.execute("UPDATE elemento SET sensible = true")
        apartado = await repo.material(encargo)
        assert apartado.fuentes == () and apartado.apartadas == 1  # DS-10

    ejecutar(caso())
