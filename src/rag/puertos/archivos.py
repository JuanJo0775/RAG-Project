"""Registro de archivos y copias. Todo va ligado a un espacio, menos el uso de cada cuenta."""

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID

from rag.dominio.archivo import Archivo, Copia


class RepositorioDeArchivos(Protocol):
    async def registrar(self, espacio_id: UUID, huella: str, tamano: int, clave: bytes) -> Archivo:
        """Crea el archivo, o devuelve el que ya tiene esa huella en el espacio."""
        ...

    async def buscar(self, espacio_id: UUID, archivo_id: UUID) -> Archivo | None: ...

    async def copias(self, espacio_id: UUID, archivo_id: UUID) -> list[Copia]: ...

    async def usado(self) -> Mapping[str, int]:
        """Bytes ocupados por cuenta, entre todos los espacios."""
        ...

    async def anotar_copia(self, espacio_id: UUID, archivo_id: UUID, copia: Copia) -> None: ...

    async def marcar_conservado(self, espacio_id: UUID, archivo_id: UUID, actor: str) -> None:
        """Cambia el estado y escribe su evento en la misma transacción."""
        ...
