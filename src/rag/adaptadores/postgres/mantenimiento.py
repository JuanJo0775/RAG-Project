"""El mantenimiento de espacios sobre PostgreSQL; lo que cruza espacios va en sistema.py."""

from datetime import datetime
from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.puertos.depuracion import PorDepurar
from rag.puertos.mantenimiento import Ajuste, Vencido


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

    async def originales_por_depurar(self) -> list[PorDepurar]:
        filas = await sistema.originales_por_depurar(self._url)
        return [PorDepurar(e, a, tuple((c, o) for c, o in copias)) for e, a, copias in filas]

    async def cerrar_depuracion(self, pedido: PorDepurar) -> bool:
        return await sistema.cerrar_depuracion(
            self._url, pedido.espacio_id, pedido.archivo_id, set(pedido.objetos)
        )

    async def proxima(self) -> datetime | None:
        return await sistema.proxima_depuracion(self._url)

    async def ajustes_pendientes(self, ahora: datetime) -> list[Ajuste]:
        return [Ajuste(*fila) for fila in await sistema.ajustes_pendientes(self._url, ahora)]

    async def cerrar_ajuste(self, ajuste_id: UUID) -> None:
        await sistema.cerrar_ajuste(self._url, ajuste_id)

    async def fallar_ajuste(self, ajuste_id: UUID, error: str, no_antes_de: datetime) -> None:
        await sistema.fallar_ajuste(self._url, ajuste_id, error, no_antes_de)

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        await sistema.quitar_copia(self._url, espacio_id, archivo_id, cuenta)

    async def ajuste_vigente(self, ajuste_id: UUID) -> bool:
        return await sistema.ajuste_vigente(self._url, ajuste_id)

    async def cabe_reponer(self, espacio_id: UUID, archivo_id: UUID) -> bool:
        return await sistema.cabe_reponer(self._url, espacio_id, archivo_id)
