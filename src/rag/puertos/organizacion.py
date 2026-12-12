"""Lo que hace falta para organizar lo recibido (C05)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.organizacion import Asignado, Catalogo, Dimension, Entidad


@dataclass(frozen=True)
class Contexto:
    """Lo que una persona mandó seguido a un espacio y ya se puede organizar."""

    id: UUID
    espacio_id: UUID
    conversacion: str
    intentos: int
    sensible: bool  # entonces nada sale de aquí (DS-10)


@dataclass(frozen=True)
class Pieza:
    """Uno de los archivos del contexto, con lo que se entendió de él."""

    archivo_id: UUID
    tipo: str  # el del canal: foto, documento, audio, nota…
    nombre: str
    resumen: str
    texto: str
    enviado: date


@dataclass(frozen=True)
class Material:
    proposito: str
    dicho: tuple[str, ...]  # pies de foto y mensajes del contexto
    piezas: tuple[Pieza, ...]


@dataclass(frozen=True)
class Ficha:
    """Lo que queda de un elemento. Solo se crea: organizar no sobrescribe nada (ADR-002)."""

    archivo_id: UUID
    titulo: str
    titulo_origen: str  # nombre o ia
    fecha: date | None
    precision: str | None
    fecha_origen: str
    llano: str
    valores: tuple[tuple[Asignado, str], ...]  # cada uno con su tipo de relación


@dataclass(frozen=True)
class Pregunta:
    """«¿Lo que se dijo es lo mismo que esto que ya había?»"""

    id: UUID
    dicho: str
    entidad: Entidad
    elementos: tuple[UUID, ...]  # al registrar, los archivos; guardada, sus elementos


@dataclass(frozen=True)
class Registro:
    fichas: tuple[Ficha, ...]
    entidades: tuple[Entidad, ...] = ()
    dimensiones: tuple[Dimension, ...] = ()
    alias: tuple[tuple[UUID, str], ...] = ()
    preguntas: tuple[Pregunta, ...] = ()  # al volver de registrar, solo las que se abrieron


class RepositorioDeOrganizacion(Protocol):
    async def tomar(self, ahora: datetime) -> Contexto | None:
        """Aparta el siguiente contexto cerrado y ya entendido, de cualquier espacio."""
        ...

    async def permitido(self, espacio_id: UUID) -> bool: ...

    async def material(self, contexto: Contexto) -> Material: ...

    async def puede_recibir(self, contexto: Contexto) -> bool:
        """Si quien lo envió sigue pudiendo entrar al espacio."""
        ...

    async def catalogo(self, espacio_id: UUID) -> Catalogo:
        """Todo lo del espacio, lo más usado primero."""
        ...

    async def registrar(
        self, contexto: Contexto, aplicar: Callable[[Catalogo], Registro]
    ) -> Registro | None:
        """Con el espacio bloqueado: `aplicar` ve el catálogo al día. None si ya no toca."""
        ...

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def cerrar(self, contexto: Contexto, estado: str, motivo: str) -> None: ...

    async def reintentar(self, contexto: Contexto, cuando: datetime, motivo: str) -> None: ...

    async def terminar_envio(self, espacio_id: UUID, conversacion: str) -> None:
        """La persona dijo que ya: lo abierto se puede organizar sin esperar."""
        ...

    async def proxima(self) -> datetime | None: ...
