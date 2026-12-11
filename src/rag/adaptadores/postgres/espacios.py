"""Espacios de una persona sobre PostgreSQL (AMP-002 §3, ADR-020)."""

from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.dominio.persona import Cupo, Persona, Resumen

PREFIJO_NUEVO = "nuevo:"


class EspaciosPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def listar(self, persona: Persona) -> list[Resumen]:
        filas = await sistema.espacios_de(self._url, persona.usuario_id)
        return [Resumen(*fila) for fila in filas]

    async def cupo(self, persona: Persona) -> Cupo:
        return Cupo(*await sistema.cupo_de(self._url, persona.usuario_id))

    async def crear(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        return await sistema.crear_espacio(self._url, persona.usuario_id, nombre, tamano_bytes)

    async def redimensionar(self, persona: Persona, tamano_bytes: int) -> None:
        await sistema.redimensionar_espacio(
            self._url, persona.usuario_id, persona.espacio_id, tamano_bytes
        )

    async def activar(self, persona: Persona, espacio_id: UUID) -> Persona | None:
        rol = await sistema.activar_espacio(self._url, persona.usuario_id, espacio_id)
        if rol is None:
            return None
        return Persona(persona.usuario_id, espacio_id, rol, persona.sistema)

    async def pedir_nombre(self, persona: Persona, tamano_bytes: int | None) -> None:
        pendiente = None if tamano_bytes is None else f"{PREFIJO_NUEVO}{tamano_bytes}"
        await sistema.anotar_pendiente(self._url, persona.usuario_id, pendiente)

    async def pendiente(self, persona: Persona) -> int | None:
        valor = await sistema.leer_pendiente(self._url, persona.usuario_id)
        if valor is None or not valor.startswith(PREFIJO_NUEVO):
            return None
        return int(valor.removeprefix(PREFIJO_NUEVO))
