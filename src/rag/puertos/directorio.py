"""Personas, espacios e invitaciones."""

from datetime import datetime
from typing import Protocol

from rag.dominio.persona import Miembro, Persona


class Directorio(Protocol):
    async def persona(self, canal: str, remitente: str) -> Persona | None:
        """La persona activa, o None si es desconocida o fue revocada."""
        ...

    async def crear_administrador(self, canal: str, remitente: str, nombre: str) -> Persona:
        """Primer administrador con su espacio; repetirlo no crea otro."""
        ...

    async def guardar_proposito(self, persona: Persona, proposito: str) -> None: ...

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None: ...

    async def canjear(
        self, canal: str, remitente: str, nombre: str, huella: str, ahora: datetime
    ) -> Persona | None:
        """Gasta la invitación y suma el miembro; None si no sirve."""
        ...

    async def bloqueado(self, canal: str, remitente: str, ahora: datetime) -> bool: ...

    async def anotar_fallo(self, canal: str, remitente: str, ahora: datetime) -> None:
        """Al quinto código fallido bloquea 24 horas (RQF-40)."""
        ...

    async def anotar_desconocido(self, canal: str, remitente: str, ahora: datetime) -> None:
        """Solo identificador y fecha: nada de lo que envió."""
        ...

    async def miembros(self, persona: Persona) -> list[Miembro]: ...

    async def revocar(self, persona: Persona, canal: str, remitente: str) -> bool:
        """Quita a un miembro del espacio; False si no lo es."""
        ...

    async def marcar_sensible(self, persona: Persona, sensible: bool) -> None: ...
