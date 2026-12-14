"""Lo que hace falta para desconectar una nube sin perder archivos (RQF-81, ADR-051)."""

from typing import Protocol
from uuid import UUID


class RepositorioDeRetiro(Protocol):
    async def pendientes(self, cuenta: str) -> list[tuple[UUID, UUID]]:
        """(espacio, archivo) de todo lo que aún tiene copia en la cuenta."""
        ...

    async def copias_por_archivo(self) -> int:
        """El mayor número de copias que tiene algún archivo."""
        ...

    async def usado(self) -> dict[str, int]: ...

    async def mayor(self, cuenta: str) -> int:
        """El objeto más grande que guarda la cuenta."""
        ...

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None: ...

    async def instantaneas(self, cuenta: str) -> list[str]: ...

    async def olvidar_instantanea(self, nombre: str, cuenta: str) -> None: ...


class EstadoDeRetiro(Protocol):
    """Lo que sobrevive a un reinicio."""

    async def marcar_saliente(self, nombre: str) -> None: ...

    async def cancelar(self, nombre: str) -> None: ...

    async def retirar(self, nombre: str) -> None: ...
