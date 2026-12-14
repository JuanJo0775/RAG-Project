"""Lo que la administración del sistema puede ver y cambiar (AMP-002 §4, RNF-45).

Solo cifras: nunca el contenido de un espacio ni los nombres de sus miembros.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from rag.dominio.persona import Persona


@dataclass(frozen=True)
class ResumenEspacioAjeno:
    nombre: str
    tipo: str
    tamano_bytes: int
    ocupado_bytes: int
    miembros: int  # cuántos, no quiénes
    espacio_id: UUID | None = None
    parte_ia: int | None = None  # % del tope de IA del mes; None: sin límite


@dataclass(frozen=True)
class ResumenUsuario:
    usuario_id: UUID
    nombre: str
    estado: str
    asignacion_bytes: int
    repartido_bytes: int
    ocupado_bytes: int
    espacios: tuple[ResumenEspacioAjeno, ...]
    max_espacios: int = 2
    max_personas: int = 3
    tamano_max: int = 209715200
    permite_2_copias: bool = True


@dataclass(frozen=True)
class Nube:
    asignado: int  # lo prometido a los usuarios
    ocupado: int  # lo guardado de verdad
    capacidad: int  # lo que dan las cuentas de almacenamiento


class Administracion(Protocol):
    async def usuarios(self) -> list[ResumenUsuario]: ...

    async def fijar_parte_ia(self, espacio_id: UUID, parte: int | None, *, por: UUID) -> None:
        """Qué parte del tope de IA puede gastar ese espacio al mes (RQF-59)."""
        ...

    async def fijar_limites(
        self,
        usuario_id: UUID,
        *,
        por: UUID,
        asignacion_bytes: int | None = None,
        max_espacios: int | None = None,
        max_personas: int | None = None,
        tamano_max: int | None = None,
        permite_2_copias: bool | None = None,
    ) -> None:
        """Cambia solo lo indicado y deja un evento. Bajar la asignación no borra nada."""
        ...

    async def cambiar_estado(
        self, usuario_id: UUID, estado: Literal["activo", "suspendido", "revocado"], *, por: UUID
    ) -> bool:
        """Falso si la transición no vale (un revocado no vuelve) o es sobre quien la pide."""
        ...

    async def nube(self, capacidad: int) -> Nube: ...

    async def invitar_persona(self, huella: str, emitida_por: UUID, vence: datetime) -> None: ...

    async def canjear_persona(
        self, canal: str, id_en_canal: str, nombre: str, huella: str, ahora: datetime
    ) -> Persona | None:
        """Gasta la invitación y crea al usuario activo con su primer espacio privado."""
        ...
