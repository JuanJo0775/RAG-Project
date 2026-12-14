"""Conservar y recuperar originales cifrados en el grupo de cuentas (C02, ADR-007, ADR-022)."""

import asyncio
import hashlib
import logging
import tempfile
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import replace
from pathlib import Path
from uuid import UUID

from rag.dominio.archivo import COPIAS, Archivo, Copia
from rag.puertos.archivos import RepositorioDeArchivos
from rag.puertos.cifrador import Cifrador, ErrorDeCifrado
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta, por_nombre

registro = logging.getLogger(__name__)


class SinCopias(Exception):
    """Faltan copias verificadas; el archivo queda pendiente y se puede repetir."""


class NoRecuperable(Exception):
    """No hay ninguna copia sana, o el archivo no es de este espacio."""


def _huella_de(ruta: Path) -> str:
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


async def _huella(ruta: Path) -> str:
    return await asyncio.to_thread(_huella_de, ruta)


def _contexto(espacio_id: UUID, huella: str) -> bytes:
    return espacio_id.bytes + bytes.fromhex(huella)


class Almacen:
    def __init__(
        self,
        cuentas: Sequence[CuentaDeAlmacen],
        cifrador: Cifrador,
        repositorio: RepositorioDeArchivos,
        copias: int = COPIAS,
    ) -> None:
        self._cuentas = cuentas
        self._cifrador = cifrador
        self._repositorio = repositorio
        self._copias = copias
        self._en_curso: Counter[str] = Counter()  # subidas aún sin anotar, por cuenta

    def hay_nube(self) -> bool:
        return any(not (c.solo_respaldo or c.saliendo) for c in self._cuentas)

    def proveedores_para(self, tamano: int) -> int:
        """En cuántos proveedores distintos podría quedar un archivo de ese tamaño."""
        utiles = (c for c in self._cuentas if not c.saliendo and tamano <= c.maximo_objeto)
        return len({c.proveedor for c in utiles})

    def en_curso(self, nombre: str) -> bool:
        """Mientras sea así, la cuenta no se puede quitar: faltan filas por escribir."""
        return self._en_curso[nombre] > 0

    @contextmanager
    def _ocupando(self, nombre: str) -> Iterator[None]:
        self._en_curso[nombre] += 1
        try:
            yield
        finally:
            self._en_curso[nombre] -= 1

    async def conservar(
        self, espacio_id: UUID, origen: Path, actor: str, copias: int | None = None
    ) -> Archivo:
        huella = await _huella(origen)
        contexto = _contexto(espacio_id, huella)
        archivo = await self._repositorio.registrar(
            espacio_id, huella, origen.stat().st_size, self._cifrador.nueva_clave(contexto)
        )
        if archivo.depurandose:
            raise SinCopias("se está borrando: se vuelve a intentar después")
        pedidas = copias or self._copias
        hechas = await self._repositorio.copias(espacio_id, archivo.id)
        proveedores = {
            cuenta.proveedor for c in hechas if (cuenta := por_nombre(self._cuentas, c.cuenta))
        }
        if len(proveedores) < pedidas:
            await self._copiar(espacio_id, archivo, origen, proveedores, pedidas)
        if not archivo.conservado:
            await self._repositorio.marcar_conservado(espacio_id, archivo.id, actor)
        return replace(archivo, conservado=True)

    async def _copiar(
        self,
        espacio_id: UUID,
        archivo: Archivo,
        origen: Path,
        proveedores: set[str],
        pedidas: int,
    ) -> None:
        contexto = _contexto(espacio_id, archivo.huella)
        with tempfile.TemporaryDirectory() as temporal:
            cifrado = Path(temporal) / "cifrado"
            await asyncio.to_thread(self._cifrador.cifrar, origen, cifrado, archivo.clave, contexto)
            huella = await _huella(cifrado)
            # Un objeto por cada cifrado: dos envíos a la vez no se pisan ni se borran.
            objeto = f"{self._cifrador.nombre_de_objeto(contexto)}-{huella[:16]}"
            copia = Copia("", objeto, huella, cifrado.stat().st_size)
            pendientes = await self._candidatas(copia.tamano)
            while len(proveedores) < pedidas and (cuenta := self._turno(pendientes, proveedores)):
                if await self._poner(espacio_id, archivo.id, cuenta, cifrado, copia):
                    proveedores.add(cuenta.proveedor)
        if len(proveedores) < pedidas:
            raise SinCopias(f"{len(proveedores)} de {pedidas} copias")

    async def _candidatas(self, tamano: int) -> list[CuentaDeAlmacen]:
        """Cuentas donde cabe, de la que tiene más espacio libre a la que menos."""
        usado = await self._repositorio.usado()
        libres = [
            (cuenta.capacidad - usado.get(cuenta.nombre, 0), cuenta) for cuenta in self._cuentas
        ]
        libres.sort(key=lambda par: par[0], reverse=True)
        return [
            c
            for libre, c in libres
            if not c.saliendo and tamano <= libre and tamano <= c.maximo_objeto
        ]

    def _turno(
        self, pendientes: list[CuentaDeAlmacen], proveedores: set[str]
    ) -> CuentaDeAlmacen | None:
        """Saca la siguiente. La de solo respaldo va de segunda y nunca queda sola (ADR-050)."""
        principales = {c.proveedor for c in self._cuentas if not (c.solo_respaldo or c.saliendo)}
        hay_principal = bool(principales & proveedores)
        libres = [
            c
            for c in pendientes
            if c.proveedor not in proveedores and (hay_principal or not c.solo_respaldo)
        ]
        if not libres:
            return None
        elegida = next((c for c in libres if c.solo_respaldo), libres[0])
        pendientes.remove(elegida)
        return elegida

    def es_respaldo(self, copia: Copia) -> bool:
        cuenta = por_nombre(self._cuentas, copia.cuenta)
        return bool(cuenta and cuenta.solo_respaldo)

    async def _subir_y_verificar(
        self, cuenta: CuentaDeAlmacen, cifrado: Path, copia: Copia
    ) -> bool:
        vuelta = cifrado.with_name("vuelta")
        try:
            await cuenta.subir(cifrado, copia.objeto)
            await cuenta.bajar(copia.objeto, vuelta)
            igual = await _huella(vuelta) == copia.huella_cifrada
            if igual and not cuenta.saliendo:  # pudo pedirse salir mientras subía
                return True
            registro.warning("copia_no_aceptada")
            with suppress(ErrorDeCuenta):
                await cuenta.borrar(copia.objeto)
        except ErrorDeCuenta:
            registro.warning("copia_fallida", exc_info=True)
        finally:
            vuelta.unlink(missing_ok=True)
        return False

    async def estado_de_copia(self, copia: Copia) -> str:
        """sana, dañada o sin_respuesta: se baja y se compara su huella."""
        cuenta = por_nombre(self._cuentas, copia.cuenta)
        if cuenta is None:
            return "sin_respuesta"
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "cifrado"
            try:
                await cuenta.bajar(copia.objeto, destino)
            except ErrorDeCuenta:
                return "sin_respuesta"
            return "sana" if await _huella(destino) == copia.huella_cifrada else "dañada"

    async def copia_sana(self, copia: Copia) -> bool:
        """Nada se borra sin saber cuál queda buena."""
        return await self.estado_de_copia(copia) == "sana"

    async def reponer(self, espacio_id: UUID, archivo_id: UUID) -> None:
        """Crea la segunda copia a partir de una buena, sin descifrar ni usar la clave (RQF-61)."""
        hechas = await self._repositorio.copias(espacio_id, archivo_id)
        proveedores = {
            cuenta.proveedor for c in hechas if (cuenta := por_nombre(self._cuentas, c.cuenta))
        }
        if len(proveedores) >= 2:
            return
        for origen in hechas:
            cuenta = por_nombre(self._cuentas, origen.cuenta)
            if cuenta is None:
                continue
            with tempfile.TemporaryDirectory() as temporal:
                cifrado = Path(temporal) / "cifrado"
                try:
                    await cuenta.bajar(origen.objeto, cifrado)
                except ErrorDeCuenta:
                    continue
                if await _huella(cifrado) != origen.huella_cifrada:
                    continue  # esa copia está dañada: no se copia lo dañado
                molde = Copia("", origen.objeto, origen.huella_cifrada, origen.tamano)
                pendientes = await self._candidatas(molde.tamano)
                while destino := self._turno(pendientes, proveedores):
                    if await self._poner(espacio_id, archivo_id, destino, cifrado, molde):
                        return
        raise SinCopias("no se pudo reponer la segunda copia")

    async def mudar(self, espacio_id: UUID, archivo_id: UUID, saliente: str) -> Copia | None:
        """Deja en otra nube lo que está en `saliente` y devuelve la copia vieja (ADR-051).

        None si no tiene nada ahí; SinCopias si no hay una copia legible o ningún otro sitio.
        """
        hechas = await self._repositorio.copias(espacio_id, archivo_id)
        vieja = next((c for c in hechas if c.cuenta == saliente), None)
        if vieja is None:
            return None
        otras = [c for c in hechas if c.cuenta != saliente]
        proveedores = {
            cuenta.proveedor for c in otras if (cuenta := por_nombre(self._cuentas, c.cuenta))
        }
        with tempfile.TemporaryDirectory() as temporal:
            cifrado = Path(temporal) / "cifrado"
            origen = await self._bajar_una([vieja, *otras], cifrado)
            molde = Copia("", origen.objeto, origen.huella_cifrada, origen.tamano)
            pendientes = await self._candidatas(molde.tamano)
            while destino := self._turno(pendientes, proveedores):
                if await self._poner(espacio_id, archivo_id, destino, cifrado, molde):
                    return vieja
        raise SinCopias("no cabe en otra nube")

    async def _poner(
        self,
        espacio_id: UUID,
        archivo_id: UUID,
        cuenta: CuentaDeAlmacen,
        cifrado: Path,
        molde: Copia,
    ) -> bool:
        """Sube, verifica y anota como una sola cosa a ojos de quien quiera quitar la cuenta."""
        with self._ocupando(cuenta.nombre):
            if not await self._subir_y_verificar(cuenta, cifrado, molde):
                return False
            copia = replace(molde, cuenta=cuenta.nombre)
            await self._repositorio.anotar_copia(espacio_id, archivo_id, copia)
        return True

    async def sobrante(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> Copia | None:
        """La copia en `cuenta`, solo si queda otra sana en otro sitio."""
        hechas = await self._repositorio.copias(espacio_id, archivo_id)
        suya = next((c for c in hechas if c.cuenta == cuenta), None)
        for otra in hechas:
            if suya is not None and otra is not suya and await self.copia_sana(otra):
                return suya
        return None

    async def _bajar_una(self, copias: list[Copia], destino: Path) -> Copia:
        for copia in copias:
            cuenta = por_nombre(self._cuentas, copia.cuenta)
            if cuenta is None:
                continue
            try:
                await cuenta.bajar(copia.objeto, destino)
            except ErrorDeCuenta:
                continue
            if await _huella(destino) == copia.huella_cifrada:
                return copia
        raise SinCopias("no hay una copia legible")

    async def recuperar(self, espacio_id: UUID, archivo_id: UUID, destino: Path) -> None:
        archivo = await self._repositorio.buscar(espacio_id, archivo_id)
        if archivo is None:
            raise NoRecuperable("el archivo no está en este espacio")
        contexto = _contexto(espacio_id, archivo.huella)
        for copia in await self._repositorio.copias(espacio_id, archivo_id):
            cuenta = por_nombre(self._cuentas, copia.cuenta)
            if cuenta is None:
                continue
            with tempfile.TemporaryDirectory() as temporal:
                cifrado = Path(temporal) / "cifrado"
                try:
                    await cuenta.bajar(copia.objeto, cifrado)
                    await asyncio.to_thread(
                        self._cifrador.descifrar, cifrado, destino, archivo.clave, contexto
                    )
                    return
                except ErrorDeCuenta, ErrorDeCifrado:
                    registro.warning("copia_no_sirve", exc_info=True)
        raise NoRecuperable("ninguna copia está sana")
