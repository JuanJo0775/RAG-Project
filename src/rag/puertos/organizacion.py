"""Lo que hace falta para organizar lo recibido (C05)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.evolucion import Dato, DatoPrevio, DocumentoPrevio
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
    aclaraciones: tuple[str, ...] = ()  # lo que la persona corrigió antes


@dataclass(frozen=True)
class Previos:
    """Lo que ya había y con lo que lo nuevo puede chocar."""

    documentos: tuple[DocumentoPrevio, ...] = ()
    datos: tuple[DatoPrevio, ...] = ()
    preguntar: frozenset[str] = frozenset()  # lo que ya no se aplica solo: fecha, temas
    recien: tuple[str, ...] = ()  # de eso, lo que cambió justo ahora: se avisa


@dataclass(frozen=True)
class DatoNuevo:
    id: UUID
    dato: Dato
    origen: str
    vigencia: str  # vigente, en_contradiccion o descartada
    sustituye: tuple[UUID, ...] = ()
    contradice: tuple[UUID, ...] = ()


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
    datos: tuple[DatoNuevo, ...] = ()
    version_de: UUID | None = None  # el elemento del que es versión nueva
    notas: tuple[str, ...] = ()  # lo que cambió sin preguntar por este archivo


@dataclass(frozen=True)
class Pregunta:
    """Una duda: si dos nombres son lo mismo, si algo es versión nueva o qué dato vale."""

    id: UUID
    dicho: str  # el nombre nuevo, el título nuevo o el valor nuevo
    entidad: Entidad | None  # solo en «mismo»
    elementos: tuple[UUID, ...]  # al registrar, los archivos; guardada, sus elementos
    tipo: str = "mismo"  # mismo, version o contradiccion
    antes: str = ""  # el título o el valor anterior
    asunto: str = ""
    objetivo: UUID | None = None  # el elemento o la afirmación anterior
    nuevo: UUID | None = None  # la afirmación nueva


@dataclass(frozen=True)
class Ligada:
    archivo_id: UUID
    texto: str


@dataclass(frozen=True)
class Registro:
    fichas: tuple[Ficha, ...]
    entidades: tuple[Entidad, ...] = ()
    dimensiones: tuple[Dimension, ...] = ()
    alias: tuple[tuple[UUID, str], ...] = ()
    preguntas: tuple[Pregunta, ...] = ()  # al volver de registrar, solo las que se abrieron
    notas: tuple[str, ...] = ()  # lo que cambió sin preguntar, para el aviso
    avisos: tuple[str, ...] = ()  # lo que cambió en cómo trabaja, no en un archivo concreto
    ligadas: tuple[Ligada, ...] = ()  # textos que hablan de un archivo del mismo envío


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
        self, contexto: Contexto, aplicar: Callable[[Catalogo, Previos], Registro]
    ) -> Registro | None:
        """Con el espacio bloqueado: `aplicar` ve lo que hay al día. None si ya no toca."""
        ...

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def cerrar(self, contexto: Contexto, estado: str, motivo: str) -> None: ...

    async def reintentar(self, contexto: Contexto, cuando: datetime, motivo: str) -> None: ...

    async def terminar_envio(self, espacio_id: UUID, conversacion: str) -> None:
        """La persona dijo que ya: lo abierto se puede organizar sin esperar."""
        ...

    async def proxima(self) -> datetime | None: ...
