"""Lo que hay guardado en un espacio, para mostrarlo y marcarlo."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from rag.dominio.archivo import Detalle, Guardado
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.mensaje import Adjunto
from rag.dominio.persona import Persona


class Catalogo(Protocol):
    async def listar(self, persona: Persona) -> list[Guardado]:
        """Originales conservados del espacio, del más nuevo al más antiguo."""
        ...

    async def pendientes(self, persona: Persona) -> int: ...

    async def temas(self, persona: Persona) -> dict[UUID, set[UUID]]:
        """Por cada original, las entidades con que está relacionado."""
        ...

    async def elemento(self, persona: Persona, archivo_id: UUID) -> UUID | None:
        """El elemento organizado de ese original."""
        ...

    async def original(self, persona: Persona, archivo_id: UUID) -> tuple[Adjunto, str] | None:
        """Con qué se puede volver a pedir ese original al canal, y el texto que lo acompañaba."""
        ...

    async def marcar_sensible(self, persona: Persona, archivo_id: UUID, sensible: bool) -> bool:
        """Falso si todavía no está organizado."""
        ...

    async def detalle(self, persona: Persona, archivo_id: UUID) -> Detalle | None: ...

    async def versiones(self, persona: Persona, archivo_id: UUID) -> list[UUID]:
        """Las otras versiones confirmadas de ese original."""
        ...

    async def nombres_de_temas(self, persona: Persona) -> dict[UUID, str]:
        """Cómo se llama cada entidad del espacio."""
        ...

    async def afirmaciones(self, persona: Persona) -> list[Afirmacion]:
        """Los datos que afirman los documentos, sin los descartados."""
        ...

    async def dentro_de(
        self, persona: Persona, archivos: Sequence[UUID]
    ) -> dict[UUID, list[tuple[str, str]]]:
        """De los que son un ZIP, el nombre y el texto de cada archivo que traen (RQF-12)."""
        ...

    async def con_palabra(self, persona: Persona, palabra: str) -> set[UUID]:
        """Los originales que dicen esa palabra, por dentro, en su título o en sus temas."""
        ...
