"""La base se copia cifrada a las nubes y las copias se comprueban solas (C02 §7, C09 §4)."""

import asyncio
import logging
import tempfile
from collections.abc import Awaitable, Callable, Sequence
from datetime import timedelta
from pathlib import Path

from rag.aplicacion.almacen import Almacen, SinCopias
from rag.dominio.instantanea import nombre_de, sobrantes
from rag.puertos.archivos import RepositorioDeArchivos
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta, por_nombre
from rag.puertos.operacion import CopiaPorVerificar, RegistroDeInstantaneas, Verificaciones
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

PROVEEDORES = 2
REINTENTAR_EN = timedelta(days=7)
VIGENCIA = timedelta(days=30)  # una copia comprobada no se vuelve a mirar antes


class Instantaneas:
    def __init__(
        self,
        hechas: RegistroDeInstantaneas,
        cuentas: Sequence[CuentaDeAlmacen],
        exportar: Callable[[], tuple[bytes, str]],
        sellar: Callable[[bytes], bytes],
        reloj: Reloj,
    ) -> None:
        self._hechas = hechas
        self._cuentas = cuentas
        self._exportar = exportar
        self._sellar = sellar
        self._reloj = reloj

    async def hacer(self) -> bool:
        """Falso si nada cambió desde la última o ninguna nube la recibió (RNF-23)."""
        paquete, marca = await asyncio.to_thread(self._exportar)
        if marca == await self._hechas.marca_de_la_ultima():
            return False
        nombre = nombre_de(self._reloj.ahora())
        proveedores: set[str] = set()
        with tempfile.TemporaryDirectory() as temporal:
            sellado = Path(temporal) / "instantanea"
            sellado.write_bytes(self._sellar(paquete))
            for cuenta in self._cuentas:
                if len(proveedores) >= PROVEEDORES:
                    break
                # Sin la base no se podría hallar en Telegram el respaldo de la base.
                if cuenta.proveedor in proveedores or cuenta.solo_respaldo or cuenta.saliendo:
                    continue
                try:
                    await cuenta.subir(sellado, nombre)
                except ErrorDeCuenta:
                    registro.warning("instantanea_sin_subir", exc_info=True)
                    continue
                await self._hechas.anotar(nombre, cuenta.nombre, marca)
                proveedores.add(cuenta.proveedor)
        if proveedores:
            await self._podar()
        return bool(proveedores)

    async def _podar(self) -> None:
        todas = await self._hechas.todas()
        viejas = set(sobrantes([n for n, _ in todas], self._reloj.ahora()))
        for nombre, donde in todas:
            cuenta = por_nombre(self._cuentas, donde)
            if nombre not in viejas or cuenta is None:
                continue
            try:
                await cuenta.borrar(nombre)
            except ErrorDeCuenta:
                registro.warning("instantanea_sin_borrar", exc_info=True)
                continue
            await self._hechas.olvidar(nombre, donde)


class Integridad:
    def __init__(
        self,
        verificaciones: Verificaciones,
        almacen: Almacen,
        archivos: RepositorioDeArchivos,
        cuentas: Sequence[CuentaDeAlmacen],
        reloj: Reloj,
        avisar: Callable[[str], Awaitable[None]],
    ) -> None:
        self._verificaciones = verificaciones
        self._almacen = almacen
        self._archivos = archivos
        self._cuentas = cuentas
        self._reloj = reloj
        self._avisar = avisar

    async def revisar(self) -> None:
        """Comprueba un grupo de copias; lo dañado se repone desde una sana (RNF-26)."""
        ahora = self._reloj.ahora()
        repuestas = perdidas = sin_respuesta = 0
        for pendiente in await self._verificaciones.por_verificar(ahora - VIGENCIA):
            copia = pendiente.copia
            estado = await self._almacen.estado_de_copia(copia)
            if estado == "sana":
                await self._verificaciones.marcar_verificada(
                    pendiente.archivo_id, copia.cuenta, ahora
                )
                continue
            if estado == "sin_respuesta":
                sin_respuesta += 1
            elif await self._reponer(pendiente):
                repuestas += 1
                continue
            else:
                perdidas += 1
            # Vuelve a la fila en una semana, sin tapar a las demás.
            await self._verificaciones.marcar_verificada(
                pendiente.archivo_id, copia.cuenta, ahora - VIGENCIA + REINTENTAR_EN
            )
        lineas = []
        if repuestas:
            lineas.append(f"Encontré {repuestas} copias dañadas y las repuse desde la otra.")
        if perdidas:
            lineas.append(
                f"⚠️ {perdidas} originales tienen su copia dañada y no hay otra sana. "
                "Si tienes respaldo en disco, recupéralos de ahí."
            )
        if sin_respuesta:
            lineas.append(f"No pude comprobar {sin_respuesta} copias: la nube no las entregó.")
        if lineas:
            await self._avisar("\n".join(["🩺 Comprobación de copias", *lineas]))

    async def _reponer(self, pendiente: CopiaPorVerificar) -> bool:
        mala = pendiente.copia
        otras = [
            c
            for c in await self._archivos.copias(pendiente.espacio_id, pendiente.archivo_id)
            if c.cuenta != mala.cuenta
        ]
        for otra in otras:
            if await self._almacen.estado_de_copia(otra) != "sana":
                continue
            cuenta = por_nombre(self._cuentas, mala.cuenta)
            assert cuenta is not None  # noqa: S101 - acaba de leer de ella
            try:
                await cuenta.borrar(mala.objeto)
                await self._verificaciones.quitar_copia(
                    pendiente.espacio_id, pendiente.archivo_id, mala.cuenta
                )
                await self._almacen.reponer(pendiente.espacio_id, pendiente.archivo_id)
            except ErrorDeCuenta, SinCopias:
                registro.warning("copia_sin_reponer", exc_info=True)
                return False
            return True
        return False
