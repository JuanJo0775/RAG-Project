"""Los informes encargados y cómo se convierten en documento (C06)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID

from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.documento import Documento
from rag.dominio.informe import Fuente, Informe
from rag.dominio.persona import Persona


@dataclass(frozen=True)
class Encargo:
    id: UUID
    espacio_id: UUID
    conversacion: str
    pedido: str
    archivos: tuple[UUID, ...]
    intentos: int


@dataclass(frozen=True)
class Material:
    fuentes: tuple[Fuente, ...]  # solo lo que puede ir a la IA
    afirmaciones: tuple[Afirmacion, ...]
    apartadas: int = 0  # por sensibles (DS-10)


class RepositorioDeInformes(Protocol):
    async def permitido(self, espacio_id: UUID) -> bool: ...

    async def frenada(self, espacio_id: UUID) -> bool:
        """El espacio ya gastó su parte de la IA de este mes (RQF-59)."""
        ...

    async def encargar(
        self, persona: Persona, conversacion: str, pedido: str, archivos: Sequence[UUID]
    ) -> None: ...

    async def tomar(self, ahora: datetime) -> Encargo | None:
        """El siguiente que toca, contando el intento."""
        ...

    async def puede_recibir(self, encargo: Encargo) -> bool:
        """Si quien lo pidió sigue dentro del espacio."""
        ...

    async def material(self, encargo: Encargo) -> Material: ...

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def terminar(
        self, encargo: Encargo, titulo: str, modelo: str, citados: Sequence[UUID], contenido: str
    ) -> None: ...

    async def fallar(self, encargo: Encargo) -> None: ...

    async def reintentar(self, encargo: Encargo, cuando: datetime) -> None: ...

    async def proxima(self) -> datetime | None: ...

    async def citados(self, persona: Persona, resultado_id: UUID) -> list[UUID]:
        """Los originales que citó un informe de su espacio."""
        ...


Hoja = tuple[str, Sequence[str], Sequence[Sequence[str]]]  # nombre, encabezados y filas


class Documentos(Protocol):
    def excel(self, hojas: Sequence[Hoja], destino: Path) -> None: ...

    def imagen(self, origen: Path, dentro: str, destino: Path) -> bool:
        """Deja en `destino` un JPEG de esa imagen, o de una de las que trae un ZIP o Word."""
        ...

    def libre(
        self,
        documento: Documento,
        fuentes: Sequence[Fuente],
        imagenes: Mapping[int, Path],
        destino: Path,
    ) -> None:
        """El documento pedido por un chat; `imagenes`: por posición de su bloque."""
        ...

    def word(
        self,
        informe: Informe,
        fuentes: Sequence[Fuente],
        avisos: Sequence[str],
        imagenes: Mapping[str, Path],
        destino: Path,
    ) -> None:
        """`fuentes`: en el orden en que se numeran; `imagenes`: por clave de fuente."""
        ...

    def pdf(
        self,
        informe: Informe,
        fuentes: Sequence[Fuente],
        avisos: Sequence[str],
        imagenes: Mapping[str, Path],
        destino: Path,
    ) -> None:
        """Lo mismo que el Word, para leer e imprimir."""
        ...
