"""Hace lo pendiente de una cola cuando algo cambia o vence un reintento."""

import asyncio
import logging
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from typing import Protocol

from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

ESPERA_TRAS_FALLO_S = 300


class Pendientes(Protocol):
    async def procesar_pendientes(self) -> None: ...

    async def proxima(self) -> datetime | None: ...


class TrabajadorDeCola:
    def __init__(
        self,
        cola: Pendientes,
        reloj: Reloj,
        nombre: str,
        despues: Callable[[], None] | None = None,
    ) -> None:
        self._cola = cola
        self._reloj = reloj
        self._nombre = nombre
        self._despues = despues  # avisa a quien esperaba lo que aquí se hizo
        self._aviso = asyncio.Event()

    def despertar(self) -> None:
        self._aviso.set()

    async def ejecutar(self) -> None:
        """Duerme hasta que lo despierten o venza un reintento: no consulta en bucle (Neon)."""
        while True:
            self._aviso.clear()
            espera: float | None = ESPERA_TRAS_FALLO_S
            try:
                await self._cola.procesar_pendientes()
                if self._despues:
                    self._despues()
                proxima = await self._cola.proxima()
                espera = None
                if proxima is not None:
                    espera = max((proxima - self._reloj.ahora()).total_seconds(), 1)
            except Exception:
                registro.exception("%s_detenido", self._nombre)
            with suppress(TimeoutError):
                await asyncio.wait_for(self._aviso.wait(), espera)
