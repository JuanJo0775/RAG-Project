"""El índice de significado en PostgreSQL con pgvector."""

from collections.abc import Sequence
from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.persona import Persona
from rag.puertos.significado import PorIndexar

VECINOS = 20


def _literal(vector: list[float]) -> str:
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


class SignificadoPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url
        self._disponible: bool | None = None

    async def disponible(self) -> bool:
        if self._disponible is None:
            self._disponible = await sistema.hay_vectores(self._url)
        return self._disponible

    async def siguiente(self) -> PorIndexar | None:
        fila = await sistema.proximo_por_indexar(self._url)
        return PorIndexar(*fila) if fila else None

    async def guardar(
        self, espacio_id: UUID, archivo_id: UUID, vectores: Sequence[list[float]]
    ) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            for numero, vector in enumerate(vectores):
                await c.execute(
                    "INSERT INTO significado (espacio_id, archivo_id, fragmento, vector)"
                    " VALUES (%s, %s, %s, %s::vector) ON CONFLICT DO NOTHING",
                    (espacio_id, archivo_id, numero, _literal(vector)),
                )

    async def fallar(self, espacio_id: UUID, archivo_id: UUID) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "INSERT INTO significado (espacio_id, archivo_id, fragmento)"
                " VALUES (%s, %s, -1) ON CONFLICT DO NOTHING",
                (espacio_id, archivo_id),
            )

    async def permitido(self, espacio_id: UUID) -> bool:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT NOT sensible AND estado = 'activo' FROM espacio WHERE id = %s",
                (espacio_id,),
            )
            fila = await cursor.fetchone()
        return bool(fila and fila[0])

    async def parecidos(self, persona: Persona, vector: list[float]) -> list[tuple[UUID, float]]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT archivo_id, 1 - min(vector <=> %s::vector) AS parecido FROM significado"
                " WHERE vector IS NOT NULL GROUP BY archivo_id ORDER BY parecido DESC LIMIT %s",
                (_literal(vector), VECINOS),
            )
            return [(fila[0], float(fila[1])) for fila in await cursor.fetchall()]
