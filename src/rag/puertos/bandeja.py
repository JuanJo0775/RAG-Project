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


@dataclass(frozen=True)
class Uso:
    confirmado: int  # espacio físico ya guardado
    tamano: int  # tamaño del espacio
    aviso: int  # el último umbral avisado: 0, 80 o 95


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

    async def rechazar(self, tarea: Tarea, motivo: str) -> None:
        """Cierra la tarea sin guardar nada y libera su reserva; no se reintenta."""
        ...

    async def uso(self, tarea: Tarea) -> Uso: ...

    async def anotar_umbral(self, tarea: Tarea, umbral: int) -> None: ...

    async def tanda(self, tarea: Tarea, hecha: bool) -> Tanda:
        """Cómo va la tanda de esta tarea; con `hecha`, ya la cuenta como guardada."""
        ...

    async def anotar_aviso(self, tarea: Tarea, mensaje_id: str) -> None: ...

    async def proxima(self) -> datetime | None:
        """Cuándo habrá algo que hacer, o None si no queda nada."""
        ...
