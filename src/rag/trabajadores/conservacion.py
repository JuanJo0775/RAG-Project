"""Trae cada archivo recibido, lo conserva y mantiene el aviso de su tanda (E2, RQF-14)."""

import asyncio
import logging
import tempfile
import zipfile
from collections.abc import Callable
from contextlib import suppress
from datetime import timedelta
from pathlib import Path

from rag.aplicacion.almacen import Almacen
from rag.aplicacion.aviso import aviso_de
from rag.dominio.cuota import LIMITE_DEL_CANAL, gb, umbral
from rag.dominio.tarea import Tarea
from rag.dominio.tipos import compatible, reconocer
from rag.dominio.tipos import declarada as declarada_de
from rag.puertos.bandeja import ColaDeTareas
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

ESPERAS = tuple(timedelta(minutes=m) for m in (1, 5, 15, 60, 360))
ESPERA_TRAS_FALLO_GENERAL_S = 60


def _motivo_de_rechazo(tarea: Tarea, ruta: Path) -> str | None:
    """Mira el archivo ya descargado: su tipo y tamaño reales, no los que dijo el canal."""
    with ruta.open("rb") as archivo:
        cabecera = archivo.read(4096)
    nombres: tuple[str, ...] = ()
    if cabecera[:4] == b"PK\x03\x04":
        with suppress(zipfile.BadZipFile), zipfile.ZipFile(ruta) as paquete:
            nombres = tuple(paquete.namelist())
    real = reconocer(cabecera, nombres)
    declarada = declarada_de(tarea.adjunto.tipo, tarea.adjunto.nombre)
    if real == "video" or (declarada is not None and not compatible(declarada, real)):
        return "tipo"
    if ruta.stat().st_size > min(tarea.maximo, LIMITE_DEL_CANAL):
        return "tamano"
    return None


class Trabajador:
    def __init__(
        self,
        cola: ColaDeTareas,
        almacen: Almacen,
        canal: Canal,
        reloj: Reloj,
        al_conservar: Callable[[], None] | None = None,
    ) -> None:
        self._al_conservar = al_conservar
        self._cola = cola
        self._almacen = almacen
        self._canal = canal
        self._reloj = reloj
        self._aviso = asyncio.Event()
        self._dicho_sin_nube = False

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
        try:
            with suppress(ErrorDeCanal):
                await self._avisar(tarea, hecha=False)
            with tempfile.TemporaryDirectory() as temporal:
                original = Path(temporal) / "original"
                motivo = None
                if tarea.adjunto.tipo == "nota":  # su texto ya llegó: no hay qué descargar
                    original.write_text(tarea.adjunto.referencia, encoding="utf-8", newline="")
                else:
                    await self._canal.descargar(tarea.adjunto, original)
                    motivo = await asyncio.to_thread(_motivo_de_rechazo, tarea, original)
                if motivo:
                    # Lo que llegó no es lo que decía: no se guarda ni se reintenta (RQF-55).
                    await self._cola.rechazar(tarea, motivo)
                    with suppress(ErrorDeCanal):
                        await self._avisar(tarea, hecha=False)
                    return
                antes = (await self._cola.uso(tarea)).confirmado
                copias = await self._copias_posibles(tarea, original.stat().st_size)
                archivo = await self._almacen.conservar(
                    tarea.espacio_id, original, tarea.actor, copias
                )
            self._dicho_sin_nube = False
            # Si no se puede confirmar, la tarea se repite: la persona debe enterarse.
            await self._avisar(tarea, hecha=True)
            await self._cola.terminar(tarea, archivo.id)
            if self._al_conservar is not None:
                self._al_conservar()
            await self._avisar_cuota(tarea, antes)
        except Exception as error:
            # Cualquier fallo deja la tarea para después: nada recibido se abandona (RQF-13).
            registro.warning("tarea_fallida", exc_info=True, extra={"tarea": str(tarea.id)})
            espera = ESPERAS[min(tarea.intentos, len(ESPERAS)) - 1]
            await self._cola.reintentar(tarea, self._reloj.ahora() + espera, type(error).__name__)
            with suppress(ErrorDeCanal):
                await self._avisar(tarea, hecha=False)
                await self._avisar_sin_nube(tarea)

    async def _copias_posibles(self, tarea: Tarea, tamano: int) -> int | None:
        """Pedir dos sin dónde poner la segunda dejaría el archivo sin guardar para siempre."""
        if tarea.copias != 2 or not self._almacen.hay_nube():
            return tarea.copias
        if self._almacen.proveedores_para(tamano) >= 2:
            return tarea.copias
        with suppress(ErrorDeCanal):
            await self._canal.enviar(
                tarea.conversacion,
                "⚠️ Guardo una sola copia: no hay una segunda nube donde quepa. "
                "La completo cuando conectes otra.",
            )
        return 1

    async def _avisar_sin_nube(self, tarea: Tarea) -> None:
        if self._dicho_sin_nube or self._almacen.hay_nube():
            return
        self._dicho_sin_nube = True
        await self._canal.enviar(
            tarea.conversacion,
            "Todavía no hay ninguna nube conectada. Lo tengo pendiente y lo guardo apenas "
            "conectes una: 🛠 Control → ☁️ Nubes.",
        )

    async def _avisar_cuota(self, tarea: Tarea, antes: int) -> None:
        """Un solo aviso al cruzar el 80 % y otro al cruzar el 95 % (RQF-57)."""
        uso = await self._cola.uso(tarea)
        cruzado = umbral(antes, uso.confirmado, uso.tamano)
        if cruzado is None or uso.aviso >= cruzado:
            return
        await self._cola.anotar_umbral(tarea, cruzado)
        texto = f"⚠️ Tu espacio va por el {cruzado} % ({gb(uso.confirmado)} de {gb(uso.tamano)})."
        with suppress(ErrorDeCanal):
            await self._canal.enviar(tarea.conversacion, texto)

    async def _avisar(self, tarea: Tarea, hecha: bool) -> None:
        tanda = await self._cola.tanda(tarea, hecha)
        texto, botones = aviso_de(tanda)
        if tanda.aviso:
            try:
                await self._canal.editar(tarea.conversacion, tanda.aviso, texto, botones)
                return
            except ErrorDeCanal:
                registro.warning("aviso_sin_editar", exc_info=True)  # quizá lo borraron
        enviado = await self._canal.enviar(tarea.conversacion, texto, botones)
        await self._cola.anotar_aviso(tarea, enviado)
