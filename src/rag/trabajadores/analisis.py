"""Entiende lo pendiente cuando llega algo o vence un reintento."""

import asyncio
import logging
from contextlib import suppress

from rag.aplicacion.analisis import Analizador
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

ESPERA_TRAS_FALLO_S = 300


class TrabajadorDeAnalisis:
    def __init__(self, analizador: Analizador, reloj: Reloj) -> None:
        self._analizador = analizador
        self._reloj = reloj
        self._aviso = asyncio.Event()

    def despertar(self) -> None:
        self._aviso.set()

    async def ejecutar(self) -> None:
        """Duerme hasta que lo despierten o venza un reintento: no consulta en bucle (Neon)."""
        while True:
            self._aviso.clear()
            espera: float | None = ESPERA_TRAS_FALLO_S
            try:
                await self._analizador.procesar_pendientes()
                proxima = await self._analizador.proxima()
                espera = None
                if proxima is not None:
                    espera = max((proxima - self._reloj.ahora()).total_seconds(), 1)
            except Exception:
                registro.exception("analisis_detenido")
            with suppress(TimeoutError):
                await asyncio.wait_for(self._aviso.wait(), espera)
