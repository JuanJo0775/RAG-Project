"""La papelera de archivos en PostgreSQL."""

from datetime import datetime
from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.dominio.persona import Persona
from rag.puertos.papelera import Vencido


class PapeleraPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def borrar(
        self, persona: Persona, archivo_id: UUID, purgar_en: datetime, de_todos: bool
    ) -> bool:
        return await sistema.borrar_archivo(self._url, persona, archivo_id, purgar_en, de_todos)

    async def restaurar(self, persona: Persona, archivo_id: UUID, de_todos: bool) -> bool:
        return await sistema.restaurar_archivo(self._url, persona, archivo_id, de_todos)

    async def listar(self, persona: Persona, de_todos: bool) -> list[tuple[UUID, str, datetime]]:
        return await sistema.archivos_en_papelera(self._url, persona, de_todos)

    async def vencidos(self, ahora: datetime) -> list[Vencido]:
        return [Vencido(*fila) for fila in await sistema.archivos_vencidos(self._url, ahora)]

    async def purgar(self, vencido: Vencido) -> None:
        await sistema.purgar_archivo(self._url, vencido.espacio_id, vencido.archivo_id)
