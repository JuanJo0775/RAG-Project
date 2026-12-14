"""Una carpeta que hace de cuenta: los originales cifrados de un respaldo en disco."""

import asyncio
import shutil
from dataclasses import dataclass
from pathlib import Path

from rag.puertos.cuenta import ErrorDeCuenta


@dataclass
class CuentaCarpeta:
    nombre: str
    raiz: Path
    proveedor: str = "disco"
    capacidad: int = 0
    maximo_objeto: int = 0
    solo_respaldo: bool = False
    saliendo: bool = False

    async def subir(self, origen: Path, objeto: str) -> None:
        await self._copiar(origen, self.raiz / objeto)

    async def bajar(self, objeto: str, destino: Path) -> None:
        await self._copiar(self.raiz / objeto, destino)

    async def borrar(self, objeto: str) -> None:
        (self.raiz / objeto).unlink(missing_ok=True)

    async def _copiar(self, origen: Path, destino: Path) -> None:
        try:
            await asyncio.to_thread(shutil.copyfile, origen, destino)
        except OSError as error:
            raise ErrorDeCuenta(f"{self.nombre}: no se pudo copiar") from error
