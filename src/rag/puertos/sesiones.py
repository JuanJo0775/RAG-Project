"""En qué modo trabaja la administración: «mi espacio» o «control» (ADR-025)."""

from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

MI_ESPACIO = "mi_espacio"
CONTROL = "control"
VIGENCIA_CONTROL = timedelta(minutes=15)


class Sesiones(Protocol):
    async def modo(self, usuario_id: UUID) -> tuple[str, datetime | None]: ...

    async def entrar_control(self, usuario_id: UUID, hasta: datetime) -> None: ...

    async def tocar(self, usuario_id: UUID, ahora: datetime) -> bool:
        """Renueva la sesión de Control; falso si venció (y vuelve a «mi espacio»)."""
        ...

    async def salir(self, usuario_id: UUID) -> None: ...

    async def esperar_codigo(self, usuario_id: UUID, esperando: bool) -> None: ...

    async def esperando_codigo(self, usuario_id: UUID) -> bool: ...

    async def teclear(self, usuario_id: UUID, tecla: str) -> str | None:
        """Agrega un dígito (o borra con `b`) a lo que se espera y devuelve los que van; None si
        no se esperaba un código o ya estaban todos."""
        ...
