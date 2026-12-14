"""Accesos de solo lectura para chats externos y lo que pueden leer (RQF-37)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol
from uuid import UUID

from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.informe import Fuente
from rag.dominio.persona import Persona

CLAVE, CODIGO, ACCESO, RENOVACION = "clave", "codigo", "acceso", "renovacion"


@dataclass(frozen=True)
class Secreto:
    """Lo guardado de una clave, código o token: nunca el texto, solo su huella."""

    persona: Persona
    clase: str
    creado: datetime
    datos: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Clave:
    """Una de las claves de una persona en un espacio, y las IA que entraron con ella."""

    id: UUID
    numero: int
    creada: datetime
    ias: tuple[str, ...] = ()  # el nombre que cada una dice tener


class AccesosExternos(Protocol):
    async def puede_compartir(self, espacio_id: UUID) -> bool:
        """Activo y no sensible."""
        ...

    async def guardar(
        self,
        persona: Persona,
        clase: str,
        huella: str,
        datos: dict[str, str],
        vence: datetime | None,
    ) -> None: ...

    async def resolver(self, huella: str, clases: Sequence[str]) -> Secreto | None:
        """None si venció, se quitó o la persona ya no está en ese espacio."""
        ...

    async def gastar(self, huella: str, clases: Sequence[str]) -> Secreto | None:
        """Como resolver, y lo borra: sirve una sola vez."""
        ...

    async def revocar(self, persona: Persona, clave_id: UUID | None = None) -> bool:
        """Quita esa clave, o todas, con todo lo conectado con ellas."""
        ...

    async def desconectar(self, persona: Persona, ia: str) -> bool:
        """Quita lo que ese chat tenga en el espacio; las claves siguen."""
        ...

    async def claves(self, persona: Persona) -> list[Clave]:
        """De la más antigua a la más nueva."""
        ...


class LecturaExterna(Protocol):
    """Lo que un chat externo puede leer: nunca nada sensible (DS-10)."""

    async def fuentes(self, persona: Persona, archivos: Sequence[UUID]) -> list[Fuente]:
        """En el mismo orden, solo lo entendido y no sensible."""
        ...

    async def dichas(self, persona: Persona) -> list[Afirmacion]: ...

    async def temas(self, persona: Persona) -> list[tuple[str, str, int]]:
        """(dimensión, nombre, cuántos elementos) de lo no sensible."""
        ...

    async def versiones(self, persona: Persona, archivo_id: UUID) -> list[UUID]:
        """Los originales de sus otras versiones, anteriores y posteriores."""
        ...

    async def anotar(self, persona: Persona, herramienta: str) -> None: ...
