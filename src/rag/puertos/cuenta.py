"""Una cuenta del grupo de almacenamiento (ADR-006)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol


class ErrorDeCuenta(Exception):
    """La cuenta no pudo completar la operación."""


class CuentaDeAlmacen(Protocol):
    nombre: str
    proveedor: str
    capacidad: int  # bytes que el sistema se permite usar
    maximo_objeto: int
    solo_respaldo: bool  # nunca guarda la única copia
    saliendo: bool  # se está desconectando: no recibe nada más

    async def subir(self, origen: Path, objeto: str) -> None: ...

    async def bajar(self, objeto: str, destino: Path) -> None: ...

    async def borrar(self, objeto: str) -> None: ...


def por_nombre(cuentas: Sequence[CuentaDeAlmacen], nombre: str) -> CuentaDeAlmacen | None:
    """Se busca cada vez: la administración puede conectar cuentas sin reiniciar (ADR-049)."""
    return next((c for c in cuentas if c.nombre == nombre), None)


class PermisoSinAplicacion(Protocol):
    """Pide el permiso con una aplicación que ya existe (ADR-054)."""

    async def pedir(self) -> str:
        """Dónde conceder el acceso; levanta ErrorDeCuenta."""
        ...

    async def entregar(self, codigo: str, estado: str) -> str:
        """Lo que devolvió la vuelta, canjeado por el permiso; levanta ErrorDeCuenta."""
        ...


class Autorizador(Protocol):
    """El permiso por la página del proveedor (ADR-052)."""

    def direccion(self, proveedor: str, cliente: str, vuelta: str, estado: str) -> str: ...

    async def canjear(
        self, proveedor: str, cliente: str, secreto: str, codigo: str, vuelta: str
    ) -> str:
        """El permiso renovable; levanta ErrorDeCuenta."""
        ...


class Conector(Protocol):
    async def conectar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        """Prueba las claves, guarda la cuenta y la suma al grupo; levanta ErrorDeCuenta."""
        ...

    async def renovar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        """Cambia las claves de la ya conectada; levanta ErrorDeCuenta si es otra cuenta."""
        ...
