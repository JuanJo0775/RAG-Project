"""La cola de lo que falta por entender y lo ya entendido (C04, E5 y E6)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class Trabajo:
    espacio_id: UUID
    archivo_id: UUID
    clase: str  # audio, imagen, pdf, word, hoja o texto
    nombre: str
    conversacion: str  # donde se avisa
    intentos: int
    sensible: bool  # entonces no sale de aquí (DS-10)
    descartar: bool  # ya está transcrito y verificado: solo falta borrar el audio
    duracion: float  # la que dijo el canal, en segundos; 0 si no la dijo


class RepositorioDeAnalisis(Protocol):
    async def tomar(self, ahora: datetime) -> Trabajo | None:
        """Aparta el siguiente, de cualquier espacio, y cuenta el intento."""
        ...

    async def permitido(self, espacio_id: UUID) -> bool:
        """Si ahora mismo lo de ese espacio puede salir: ni sensible ni en la papelera."""
        ...

    async def guardar(
        self,
        trabajo: Trabajo,
        resumen: str,
        texto: str,
        descartar: bool,
        motivo: str | None,
        contenidos: Sequence[tuple[str, str]] = (),
    ) -> None:
        """Deja lo entendido. Con `descartar`, el trabajo sigue abierto hasta borrar el audio."""
        ...

    async def cerrar(self, trabajo: Trabajo, estado: str, motivo: str) -> None:
        """«omitida» o «fallida»: no se reintenta."""
        ...

    async def reintentar(self, trabajo: Trabajo, cuando: datetime, motivo: str) -> None: ...

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None: ...

    async def audio_descartado(self, trabajo: Trabajo) -> None:
        """Cierra el trabajo y deja constancia de que del audio queda solo el texto (AC-12)."""
        ...

    async def queda_algo(self, espacio_id: UUID, conversacion: str) -> bool:
        """Si aún falta analizar algo de esa conversación."""
        ...

    async def proxima(self) -> datetime | None: ...
