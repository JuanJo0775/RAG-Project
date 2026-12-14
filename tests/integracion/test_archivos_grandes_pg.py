"""RQF-84: el tope de cada archivo sigue lo que el canal sabe bajar."""

from pathlib import Path

import psycopg

from tests.integracion.conftest import ejecutar

VIEJO, NUEVO = 50 * 1024 * 1024, 200 * 1024 * 1024


def test_rqf84_los_espacios_nacen_con_200_mb(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        async with await psycopg.AsyncConnection.connect(base) as c:
            cursor = await c.execute(
                "SELECT column_default FROM information_schema.columns"
                " WHERE table_name = 'espacio' AND column_name = 'tamano_max'"
            )
            fila = await cursor.fetchone()
            assert fila is not None and str(NUEVO) in str(fila[0])

    ejecutar(caso())
