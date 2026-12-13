"""Pedir la depuración y saber qué está citado, dentro del espacio (AC-15, ADR-017)."""

from collections.abc import Sequence
from uuid import UUID

from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.persona import Persona

# Lo que aún se está procesando no se toca: borrarlo dejaría el archivo sin texto.
_PEDIR = """
UPDATE archivo a SET depurar_pedido = now(), depurar_pedido_por = %s
WHERE a.id = ANY(%s) AND a.conservado AND a.depurado_en IS NULL AND a.depurar_pedido IS NULL
  AND NOT EXISTS (SELECT 1 FROM tarea t WHERE t.archivo_id = a.id
                  AND t.estado NOT IN ('hecha', 'rechazada'))
  AND NOT EXISTS (SELECT 1 FROM analisis n WHERE n.archivo_id = a.id
                  AND n.estado IN ('pendiente', 'en_curso', 'reintentar'))
"""


class DepuracionesPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def pedir(self, persona: Persona, archivos: Sequence[UUID]) -> int:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_PEDIR, (persona.usuario_id, list(archivos)))
            return cursor.rowcount

    async def citados(self, persona: Persona) -> set[UUID]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute("SELECT DISTINCT unnest(citados) FROM resultado")
            return {f[0] for f in await cursor.fetchall()}
