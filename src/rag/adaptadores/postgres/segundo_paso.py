"""El segundo factor sobre PostgreSQL: el secreto va sellado con la clave maestra (RNF-49)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from rag.adaptadores.cifrado import Boveda
from rag.adaptadores.postgres import sistema
from rag.puertos.segundo_paso import Factor


class SegundoPasoPostgres:
    def __init__(self, database_url: str, clave_maestra: bytes) -> None:
        self._url = database_url
        self._boveda = Boveda(clave_maestra, b"rag/segundo-paso")

    async def abrir(self, usuario_id: UUID) -> Factor | None:
        fila = await sistema.leer_factor(self._url, usuario_id)
        if fila is None:
            return None
        sellado, ultimo_paso, respaldo, bloqueado = fila
        secreto = self._boveda.abrir(bytes(sellado)).decode()
        return Factor(secreto, int(ultimo_paso), tuple(respaldo), bloqueado)

    async def aceptar(self, usuario_id: UUID, paso: int, ahora: datetime) -> bool:
        return await sistema.aceptar_paso(self._url, usuario_id, paso, ahora)

    async def gastar_respaldo(self, usuario_id: UUID, huella: str, ahora: datetime) -> bool:
        return await sistema.gastar_respaldo(self._url, usuario_id, huella, ahora)

    async def fallar(self, usuario_id: UUID, ahora: datetime) -> bool:
        return await sistema.fallar_factor(self._url, usuario_id, ahora)

    async def guardar(self, usuario_id: UUID, secreto: str, respaldo: Sequence[str]) -> None:
        sellado = self._boveda.sellar(secreto.encode())
        await sistema.guardar_factor(self._url, usuario_id, sellado, list(respaldo))
