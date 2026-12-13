"""RQF-25, RQF-48: el índice en PostgreSQL con pgvector (en el CI; en local puede no estar)."""

import os

import psycopg
import pytest

from rag.adaptadores.postgres.significado import SignificadoPostgres
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _persona
from tests.integracion.test_evolucion_pg import _dato, _envio


def _vector(eje: int) -> list[float]:
    return [1.0 if n == eje else 0.0 for n in range(768)]


def test_se_indexa_lo_organizado_y_se_encuentra_lo_cercano(base: str) -> None:
    async def caso() -> None:
        indice = SignificadoPostgres(base)
        if not await indice.disponible():
            if os.environ.get("CI"):
                pytest.fail("en el CI la base necesita pgvector")
            pytest.skip("esta base no tiene pgvector")
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        pendiente = await indice.siguiente()
        assert pendiente is not None and pendiente.nombre == "plan.docx"
        await indice.guardar(persona.espacio_id, pendiente.archivo_id, [_vector(0), _vector(1)])
        assert await indice.siguiente() is None
        assert await indice.parecidos(persona, _vector(1)) == [(pendiente.archivo_id, 1.0)]
        with psycopg.connect(base) as c:
            c.execute("DELETE FROM significado")
            c.execute("UPDATE espacio SET sensible = true")
        assert await indice.siguiente() is None  # DS-10: nada que mandar fuera
        assert await indice.permitido(persona.espacio_id) is False

    ejecutar(caso())


def test_ds10_lo_organizado_mientras_era_sensible_no_se_indexa(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        with psycopg.connect(base) as c:
            c.execute("UPDATE elemento SET sensible = true")
        assert await SignificadoPostgres(base).siguiente() is None

    ejecutar(caso())


def test_lo_que_no_se_puede_indexar_no_vuelve(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        indice = SignificadoPostgres(base)
        pendiente = await indice.siguiente()
        assert pendiente is not None
        await indice.fallar(persona.espacio_id, pendiente.archivo_id)
        assert await indice.siguiente() is None

    ejecutar(caso())
