"""rclone.conf guardado cifrado en la base: hay permisos que cambian al usarse (Box)."""

import hashlib
import logging
from pathlib import Path

import psycopg

from rag.adaptadores.cifrado import Boveda
from rag.adaptadores.postgres import sistema

registro = logging.getLogger(__name__)

NOMBRE = "rclone"


class ConfiguracionDeCuentas:
    """`semilla` la pone la persona; `ruta` es la copia de trabajo que rclone puede reescribir."""

    def __init__(self, database_url: str, boveda: Boveda, semilla: Path | None, ruta: Path) -> None:
        self._url = database_url
        self._boveda = boveda
        self._semilla = semilla
        self.ruta = ruta
        self._huella = ""
        self._guardado = b""

    async def preparar(self) -> None:
        inicial = self._semilla.read_bytes() if self._semilla else b""
        self._huella = hashlib.sha256(inicial).hexdigest()
        fila = await sistema.leer_credencial(self._url, NOMBRE)
        # Si la semilla cambió, la persona volvió a conectar una cuenta: manda la nueva.
        if fila and fila[1] == self._huella:
            self._guardado = self._boveda.abrir(fila[0])
        else:
            await self._guardar(inicial)
        self._escribir()

    async def abrir_vigente(self) -> bool:
        """Abre la que está en uso, sin compararla con la semilla; False si no hay ninguna."""
        fila = await sistema.leer_credencial(self._url, NOMBRE)
        if fila is None:
            return False
        self._huella = fila[1]
        self._guardado = self._boveda.abrir(fila[0])
        self._escribir()
        return True

    def _escribir(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta.touch(mode=0o600)
        self.ruta.write_bytes(self._guardado)

    async def guardar_si_cambio(self) -> None:
        try:
            actual = self.ruta.read_bytes()
            if actual != self._guardado:
                await self._guardar(actual)
        except OSError, psycopg.Error:
            registro.warning("credencial_sin_guardar", exc_info=True)

    async def _guardar(self, contenido: bytes) -> None:
        sellado = self._boveda.sellar(contenido)
        await sistema.guardar_credencial(self._url, NOMBRE, sellado, self._huella)
        self._guardado = contenido
