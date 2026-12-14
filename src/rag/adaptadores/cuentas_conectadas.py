"""Las cuentas que la administración conecta desde el bot (ADR-049).

Sus datos van cifrados en la tabla `credencial`; al arrancar se vuelven a poner en la configuración
de rclone, aunque la de la persona (la semilla) haya cambiado.
"""

import asyncio
import json
import secrets
import subprocess
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from rag.adaptadores.cifrado import Boveda
from rag.adaptadores.postgres import sistema
from rag.adaptadores.rclone import CuentaRclone
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta

NOMBRE = "cuentas"
# Lo que rclone necesita de cada proveedor, además del usuario y la clave.
SECCIONES = {"koofr": ("type = koofr", "provider = koofr")}
CAPACIDAD_POR_DEFECTO = {"koofr": 10 * 10**9}
LIMITE_S = 90

Correr = Callable[[list[str], str], Awaitable[str]]
Telegram = Callable[[str, str], CuentaDeAlmacen]  # (nombre, chat)


async def correr_rclone(orden: list[str], entrada: str = "") -> str:
    def ejecutar() -> str:
        try:
            hecho = subprocess.run(  # noqa: S603 - sin shell; los datos van por la entrada
                orden, input=entrada, capture_output=True, text=True, timeout=LIMITE_S, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ErrorDeCuenta("rclone no terminó") from error
        if hecho.returncode:  # su salida puede traer el correo: no se repite (RNF-32)
            raise ErrorDeCuenta(f"rclone salió con {hecho.returncode}")
        return hecho.stdout

    return await asyncio.to_thread(ejecutar)


def _seccion(datos: dict[str, Any]) -> str:
    lineas = (
        f"[{datos['nombre']}]",
        *SECCIONES[datos["proveedor"]],
        f"user = {datos['usuario']}",
        f"password = {datos['clave']}",
    )
    return "\n".join(lineas) + "\n"


class CuentasConectadas:
    def __init__(
        self,
        database_url: str,
        boveda: Boveda,
        ejecutable: Path,
        config: Path,
        cuentas: list[CuentaDeAlmacen],
        al_terminar: Callable[[], Awaitable[None]],
        correr: Correr = correr_rclone,
        telegram: Telegram | None = None,
    ) -> None:
        self._url = database_url
        self._boveda = boveda
        self._ejecutable = ejecutable
        self._config = config
        self._cuentas = cuentas  # la misma lista que usa todo el sistema
        self._al_terminar = al_terminar
        self._correr = correr
        self._telegram = telegram

    async def _leer(self) -> list[dict[str, Any]]:
        fila = await sistema.leer_credencial(self._url, NOMBRE)
        return json.loads(self._boveda.abrir(fila[0])) if fila else []

    def _sumar_canal(self, datos: dict[str, Any]) -> None:
        # Fuera del servicio no hay bot: el archivo se toma de su copia en una nube.
        if self._telegram and not any(c.proveedor == "telegram" for c in self._cuentas):
            self._cuentas.append(self._telegram(datos["nombre"], datos["chat"]))

    def _sumar(self, datos: dict[str, Any]) -> CuentaDeAlmacen:
        nombre = datos["nombre"]
        texto = self._config.read_text(encoding="utf-8")
        if f"[{nombre}]" not in texto:
            self._config.write_text(f"{texto.rstrip()}\n\n{_seccion(datos)}", encoding="utf-8")
        cuenta = next((c for c in self._cuentas if c.proveedor == datos["proveedor"]), None)
        if cuenta is None:
            nueva = CuentaRclone(
                nombre,
                datos["proveedor"],
                nombre,
                datos["capacidad"],
                datos["capacidad"],
                self._ejecutable,
                self._config,
                al_terminar=self._al_terminar,
            )
            self._cuentas.append(nueva)
            return nueva
        return cuenta

    async def cargar(self) -> None:
        for datos in await self._leer():
            if datos["proveedor"] == "telegram":
                self._sumar_canal(datos)
            else:
                self._sumar(datos)
        await self._al_terminar()

    async def _guardar(self, datos: dict[str, Any]) -> None:
        otras = [c for c in await self._leer() if c["proveedor"] != datos["proveedor"]]
        sellado = self._boveda.sellar(json.dumps([*otras, datos]).encode())
        await sistema.guardar_credencial(self._url, NOMBRE, sellado, "")

    async def _conectar_canal(self, chat: str) -> CuentaDeAlmacen:
        """Sube, baja, compara y borra un archivo de prueba antes de darlo por bueno."""
        if self._telegram is None:
            raise ErrorDeCuenta("aquí no hay bot")
        cuenta = self._telegram("rag-telegram", chat)
        objeto = f"prueba-{secrets.token_hex(8)}"
        with tempfile.TemporaryDirectory(prefix="rag-") as carpeta:
            origen, vuelta = Path(carpeta) / "origen", Path(carpeta) / "vuelta"
            origen.write_bytes(secrets.token_bytes(1024))
            await cuenta.subir(origen, objeto)
            await cuenta.bajar(objeto, vuelta)
            igual = vuelta.read_bytes() == origen.read_bytes()
            await cuenta.borrar(objeto)
        if not igual:
            raise ErrorDeCuenta("el canal devolvió algo distinto")
        await self._guardar({"nombre": cuenta.nombre, "proveedor": "telegram", "chat": chat})
        self._cuentas.append(cuenta)
        return cuenta

    async def conectar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        puesto = any(c.proveedor == proveedor for c in self._cuentas)
        if puesto or proveedor not in (*SECCIONES, "telegram"):
            raise ErrorDeCuenta("ese proveedor no se puede sumar")
        if proveedor == "telegram":
            return await self._conectar_canal(usuario)
        nombre = f"rag-{proveedor}"
        oculta = await self._correr([str(self._ejecutable), "obscure", "-"], clave)
        datos: dict[str, Any] = {
            "nombre": nombre,
            "proveedor": proveedor,
            "usuario": usuario,
            "clave": oculta.strip(),
        }
        with tempfile.TemporaryDirectory(prefix="rag-") as carpeta:
            prueba = Path(carpeta) / "rclone.conf"
            prueba.write_text(_seccion(datos), encoding="utf-8")
            orden = [str(self._ejecutable), "about", f"{nombre}:", "--json"]
            salida = await self._correr([*orden, "--config", str(prueba), "--retries=1"], "")
        try:
            total = int(json.loads(salida).get("total") or 0)
        except ValueError:
            total = 0
        datos["capacidad"] = total or CAPACIDAD_POR_DEFECTO[proveedor]
        await self._guardar(datos)
        cuenta = self._sumar(datos)
        await self._al_terminar()
        return cuenta
