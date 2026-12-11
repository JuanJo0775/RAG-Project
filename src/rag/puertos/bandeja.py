"""Lo recibido y las tareas que deja (SDD §7)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.cuota import Rechazo
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.tarea import Tanda, Tarea


@dataclass(frozen=True)
class Admision:
    nuevo: bool  # False si el mensaje ya estaba (RQF-01)
    admitidos: tuple[Adjunto, ...]
    rechazos: tuple[Rechazo, ...]
    ocupado: int = 0  # espacio físico usado y reservado, para decirlo en el aviso
    tamano: int = 0  # tamaño del espacio
    maximo: int = 0  # mayor archivo que admite


class BandejaDeEntrada(Protocol):
    async def registrar(
        self, persona: Persona, mensaje: Mensaje, adjuntos: tuple[Adjunto, ...]
    ) -> Admision:
        """Guarda el mensaje y las tareas de lo que cabe, juntos y con la cuota reservada.

        Lo que no cabe, no es del tipo permitido o es demasiado grande vuelve como rechazo
        sin afectar al resto del mensaje (RQF-54, RQF-56).
        """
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
