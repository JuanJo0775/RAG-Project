"""Las copias de una cuenta en todos los espacios (RQF-81).

Usa la conexión dueña, como `sistema.py`: cruza espacios y no lee nombres ni contenido.
"""

from uuid import UUID

import psycopg

from rag.adaptadores.postgres import sistema


class RetiroPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def pendientes(self, cuenta: str) -> list[tuple[UUID, UUID]]:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "SELECT espacio_id, archivo_id FROM copia WHERE cuenta = %s ORDER BY tamano",
                (cuenta,),
            )
            return [(f[0], f[1]) for f in await cursor.fetchall()]

    async def copias_por_archivo(self) -> int:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "SELECT coalesce(max(n), 0) FROM"
                " (SELECT count(*) AS n FROM copia GROUP BY archivo_id) AS por_archivo"
            )
            fila = await cursor.fetchone()
        return int(fila[0]) if fila else 0

    async def usado(self) -> dict[str, int]:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute("SELECT cuenta, usado FROM uso_de_cuenta")
            return {str(f[0]): int(f[1]) for f in await cursor.fetchall()}

    async def mayor(self, cuenta: str) -> int:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "SELECT coalesce(max(tamano), 0) FROM copia WHERE cuenta = %s", (cuenta,)
            )
            fila = await cursor.fetchone()
        return int(fila[0]) if fila else 0

    async def muestra(self, cuenta: str) -> str | None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "SELECT objeto FROM copia WHERE cuenta = %s ORDER BY tamano LIMIT 1", (cuenta,)
            )
            fila = await cursor.fetchone()
        return str(fila[0]) if fila else None

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        await sistema.quitar_copia(self._url, espacio_id, archivo_id, cuenta)

    async def instantaneas(self, cuenta: str) -> list[str]:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute("SELECT nombre FROM instantanea WHERE cuenta = %s", (cuenta,))
            return [str(f[0]) for f in await cursor.fetchall()]

    async def olvidar_instantanea(self, nombre: str, cuenta: str) -> None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            await c.execute(
                "DELETE FROM instantanea WHERE nombre = %s AND cuenta = %s", (nombre, cuenta)
            )
