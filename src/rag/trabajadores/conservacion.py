"""Trae cada archivo recibido, lo conserva y avisa "Recibido" (E2, RQF-14)."""

import asyncio
import logging
import tempfile
from contextlib import suppress
from datetime import timedelta
from pathlib import Path

from rag.aplicacion.almacen import Almacen
from rag.dominio.tarea import Tarea
from rag.puertos.bandeja import ColaDeTareas
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

ESPERAS = tuple(timedelta(minutes=m) for m in (1, 5, 15, 60, 360))
ESPERA_TRAS_FALLO_GENERAL_S = 60


class Trabajador:
    def __init__(self, cola: ColaDeTareas, almacen: Almacen, canal: Canal, reloj: Reloj) -> None:
        self._cola = cola
        self._almacen = almacen
        self._canal = canal
        self._reloj = reloj
        self._aviso = asyncio.Event()

    def despertar(self) -> None:
        self._aviso.set()

    async def ejecutar(self) -> None:
        """Duerme hasta que lo despierten o venza un reintento: no consulta en bucle (Neon)."""
        while True:
            self._aviso.clear()
            espera: float | None = ESPERA_TRAS_FALLO_GENERAL_S
            try:
                await self.procesar_pendientes()
                proxima = await self._cola.proxima()
                espera = None
                if proxima is not None:
                    espera = max((proxima - self._reloj.ahora()).total_seconds(), 1)
            except Exception:
                registro.exception("trabajador_fallido")
            with suppress(TimeoutError):
                await asyncio.wait_for(self._aviso.wait(), espera)

    async def procesar_pendientes(self) -> None:
        while (tarea := await self._cola.tomar(self._reloj.ahora())) is not None:
            await self._hacer(tarea)

    async def _hacer(self, tarea: Tarea) -> None:
        conservado = False
        try:
            with tempfile.TemporaryDirectory() as temporal:
                original = Path(temporal) / "original"
                await self._canal.descargar(tarea.adjunto, original)
                archivo = await self._almacen.conservar(tarea.espacio_id, original, tarea.actor)
            conservado = True
            await self._canal.enviar(tarea.conversacion, f"Recibido: {tarea.adjunto.nombre}")
            await self._cola.terminar(tarea, archivo.id)
        except Exception as error:
            # Cualquier fallo deja la tarea para después: nada recibido se abandona (RQF-13).
            registro.warning("tarea_fallida", exc_info=True, extra={"tarea": str(tarea.id)})
            espera = ESPERAS[min(tarea.intentos, len(ESPERAS)) - 1]
            await self._cola.reintentar(tarea, self._reloj.ahora() + espera, type(error).__name__)
            if tarea.intentos == 1 and not conservado:
                with suppress(ErrorDeCanal):
                    await self._canal.enviar(
                        tarea.conversacion,
                        f"Aún no pude guardar {tarea.adjunto.nombre}; lo voy a reintentar.",
                    )
