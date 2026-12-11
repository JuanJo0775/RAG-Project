"""Depurar lo que venció: primero las nubes, solo después las filas (AC-04, AC-15, RQF-65)."""

import logging
from collections.abc import Sequence
from datetime import datetime, timedelta

from rag.aplicacion.almacen import Almacen, SinCopias
from rag.puertos.archivos import RepositorioDeArchivos
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from rag.puertos.mantenimiento import Ajuste, RepositorioDeMantenimiento
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

ESPERAS = tuple(timedelta(minutes=m) for m in (1, 5, 15, 60, 360))


class Mantenimiento:
    def __init__(
        self,
        repositorio: RepositorioDeMantenimiento,
        cuentas: Sequence[CuentaDeAlmacen],
        reloj: Reloj,
        almacen: Almacen,
        archivos: RepositorioDeArchivos,
    ) -> None:
        self._almacen = almacen
        self._archivos = archivos
        self._repositorio = repositorio
        self._cuentas = {cuenta.nombre: cuenta for cuenta in cuentas}
        self._reloj = reloj

    async def depurar(self) -> int:
        """Cuántos espacios depuró. Lo que falla queda pendiente para el siguiente ciclo."""
        hechos = 0
        for vencido in await self._repositorio.vencidos(self._reloj.ahora()):
            objetos = await self._repositorio.objetos_de(vencido.espacio_id)
            if not await self._borrar_objetos(objetos):
                continue  # una nube falló: las filas se quedan para poder reintentar
            if await self._repositorio.borrar_filas(vencido.espacio_id, vencido.entero, objetos):
                hechos += 1
        return hechos

    async def ajustar_copias(self) -> int:
        """Repone o retira segundas copias; lo que falla se reintenta más tarde (RQF-61)."""
        hechos = 0
        ahora = self._reloj.ahora()
        for ajuste in await self._repositorio.ajustes_pendientes(ahora):
            try:
                if ajuste.accion == "reponer":
                    await self._almacen.reponer(ajuste.espacio_id, ajuste.archivo_id)
                else:
                    await self._retirar(ajuste)
            except (SinCopias, ErrorDeCuenta) as error:
                registro.warning("ajuste_de_copias_fallido", exc_info=True)
                espera = ESPERAS[min(ajuste.intentos, len(ESPERAS) - 1)]
                await self._repositorio.fallar_ajuste(
                    ajuste.id, type(error).__name__, ahora + espera
                )
                continue
            await self._repositorio.cerrar_ajuste(ajuste.id)
            hechos += 1
        return hechos

    async def _retirar(self, ajuste: Ajuste) -> None:
        copias = await self._archivos.copias(ajuste.espacio_id, ajuste.archivo_id)
        for sobrante in copias[1:]:  # la primera, la más antigua, se queda
            cuenta = self._cuentas.get(sobrante.cuenta)
            if cuenta is None:
                raise ErrorDeCuenta(f"cuenta desconocida: {sobrante.cuenta}")
            await cuenta.borrar(sobrante.objeto)  # primero la nube, después la fila
            await self._repositorio.quitar_copia(
                ajuste.espacio_id, ajuste.archivo_id, sobrante.cuenta
            )

    async def proxima(self) -> datetime | None:
        return await self._repositorio.proxima()

    async def _borrar_objetos(self, objetos: tuple[tuple[str, str], ...]) -> bool:
        completo = True
        for nombre, objeto in objetos:
            cuenta = self._cuentas.get(nombre)
            if cuenta is None:
                registro.warning("depuracion_cuenta_desconocida", extra={"cuenta": nombre})
                completo = False
                continue
            try:
                await cuenta.borrar(objeto)
            except ErrorDeCuenta:
                registro.warning("depuracion_objeto_sin_borrar", exc_info=True)
                completo = False
        return completo
