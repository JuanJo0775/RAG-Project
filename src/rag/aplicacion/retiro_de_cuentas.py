"""Desconectar una nube: primero se muda lo suyo a otra, después se quita (RQF-81, ADR-051)."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from rag.aplicacion.almacen import Almacen, SinCopias
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta, por_nombre
from rag.puertos.retiro import EstadoDeRetiro, RepositorioDeRetiro

registro = logging.getLogger(__name__)


class RetiroDeCuentas:
    def __init__(
        self,
        cuentas: list[CuentaDeAlmacen],
        almacen: Almacen,
        repositorio: RepositorioDeRetiro,
        estado: EstadoDeRetiro,
        avisar: Callable[[str], Awaitable[None]],
    ) -> None:
        self._cuentas = cuentas  # la misma lista que usa todo el sistema
        self._almacen = almacen
        self._repositorio = repositorio
        self._estado = estado
        self._avisar = avisar
        self._atascadas: set[str] = set()  # ya avisadas, para no repetir en cada ciclo
        self._turno = asyncio.Lock()
        self.al_pedir: Callable[[], None] = lambda: None

    async def motivo(self, nombre: str) -> str | None:
        """Por qué no se puede desconectar; None si se puede."""
        cuenta = por_nombre(self._cuentas, nombre)
        if cuenta is None:
            return "Esa nube no está conectada."
        if cuenta.saliendo:
            return "Ya se está desconectando."
        if not await self._repositorio.pendientes(nombre):
            return None
        resto = [c for c in self._cuentas if c is not cuenta and not c.saliendo]
        nubes = [c for c in resto if not c.solo_respaldo]
        if not nubes:
            return "Es la única nube y tiene archivos. Conecta otra antes."
        if len({c.proveedor for c in resto}) < await self._repositorio.copias_por_archivo():
            return "Hay archivos con doble copia: hacen falta dos nubes distintas además de esta."
        usado = await self._repositorio.usado()
        libre = sum(max(c.capacidad - usado.get(c.nombre, 0), 0) for c in nubes)
        if usado.get(nombre, 0) > libre:
            return "Lo que guarda no cabe en las otras nubes. Conecta otra o libera espacio."
        return None

    async def pedir(self, nombre: str) -> str | None:
        """La deja saliendo; devuelve el motivo si no se puede."""
        async with self._turno:
            if motivo := await self.motivo(nombre):
                return motivo
            cuenta = por_nombre(self._cuentas, nombre)
            assert cuenta is not None  # noqa: S101 - motivo() ya lo comprobó
            await self._estado.marcar_saliente(nombre)
            cuenta.saliendo = True
        self.al_pedir()
        return None

    async def avanzar(self) -> bool:
        """Muda lo que pueda; True si alguna sigue esperando."""
        pendiente = False
        async with self._turno:
            for cuenta in [c for c in self._cuentas if c.saliendo]:
                pendiente = not await self._vaciar(cuenta) or pendiente
        return pendiente

    async def _vaciar(self, cuenta: CuentaDeAlmacen) -> bool:
        for espacio_id, archivo_id in await self._repositorio.pendientes(cuenta.nombre):
            try:
                vieja = await self._almacen.mudar(espacio_id, archivo_id, cuenta.nombre)
            except SinCopias:
                registro.warning("archivo_sin_mudar", exc_info=True)
                continue
            if vieja is None:
                continue
            # Ya está verificada en otra: primero la fila, para no repetir la mudanza.
            await self._repositorio.quitar_copia(espacio_id, archivo_id, cuenta.nombre)
            await self._borrar(cuenta, vieja.objeto)
        quedan = len(await self._repositorio.pendientes(cuenta.nombre))
        if quedan:
            if cuenta.nombre not in self._atascadas:
                self._atascadas.add(cuenta.nombre)
                await self._avisar(
                    f"⚠️ Aún no puedo desconectar {cuenta.nombre}: {quedan} archivo(s) no caben "
                    "o no se dejan leer. No se borra nada; lo sigo intentando."
                )
            return False
        for objeto in await self._repositorio.instantaneas(cuenta.nombre):
            await self._borrar(cuenta, objeto)
            await self._repositorio.olvidar_instantanea(objeto, cuenta.nombre)
        await self._estado.retirar(cuenta.nombre)
        self._cuentas.remove(cuenta)
        self._atascadas.discard(cuenta.nombre)
        await self._avisar(f"✅ {cuenta.nombre} quedó desconectada: lo suyo está en las demás.")
        return True

    async def _borrar(self, cuenta: CuentaDeAlmacen, objeto: str) -> None:
        try:
            await cuenta.borrar(objeto)
        except ErrorDeCuenta:  # queda cifrado en una nube que ya no se usa
            registro.warning("objeto_sin_borrar_al_retirar", exc_info=True)
