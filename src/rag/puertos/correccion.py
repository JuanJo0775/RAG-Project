"""Corregir lo organizado respondiendo a un mensaje."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from rag.dominio.correccion import Correccion
from rag.dominio.organizacion import Catalogo, Entidad, Resolucion
from rag.dominio.persona import Persona
from rag.puertos.organizacion import Pregunta


@dataclass(frozen=True)
class Elemento:
    id: UUID
    titulo: str
    fecha: date | None
    precision: str | None
    nombre: str  # el del archivo
    temas: tuple[Entidad, ...]


@dataclass(frozen=True)
class Referido:
    """De qué habla el mensaje al que se respondió."""

    elementos: tuple[Elemento, ...]
    pregunta: Pregunta | None = None  # si el mensaje preguntaba algo y sigue abierta
    sensible: bool = False


class RepositorioDeCorrecciones(Protocol):
    async def ligar(
        self,
        espacio_id: UUID,
        conversacion: str,
        mensaje: str,
        archivos: Sequence[UUID],
        pregunta_id: UUID | None = None,
    ) -> None:
        """Recuerda de qué hablaba un mensaje del bot, para cuando se le responda."""
        ...

    async def referido(self, persona: Persona, conversacion: str, mensaje: str) -> Referido | None:
        """None si ese mensaje no habla de nada de su espacio."""
        ...

    async def con_archivos(self, persona: Persona, conversacion: str, mensaje: str) -> bool:
        """Si ese mensaje es un archivo suyo o habla de alguno."""
        ...

    async def describir(
        self, persona: Persona, conversacion: str, mensaje: str, texto: str
    ) -> bool:
        """Deja el texto junto a los archivos de ese mensaje; falso si no habla de ninguno."""
        ...

    async def catalogo(self, persona: Persona) -> Catalogo: ...

    async def corregir(
        self,
        persona: Persona,
        elementos: Sequence[UUID],
        correccion: Correccion,
        texto: str,
        resolver: Callable[[Catalogo], Resolucion],
    ) -> None:
        """Aplica los cambios, guarda la aclaración y deja en un evento lo que había."""
        ...

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...
