"""Depurar lo que venció: primero las nubes, solo después las filas (AC-04, AC-15, RQF-65)."""

import logging
from collections.abc import Sequence
from datetime import datetime

from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from rag.puertos.mantenimiento import RepositorioDeMantenimiento
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)


class Mantenimiento:
    def __init__(
        self,
        repositorio: RepositorioDeMantenimiento,
        cuentas: Sequence[CuentaDeAlmacen],
        reloj: Reloj,
    ) -> None:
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
