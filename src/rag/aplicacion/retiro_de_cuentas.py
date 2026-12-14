"""Desconectar una nube: primero se muda lo suyo a otra, después se quita (RQF-81, ADR-051)."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from rag.aplicacion.almacen import Almacen, SinCopias
from rag.aplicacion.conexion_de_cuentas import PROVEEDORES
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta, por_nombre
from rag.puertos.retiro import EstadoDeRetiro, RepositorioDeRetiro

registro = logging.getLogger(__name__)


def _visible(cuenta: CuentaDeAlmacen) -> str:
    return PROVEEDORES.get(cuenta.proveedor, cuenta.nombre)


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
        self._turno = asyncio.Lock()  # una mudanza a la vez
        self._marcando = asyncio.Lock()  # aparte: pedir o cancelar no esperan a que termine
        self.al_pedir: Callable[[], None] = lambda: None

    async def motivo(self, nombre: str) -> str | None:
        """Por qué no se puede desconectar; None si se puede."""
        cuenta = por_nombre(self._cuentas, nombre)
        if cuenta is None:
            return "Esa nube no está conectada."
        if cuenta.saliendo:
            return "Ya se está desconectando."
        # La de solo respaldo nunca tiene la única copia: siempre se puede quitar.
        if cuenta.solo_respaldo or not await self._repositorio.pendientes(nombre):
            return None
        mayor = await self._repositorio.mayor(nombre)
        resto = [c for c in self._cuentas if c is not cuenta and not c.saliendo]
        utiles = [c for c in resto if c.maximo_objeto >= mayor]
        nubes = [c for c in utiles if not c.solo_respaldo]
        if not any(not c.solo_respaldo for c in resto):
            return "Es la única nube y tiene archivos. Conecta otra antes."
        if not nubes:
            return "Sus archivos más grandes no caben en las otras nubes. Conecta otra antes."
        if len({c.proveedor for c in utiles}) < await self._repositorio.copias_por_archivo():
            return "Hay archivos con doble copia: hacen falta dos nubes distintas además de esta."
        usado = await self._repositorio.usado()
        libre = sum(max(c.capacidad - usado.get(c.nombre, 0), 0) for c in nubes)
        if usado.get(nombre, 0) > libre:
            return "Lo que guarda no cabe en las otras nubes. Conecta otra o libera espacio."
        return None

    async def pedir(self, nombre: str) -> str | None:
        """La deja saliendo; devuelve el motivo si no se puede."""
        async with self._marcando:
            if motivo := await self.motivo(nombre):
                return motivo
            cuenta = por_nombre(self._cuentas, nombre)
            assert cuenta is not None  # noqa: S101 - motivo() ya lo comprobó
            await self._estado.marcar_saliente(nombre)
            cuenta.saliendo = True
        self.al_pedir()
        return None

    async def cancelar(self, nombre: str) -> bool:
        """Deja de salir: lo ya mudado se queda donde está y la nube vuelve a recibir."""
        async with self._marcando:
            cuenta = por_nombre(self._cuentas, nombre)
            if cuenta is None or not cuenta.saliendo:
                return False
            await self._estado.cancelar(nombre)
            cuenta.saliendo = False
            self._atascadas.discard(nombre)
        return True

    async def avanzar(self) -> bool:
        """Muda lo que pueda; True si alguna sigue esperando."""
        pendiente = False
        async with self._turno:
            for cuenta in [c for c in self._cuentas if c.saliendo]:
                pendiente = not await self._vaciar(cuenta) or pendiente
        return pendiente

    async def _vaciar(self, cuenta: CuentaDeAlmacen) -> bool:
        ocupada = self._almacen.en_curso(cuenta.nombre)  # antes de leer lo anotado
        for espacio_id, archivo_id in await self._repositorio.pendientes(cuenta.nombre):
            if not cuenta.saliendo:  # se canceló
                return True
            try:
                vieja = await self._almacen.mudar(espacio_id, archivo_id, cuenta.nombre)
            except SinCopias:
                registro.warning("archivo_sin_mudar", exc_info=True)
                vieja = None
                if cuenta.solo_respaldo:
                    vieja = await self._almacen.sobrante(espacio_id, archivo_id, cuenta.nombre)
            if vieja is None:
                continue
            # Ya está verificada en otra: primero la fila, para no repetir la mudanza.
            await self._repositorio.quitar_copia(espacio_id, archivo_id, cuenta.nombre)
            await self._borrar(cuenta, vieja.objeto)
        quedan = len(await self._repositorio.pendientes(cuenta.nombre))
        if not cuenta.saliendo:
            return True
        if ocupada and not quedan:
            return False  # se vuelve en el siguiente ciclo, ya con su fila anotada
        if quedan:
            if cuenta.nombre not in self._atascadas:
                self._atascadas.add(cuenta.nombre)
                await self._avisar(
                    f"⚠️ Aún no puedo desconectar {_visible(cuenta)}: {quedan} archivo(s) no caben "
                    "o no se dejan leer. No se borra nada; lo sigo intentando. "
                    "Puedes cancelarlo en Control → Nubes."
                )
            return False
        for objeto in await self._repositorio.instantaneas(cuenta.nombre):
            await self._borrar(cuenta, objeto)
            await self._repositorio.olvidar_instantanea(objeto, cuenta.nombre)
        await self._estado.retirar(cuenta.nombre)
        self._cuentas.remove(cuenta)
        self._atascadas.discard(cuenta.nombre)
        await self._avisar(f"✅ {_visible(cuenta)} quedó desconectada: lo suyo está en las demás.")
        return True

    async def _borrar(self, cuenta: CuentaDeAlmacen, objeto: str) -> None:
        try:
            await cuenta.borrar(objeto)
        except ErrorDeCuenta:  # queda cifrado en una nube que ya no se usa
            registro.warning("objeto_sin_borrar_al_retirar", exc_info=True)
