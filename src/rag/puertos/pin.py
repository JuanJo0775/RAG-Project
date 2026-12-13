"""El PIN de cada persona, si lo activó (RQF-68)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.pin import Pin


class Pines(Protocol):
    async def leer(self, usuario_id: UUID) -> Pin | None: ...

    async def esperar(self, usuario_id: UUID, sal: bytes, que: str | None) -> None:
        """Qué se espera teclear; borra lo que se llevaba marcado."""
        ...

    async def teclear(self, usuario_id: UUID, tecla: str) -> str | None:
        """Agrega un dígito (o borra con `b`) y devuelve los que van; None si no se esperaba."""
        ...

    async def proponer(self, usuario_id: UUID, huella: bytes) -> None: ...

    async def fijar(self, usuario_id: UUID, ahora: datetime, hasta: datetime) -> None:
        """La propuesta pasa a ser el PIN."""
        ...

    async def confirmar(self, usuario_id: UUID, ahora: datetime, hasta: datetime) -> None:
        """Lo marcó bien: vuelve a contar desde cero."""
        ...

    async def ver(self, usuario_id: UUID, ahora: datetime) -> None: ...

    async def fallar(self, usuario_id: UUID, ahora: datetime) -> bool:
        """Cuenta un fallo; True cuando acaba de bloquear 24 horas."""
        ...

    async def quitar(self, usuario_id: UUID) -> None: ...
