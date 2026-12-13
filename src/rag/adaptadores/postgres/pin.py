"""El PIN de cada persona: tabla del sistema, sin permisos para rag_app."""

from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg

from rag.dominio.pin import BLOQUEO, FALLOS, Pin
from rag.dominio.teclado import LARGO

_LEER = (
    "SELECT sal, huella, propuesta, esperando, bloqueado_hasta, visto, confirmado_hasta"
    " FROM pin WHERE usuario_id = %s"
)


class PinesPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def _una(self, consulta: str, datos: tuple[Any, ...]) -> tuple[Any, ...] | None:
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute(consulta, datos)
            return await cursor.fetchone() if cursor.description else None

    async def leer(self, usuario_id: UUID) -> Pin | None:
        fila = await self._una(_LEER, (usuario_id,))
        if fila is None:
            return None
        sal, huella, propuesta, *resto = fila
        return Pin(
            bytes(sal),
            bytes(huella) if huella is not None else None,
            bytes(propuesta) if propuesta is not None else None,
            *resto,
        )

    async def esperar(self, usuario_id: UUID, sal: bytes, que: str | None) -> None:
        await self._una(
            "INSERT INTO pin (usuario_id, sal, esperando) VALUES (%s, %s, %s)"
            " ON CONFLICT (usuario_id) DO UPDATE SET esperando = EXCLUDED.esperando, digitos = ''",
            (usuario_id, sal, que),
        )

    async def teclear(self, usuario_id: UUID, tecla: str) -> str | None:
        # Una sola sentencia: dos toques a la vez no pasan del largo.
        fila = await self._una(
            "UPDATE pin SET digitos = CASE WHEN %s = 'b' THEN left(digitos, -1)"
            " ELSE digitos || %s END WHERE usuario_id = %s AND esperando IS NOT NULL"
            " AND (%s = 'b' OR length(digitos) < %s) RETURNING digitos",
            (tecla, tecla, usuario_id, tecla, LARGO),
        )
        return str(fila[0]) if fila else None

    async def proponer(self, usuario_id: UUID, huella: bytes) -> None:
        await self._una("UPDATE pin SET propuesta = %s WHERE usuario_id = %s", (huella, usuario_id))

    async def fijar(self, usuario_id: UUID, ahora: datetime, hasta: datetime) -> None:
        await self._una(
            "UPDATE pin SET huella = propuesta, propuesta = NULL, fallos = 0,"
            " bloqueado_hasta = NULL, visto = %s, confirmado_hasta = %s WHERE usuario_id = %s",
            (ahora, hasta, usuario_id),
        )

    async def confirmar(self, usuario_id: UUID, ahora: datetime, hasta: datetime) -> None:
        await self._una(
            "UPDATE pin SET fallos = 0, bloqueado_hasta = NULL, visto = %s,"
            " confirmado_hasta = %s WHERE usuario_id = %s"
            " AND (bloqueado_hasta IS NULL OR bloqueado_hasta <= %s)",
            (ahora, hasta, usuario_id, ahora),
        )

    async def ver(self, usuario_id: UUID, ahora: datetime) -> None:
        await self._una("UPDATE pin SET visto = %s WHERE usuario_id = %s", (ahora, usuario_id))

    async def fallar(self, usuario_id: UUID, ahora: datetime) -> bool:
        fila = await self._una(
            "UPDATE pin SET fallos = CASE WHEN fallos + 1 >= %s THEN 0 ELSE fallos + 1 END,"
            " bloqueado_hasta = CASE WHEN fallos + 1 >= %s THEN %s ELSE bloqueado_hasta END"
            " WHERE usuario_id = %s RETURNING fallos = 0",
            (FALLOS, FALLOS, ahora + BLOQUEO, usuario_id),
        )
        return bool(fila and fila[0])

    async def quitar(self, usuario_id: UUID) -> None:
        await self._una("DELETE FROM pin WHERE usuario_id = %s", (usuario_id,))
