"""Lo recibido y las tareas que deja (SDD §7)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.tarea import Tanda, Tarea


class BandejaDeEntrada(Protocol):
    async def registrar(
        self, persona: Persona, mensaje: Mensaje, por_conservar: tuple[Adjunto, ...]
    ) -> bool:
        """Guarda el mensaje y sus tareas juntos; False si ya estaba (RQF-01)."""
        ...


class ColaDeTareas(Protocol):
    async def tomar(self, ahora: datetime) -> Tarea | None:
        """Aparta la siguiente tarea vencida, de cualquier espacio, y cuenta el intento."""
        ...

    async def terminar(self, tarea: Tarea, archivo_id: UUID) -> None: ...

    async def reintentar(self, tarea: Tarea, cuando: datetime, error: str) -> None: ...

    async def tanda(self, tarea: Tarea, hecha: bool) -> Tanda:
        """Cómo va la tanda de esta tarea; con `hecha`, ya la cuenta como guardada."""
        ...

    async def anotar_aviso(self, tarea: Tarea, mensaje_id: str) -> None: ...

    async def proxima(self) -> datetime | None:
        """Cuándo habrá algo que hacer, o None si no queda nada."""
        ...
