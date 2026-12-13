"""Cada hora, la instantánea si algo cambió; cada día, un grupo de copias comprobadas."""

import asyncio
import logging
from datetime import date

from rag.aplicacion.operacion import Instantaneas, Integridad
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

CADA_S = 3600  # RNF-23: como mucho una hora de datos en riesgo
ESPERA_INICIAL_S = 600


class TrabajadorDeOperacion:
    def __init__(self, instantaneas: Instantaneas, integridad: Integridad, reloj: Reloj) -> None:
        self._instantaneas = instantaneas
        self._integridad = integridad
        self._reloj = reloj
        self._revisado: date | None = None

    async def ejecutar(self) -> None:
        await asyncio.sleep(ESPERA_INICIAL_S)  # primero, atender lo que llegó mientras no estaba
        while True:
            await self.vuelta()
            await asyncio.sleep(CADA_S)

    async def vuelta(self) -> None:
        try:
            await self._instantaneas.hacer()
        except Exception:
            registro.exception("instantanea_fallida")
        hoy = self._reloj.ahora().date()
        if self._revisado == hoy:
            return
        try:
            await self._integridad.revisar()
            self._revisado = hoy
        except Exception:
            registro.exception("integridad_fallida")
