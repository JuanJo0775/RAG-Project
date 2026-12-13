"""El gasto de IA del mes: una fila por mes, del sistema y sin contenido (C09 §6)."""

import psycopg


class GastoPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def sumar(self, mes: str, micro: int) -> int:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "INSERT INTO gasto_ia AS g (mes, microdolares) VALUES (%s, %s)"
                " ON CONFLICT (mes) DO UPDATE SET microdolares = g.microdolares"
                " + EXCLUDED.microdolares RETURNING microdolares",
                (mes, micro),
            )
            fila = await cursor.fetchone()
        return int(fila[0]) if fila else 0

    async def total(self, mes: str) -> int:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute("SELECT microdolares FROM gasto_ia WHERE mes = %s", (mes,))
            fila = await cursor.fetchone()
        return int(fila[0]) if fila else 0

    async def estrenar_aviso(self, mes: str, porcentaje: int) -> bool:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "UPDATE gasto_ia SET avisado = %s WHERE mes = %s AND avisado < %s",
                (porcentaje, mes, porcentaje),
            )
            return cursor.rowcount == 1


async def fijar_tope_de_ia(database_url: str, micro: int) -> None:
    """Lo que las colas comparan con la parte de cada espacio."""
    async with await psycopg.AsyncConnection.connect(database_url) as c:
        await c.execute(
            "INSERT INTO ajuste_ia (tope_micro) VALUES (%s)"
            " ON CONFLICT (unico) DO UPDATE SET tope_micro = EXCLUDED.tope_micro",
            (micro,),
        )
