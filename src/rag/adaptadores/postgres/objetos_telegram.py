"""En qué mensaje quedó cada objeto guardado en Telegram (ADR-050). Tabla sin espacio."""

import psycopg


class ObjetosTelegramPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def anotar(self, objeto: str, chat: str, mensaje: str, referencia: str) -> None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            await c.execute(
                "INSERT INTO objeto_telegram (objeto, chat, mensaje, referencia) "
                "VALUES (%s, %s, %s, %s) ON CONFLICT (objeto) DO UPDATE "
                "SET chat = excluded.chat, mensaje = excluded.mensaje, "
                "referencia = excluded.referencia",
                (objeto, chat, mensaje, referencia),
            )

    async def buscar(self, objeto: str) -> tuple[str, str, str] | None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(
                "SELECT chat, mensaje, referencia FROM objeto_telegram WHERE objeto = %s",
                (objeto,),
            )
            fila = await cursor.fetchone()
        return (fila[0], fila[1], fila[2]) if fila else None

    async def olvidar(self, objeto: str) -> None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            await c.execute("DELETE FROM objeto_telegram WHERE objeto = %s", (objeto,))
