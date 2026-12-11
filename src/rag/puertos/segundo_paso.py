"""El segundo factor de la administración: código de una app autenticadora (ADR-025)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class Factor:
    secreto: str = field(repr=False)  # ya descifrado: nunca debe salir en un texto ni un error
    ultimo_paso: int
    respaldo: tuple[str, ...] = field(repr=False)  # huellas de los códigos que quedan
    bloqueado_hasta: datetime | None


class SegundoPaso(Protocol):
    async def abrir(self, usuario_id: UUID) -> Factor | None:
        """None si Control todavía no se activó para esta persona."""
        ...

    async def aceptar(self, usuario_id: UUID, paso: int) -> bool:
        """Anota el paso usado; falso si otro intento ya lo había usado."""
        ...

    async def gastar_respaldo(self, usuario_id: UUID, huella: str) -> bool:
        """Un código de respaldo sirve una sola vez."""
        ...

    async def fallar(self, usuario_id: UUID, ahora: datetime) -> bool:
        """Cuenta un fallo; True cuando acaba de bloquear 24 horas."""
        ...

    async def guardar(self, usuario_id: UUID, secreto: str, respaldo: Sequence[str]) -> None:
        """Guarda el secreto cifrado y las huellas de los códigos de respaldo."""
        ...
