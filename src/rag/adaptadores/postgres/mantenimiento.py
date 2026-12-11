"""El mantenimiento de espacios sobre PostgreSQL; lo que cruza espacios va en sistema.py."""

from datetime import datetime
from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.puertos.mantenimiento import Vencido


class MantenimientoPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def vencidos(self, ahora: datetime) -> list[Vencido]:
        return [Vencido(*fila) for fila in await sistema.espacios_vencidos(self._url, ahora)]

    async def objetos_de(self, espacio_id: UUID) -> tuple[tuple[str, str], ...]:
        filas = await sistema.objetos_del_espacio(self._url, espacio_id)
        return tuple((str(c), str(o)) for c, o in filas)

    async def borrar_filas(
        self, espacio_id: UUID, entero: bool, objetos: tuple[tuple[str, str], ...]
    ) -> bool:
        return await sistema.borrar_filas_del_espacio(self._url, espacio_id, entero, set(objetos))

    async def proxima(self) -> datetime | None:
        return await sistema.proxima_depuracion(self._url)
