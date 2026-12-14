"""Corre la depuración cuando algo vence o alguien pide vaciar un espacio (RQF-65)."""

import asyncio
import logging
from contextlib import suppress

from rag.aplicacion.mantenimiento import Mantenimiento
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

ESPERA_TRAS_FALLO_S = 300
ESPERA_MAXIMA_S = 86400  # se despierta al menos una vez al día


class TrabajadorDeMantenimiento:
    def __init__(
        self, servicio: Mantenimiento, reloj: Reloj, retiro: RetiroDeCuentas | None = None
    ) -> None:
        self._servicio = servicio
        self._retiro = retiro
        self._reloj = reloj
        self._aviso = asyncio.Event()

    def despertar(self) -> None:
        self._aviso.set()

    async def ejecutar(self) -> None:
        """Duerme hasta la próxima fecha o hasta que lo despierten: no consulta en bucle (Neon)."""
        while True:
            self._aviso.clear()
            espera: float = ESPERA_TRAS_FALLO_S
            try:
                await self._servicio.depurar()
                await self._servicio.depurar_archivos()
                await self._servicio.purgar_borrados()
                await self._servicio.ajustar_copias()
                proxima = await self._servicio.proxima()
                if proxima is None:
                    espera = ESPERA_MAXIMA_S
                else:
                    falta = (proxima - self._reloj.ahora()).total_seconds()
                    # Si ya venció y sigue ahí, algo falló: se reintenta en un rato.
                    espera = ESPERA_TRAS_FALLO_S if falta <= 0 else min(falta, ESPERA_MAXIMA_S)
                if self._retiro and await self._retiro.avanzar():
                    espera = min(espera, ESPERA_TRAS_FALLO_S)
            except Exception:
                registro.exception("mantenimiento_fallido")
            with suppress(TimeoutError):
                await asyncio.wait_for(self._aviso.wait(), espera)
