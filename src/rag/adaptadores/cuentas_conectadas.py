"""Las cuentas que la administración conecta desde el bot (ADR-049).

Sus datos van cifrados en la tabla `credencial`; al arrancar se vuelven a poner en la configuración
de rclone, aunque la de la persona (la semilla) haya cambiado.
"""

import asyncio
import json
import re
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
RETIRO = "retiro"  # cuáles están saliendo y cuáles se quitaron (ADR-051)
MARCA = "rag_conectada = 1"  # distingue lo conectado desde el bot de lo que trae la semilla
# Lo que rclone necesita de cada proveedor, además del usuario y la clave.
SECCIONES = {"koofr": ("type = koofr", "provider = koofr"), "mega": ("type = mega",)}
CAMPO_DE_CLAVE = {"koofr": "password", "mega": "pass"}
CAPACIDAD_POR_DEFECTO = {"koofr": 10 * 10**9, "mega": 20 * 10**9}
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
        MARCA,
        *SECCIONES[datos["proveedor"]],
        f"user = {datos['usuario']}",
        f"{CAMPO_DE_CLAVE[datos['proveedor']]} = {datos['clave']}",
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

    def _escribir_seccion(self, datos: dict[str, Any], siempre: bool) -> None:
        """Reemplaza la de la semilla; la propia se deja, que rclone pudo renovarle el permiso."""
        texto = self._config.read_text(encoding="utf-8")
        patron = rf"(?ms)^\[{re.escape(datos['nombre'])}\]\r?\n.*?(?=^\[|\Z)"
        actual = re.search(patron, texto)
        if actual and MARCA in actual.group(0) and not siempre:
            return
        resto = re.sub(patron, "", texto).rstrip()
        self._config.write_text(f"{resto}\n\n{_seccion(datos)}", encoding="utf-8")

    def _sumar(self, datos: dict[str, Any], nueva_clave: bool = False) -> CuentaDeAlmacen:
        nombre = datos["nombre"]
        self._escribir_seccion(datos, nueva_clave)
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
        await self._aplicar_retiro()
        await self._al_terminar()

    async def _retiro(self) -> dict[str, list[str]]:
        fila = await sistema.leer_credencial(self._url, RETIRO)
        guardado = json.loads(self._boveda.abrir(fila[0])) if fila else {}
        return {"saliendo": [], "retiradas": [], **guardado}

    async def _guardar_retiro(self, estado: dict[str, list[str]]) -> None:
        sellado = self._boveda.sellar(json.dumps(estado).encode())
        await sistema.guardar_credencial(self._url, RETIRO, sellado, "")

    async def _aplicar_retiro(self) -> None:
        estado = await self._retiro()
        self._cuentas[:] = [c for c in self._cuentas if c.nombre not in estado["retiradas"]]
        for cuenta in self._cuentas:
            cuenta.saliendo = cuenta.nombre in estado["saliendo"]

    async def marcar_saliente(self, nombre: str) -> None:
        estado = await self._retiro()
        estado["saliendo"] = sorted({*estado["saliendo"], nombre})
        await self._guardar_retiro(estado)

    async def retirar(self, nombre: str) -> None:
        """No vuelve al reiniciar, venga de RAG_CUENTAS o del bot."""
        otras = [c for c in await self._leer() if c["nombre"] != nombre]
        sellado = self._boveda.sellar(json.dumps(otras).encode())
        await sistema.guardar_credencial(self._url, NOMBRE, sellado, "")
        estado = await self._retiro()
        estado["saliendo"] = [n for n in estado["saliendo"] if n != nombre]
        estado["retiradas"] = sorted({*estado["retiradas"], nombre})
        await self._guardar_retiro(estado)

    async def _volver(self, nombre: str) -> None:
        """Se conecta otra vez una que se había quitado."""
        estado = await self._retiro()
        if nombre in estado["retiradas"]:
            estado["retiradas"] = [n for n in estado["retiradas"] if n != nombre]
            await self._guardar_retiro(estado)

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
        await self._volver(cuenta.nombre)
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
        await self._volver(nombre)
        cuenta = self._sumar(datos, nueva_clave=True)
        await self._al_terminar()
        return cuenta
