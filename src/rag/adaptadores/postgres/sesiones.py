"""Modo de la administración (mi espacio o control) y lo que se espera de ella."""

from datetime import datetime
from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.dominio.teclado import LARGO
from rag.puertos.sesiones import VIGENCIA_CONTROL

CODIGO = "codigo"


class SesionesPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def modo(self, usuario_id: UUID) -> tuple[str, datetime | None]:
        return await sistema.leer_modo(self._url, usuario_id)

    async def entrar_control(self, usuario_id: UUID, hasta: datetime) -> None:
        await sistema.entrar_control(self._url, usuario_id, hasta)

    async def tocar(self, usuario_id: UUID, ahora: datetime) -> bool:
        return await sistema.tocar_control(self._url, usuario_id, ahora, ahora + VIGENCIA_CONTROL)

    async def salir(self, usuario_id: UUID) -> None:
        await sistema.salir_de_control(self._url, usuario_id)

    async def esperar_codigo(self, usuario_id: UUID, esperando: bool) -> None:
        await sistema.anotar_pendiente(self._url, usuario_id, CODIGO if esperando else None)

    async def esperando_codigo(self, usuario_id: UUID) -> bool:
        pendiente = await sistema.leer_pendiente(self._url, usuario_id) or ""
        return pendiente == CODIGO or pendiente.startswith(f"{CODIGO}:")

    async def teclear(self, usuario_id: UUID, tecla: str) -> str | None:
        return await sistema.teclear_codigo(self._url, usuario_id, tecla, CODIGO, LARGO)
