"""Personas, espacios e invitaciones."""

from datetime import datetime
from typing import Protocol

from rag.dominio.persona import Espacio, Miembro, Persona


class Directorio(Protocol):
    async def persona(self, canal: str, remitente: str) -> Persona | None:
        """La persona activa, o None si es desconocida o fue revocada."""
        ...

    async def crear_administrador(self, canal: str, remitente: str, nombre: str) -> Persona:
        """Primer administrador con su espacio; repetirlo no crea otro."""
        ...

    async def espacio(self, persona: Persona) -> Espacio: ...

    async def pedir_proposito(self, persona: Persona, borrador: str | None) -> None: ...

    async def confirmar_proposito(self, persona: Persona) -> str | None:
        """Pasa el borrador a propósito; None si no había nada que confirmar."""
        ...

    async def archivos_por_ajustar(self, persona: Persona, copias: int) -> int:
        """Cuántos archivos ya guardados cambiarían de copias si el espacio pasa a `copias`."""
        ...

    async def elegir_copias(self, persona: Persona, copias: int) -> None:
        """Cambia las copias del espacio y encola el ajuste de lo ya guardado (RQF-61).
        Levanta `LimiteExcedido("ocupado")` si el doble no cabe."""
        ...

    async def bloqueado(self, canal: str, remitente: str, ahora: datetime) -> bool: ...

    async def anotar_fallo(self, canal: str, remitente: str, ahora: datetime) -> bool:
        """Al quinto código fallido bloquea 24 horas (RQF-40); True cuando acaba de bloquear."""
        ...

    async def anotar_desconocido(self, canal: str, remitente: str, ahora: datetime) -> None:
        """Solo identificador y fecha: nada de lo que envió."""
        ...

    async def miembros(self, persona: Persona) -> list[Miembro]: ...

    async def revocar(self, persona: Persona, canal: str, remitente: str) -> bool:
        """Quita a un miembro del espacio; False si no lo es."""
        ...

    async def marcar_sensible(self, persona: Persona, sensible: bool) -> None: ...
