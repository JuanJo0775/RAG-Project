"""Los espacios de una persona: crearlos, repartirles nube y elegir en cuál trabaja (AMP-002 §3)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.persona import Cupo, Persona, Resumen


class LimiteExcedido(Exception):  # noqa: N818 - es una regla de negocio, no un fallo
    """`motivo`: espacios, asignacion, ocupado, dueno o personas."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


class Espacios(Protocol):
    async def listar(self, persona: Persona) -> list[Resumen]: ...

    async def cupo(self, persona: Persona) -> Cupo: ...

    async def crear(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        """Levanta `LimiteExcedido` si no cabe en la asignación o ya tiene el máximo."""
        ...

    async def redimensionar(self, persona: Persona, tamano_bytes: int) -> None:
        """Solo el dueño; nunca bajo lo ocupado ni sobre la asignación."""
        ...

    async def activar(self, persona: Persona, espacio_id: UUID) -> Persona | None:
        """None si la persona no es miembro de ese espacio."""
        ...

    async def pedir_nombre(self, persona: Persona, tamano_bytes: int | None) -> None:
        """Deja anotado que lo próximo que escriba es el nombre de un espacio de ese tamaño."""
        ...

    async def pendiente(self, persona: Persona) -> int | None: ...

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None:
        """Solo el dueño, y solo si caben más personas (`LimiteExcedido("personas")`)."""
        ...

    async def canjear(self, usuario_id: UUID, huella: str, ahora: datetime) -> UUID | None:
        """El espacio al que entró, o None si no sirve: solo entra un usuario activo."""
        ...

    async def salir(self, persona: Persona) -> bool:
        """Falso para el dueño o si ya no es miembro; lo que subió se queda."""
        ...
