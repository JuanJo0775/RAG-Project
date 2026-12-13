"""Instantáneas hechas y copias comprobadas; lo que cruza espacios va en sistema.py."""

from datetime import datetime
from uuid import UUID

import psycopg

from rag.adaptadores.postgres import sistema
from rag.dominio.archivo import Copia
from rag.puertos.operacion import CopiaPorVerificar


class InstantaneasPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def marca_de_la_ultima(self) -> str:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute("SELECT marca FROM instantanea ORDER BY creada DESC LIMIT 1")
            fila = await cursor.fetchone()
        return str(fila[0]) if fila else ""

    async def anotar(self, nombre: str, cuenta: str, marca: str) -> None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            await c.execute(
                "INSERT INTO instantanea (nombre, cuenta, marca) VALUES (%s, %s, %s)"
                " ON CONFLICT (nombre, cuenta) DO UPDATE SET marca = EXCLUDED.marca,"
                " creada = now()",
                (nombre, cuenta, marca),
            )

    async def todas(self) -> list[tuple[str, str]]:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute("SELECT nombre, cuenta FROM instantanea ORDER BY nombre")
            return [(str(f[0]), str(f[1])) for f in await cursor.fetchall()]

    async def olvidar(self, nombre: str, cuenta: str) -> None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            await c.execute(
                "DELETE FROM instantanea WHERE nombre = %s AND cuenta = %s", (nombre, cuenta)
            )


class VerificacionesPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def por_verificar(self, ahora: datetime) -> list[CopiaPorVerificar]:
        filas = await sistema.copias_por_verificar(self._url, ahora)
        return [CopiaPorVerificar(e, a, Copia(c, o, h, t)) for e, a, c, o, h, t in filas]

    async def marcar_verificada(self, archivo_id: UUID, cuenta: str, cuando: datetime) -> None:
        await sistema.marcar_verificada(self._url, archivo_id, cuenta, cuando)

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        await sistema.quitar_copia(self._url, espacio_id, archivo_id, cuenta)
