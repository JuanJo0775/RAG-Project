"""Cuenta de almacenamiento a través de rclone: un proceso por operación, que siempre termina."""

import asyncio
import subprocess
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from rag.puertos.cuenta import ErrorDeCuenta

OPCIONES = (
    "--retries=2",
    "--low-level-retries=3",
    "--drive-use-trash=false",  # el borrado de una depuración debe liberar espacio
    "--mega-hard-delete",
)
ARCHIVO_NO_ENCONTRADO = 4  # código de salida de rclone: lo que se pedía borrar ya no está


@dataclass
class CuentaRclone:
    nombre: str
    proveedor: str
    remoto: str  # nombre de la sección en el archivo de configuración
    capacidad: int
    maximo_objeto: int
    ejecutable: Path
    config: Path
    limite_s: float = 600
    al_terminar: Callable[[], Awaitable[None]] | None = None  # rclone pudo renovar un permiso
    solo_respaldo: bool = False
    saliendo: bool = False

    def _ruta(self, objeto: str) -> str:
        return f"{self.remoto}:objetos/{objeto}"

    def _ejecutar(self, *argumentos: str, tolerar: int | None = None) -> None:
        orden = [str(self.ejecutable), *argumentos, "--config", str(self.config), *OPCIONES]
        try:
            # subprocess.run mata el proceso si vence el tiempo límite.
            resultado = subprocess.run(  # noqa: S603 - sin shell y sin datos del usuario
                orden, capture_output=True, timeout=self.limite_s, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ErrorDeCuenta(f"{self.nombre}: rclone no terminó") from error
        if resultado.returncode and resultado.returncode != tolerar:
            # Su salida puede traer el correo de la cuenta: no se repite (RNF-32).
            raise ErrorDeCuenta(f"{self.nombre}: rclone salió con {resultado.returncode}")

    async def _correr(self, *argumentos: str, tolerar: int | None = None) -> None:
        # En un hilo: el bucle selector que exige psycopg en Windows no admite subprocesos.
        try:
            await asyncio.to_thread(lambda: self._ejecutar(*argumentos, tolerar=tolerar))
        finally:
            if self.al_terminar is not None:
                await self.al_terminar()

    async def subir(self, origen: Path, objeto: str) -> None:
        # --ignore-times: sin esto, un objeto del mismo tamaño no se vuelve a subir.
        await self._correr("copyto", str(origen), self._ruta(objeto), "--ignore-times")

    async def bajar(self, objeto: str, destino: Path) -> None:
        await self._correr("copyto", self._ruta(objeto), str(destino))
        if not destino.is_file():
            raise ErrorDeCuenta(f"{self.nombre}: el objeto no está")

    async def borrar(self, objeto: str) -> None:
        # Un objeto que ya no está no es un fallo: así una depuración se puede repetir.
        await self._correr("deletefile", self._ruta(objeto), tolerar=ARCHIVO_NO_ENCONTRADO)
