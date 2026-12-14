"""Cuentas y repositorio en memoria para probar el almacén sin red ni base."""

import asyncio
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid7

from rag.dominio.archivo import Archivo, Copia
from rag.puertos.cuenta import ErrorDeCuenta


class CuentaFalsa:
    def __init__(
        self, nombre: str, proveedor: str, capacidad: int = 1000, maximo: int = 1000
    ) -> None:
        self.nombre, self.proveedor = nombre, proveedor
        self.capacidad, self.maximo_objeto = capacidad, maximo
        self.objetos: dict[str, bytes] = {}
        self.caida = False
        self.corrompe = False
        self.subidas = 0
        self.solo_respaldo = False
        self.saliendo = False

    def _comprobar(self) -> None:
        if self.caida:
            raise ErrorDeCuenta(self.nombre)

    async def subir(self, origen: Path, objeto: str) -> None:
        self._comprobar()
        self.subidas += 1
        self.objetos[objeto] = origen.read_bytes()
        await asyncio.sleep(0)  # deja que otra operación se cruce, como en una red real

    async def bajar(self, objeto: str, destino: Path) -> None:
        self._comprobar()
        if objeto not in self.objetos:
            raise ErrorDeCuenta(self.nombre)
        datos = self.objetos[objeto]
        destino.write_bytes(datos + b"!" if self.corrompe else datos)

    async def borrar(self, objeto: str) -> None:
        self._comprobar()
        self.objetos.pop(objeto, None)


class RepositorioFalso:
    def __init__(self) -> None:
        self.archivos: dict[tuple[UUID, str], Archivo] = {}
        self._copias: dict[UUID, list[Copia]] = {}
        self.conservados: list[tuple[UUID, str]] = []

    async def registrar(self, espacio_id: UUID, huella: str, tamano: int, clave: bytes) -> Archivo:
        return self.archivos.setdefault(
            (espacio_id, huella), Archivo(uuid7(), huella, tamano, clave, False)
        )

    async def buscar(self, espacio_id: UUID, archivo_id: UUID) -> Archivo | None:
        for (espacio, _), archivo in self.archivos.items():
            if espacio == espacio_id and archivo.id == archivo_id:
                return archivo
        return None

    async def copias(self, espacio_id: UUID, archivo_id: UUID) -> list[Copia]:
        return list(self._copias.get(archivo_id, []))

    async def usado(self) -> dict[str, int]:
        total: dict[str, int] = {}
        for copias in self._copias.values():
            for copia in copias:
                total[copia.cuenta] = total.get(copia.cuenta, 0) + copia.tamano
        return total

    async def anotar_copia(self, espacio_id: UUID, archivo_id: UUID, copia: Copia) -> None:
        self._copias.setdefault(archivo_id, []).append(copia)

    async def marcar_conservado(self, espacio_id: UUID, archivo_id: UUID, actor: str) -> None:
        for clave, archivo in self.archivos.items():
            if archivo.id == archivo_id and not archivo.conservado:
                self.archivos[clave] = replace(archivo, conservado=True)
                self.conservados.append((archivo_id, actor))


class RetiroFalso:
    """Lo que la base sabe de las copias, sobre el mismo repositorio en memoria."""

    def __init__(self, repositorio: RepositorioFalso) -> None:
        self.repo = repositorio
        self.instantaneas_de: dict[str, list[str]] = {}
        self.salientes: list[str] = []
        self.retiradas: list[str] = []

    def _todas(self) -> list[tuple[UUID, UUID, str]]:
        return [
            (espacio, a.id, c.cuenta)
            for (espacio, _), a in self.repo.archivos.items()
            for c in self.repo._copias.get(a.id, [])
        ]

    async def pendientes(self, cuenta: str) -> list[tuple[UUID, UUID]]:
        return [(e, a) for e, a, c in self._todas() if c == cuenta]

    async def copias_por_archivo(self) -> int:
        return max((len(c) for c in self.repo._copias.values()), default=0)

    async def usado(self) -> dict[str, int]:
        return await self.repo.usado()

    async def mayor(self, cuenta: str) -> int:
        return max(
            (c.tamano for cs in self.repo._copias.values() for c in cs if c.cuenta == cuenta),
            default=0,
        )

    async def cancelar(self, nombre: str) -> None:
        self.salientes.remove(nombre)

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        self.repo._copias[archivo_id] = [
            c for c in self.repo._copias[archivo_id] if c.cuenta != cuenta
        ]

    async def instantaneas(self, cuenta: str) -> list[str]:
        return list(self.instantaneas_de.get(cuenta, []))

    async def olvidar_instantanea(self, nombre: str, cuenta: str) -> None:
        self.instantaneas_de[cuenta].remove(nombre)

    async def marcar_saliente(self, nombre: str) -> None:
        self.salientes.append(nombre)

    async def retirar(self, nombre: str) -> None:
        self.retiradas.append(nombre)
