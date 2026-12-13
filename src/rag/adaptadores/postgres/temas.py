"""Temas en PostgreSQL."""

from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.dominio.organizacion import clave
from rag.dominio.persona import Persona

PREFIJO = "tema:"


class TemasPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def pedir(self, persona: Persona, tema: UUID | None, destino: UUID | None = None) -> None:
        anotado = None if tema is None else f"{PREFIJO}{tema.hex}:{destino.hex if destino else ''}"
        await sistema.anotar_pendiente(self._url, persona.usuario_id, anotado)

    async def pendiente(self, persona: Persona) -> tuple[UUID, UUID | None] | None:
        anotado = await sistema.leer_pendiente(self._url, persona.usuario_id)
        if anotado is None or not anotado.startswith(PREFIJO):
            return None
        tema, _, destino = anotado.removeprefix(PREFIJO).partition(":")
        return UUID(hex=tema), UUID(hex=destino) if destino else None

    async def mismo_nombre(
        self, persona: Persona, tema: UUID, nombre: str
    ) -> tuple[UUID, str] | None:
        return await sistema.tema_llamado(self._url, persona.espacio_id, tema, clave(nombre))

    async def renombrar(self, persona: Persona, tema: UUID, nombre: str) -> bool:
        return await sistema.renombrar_tema(self._url, persona, tema, nombre, clave(nombre))

    async def unir(self, persona: Persona, tema: UUID, destino: UUID) -> bool:
        return await sistema.unir_temas(self._url, persona, tema, destino)
