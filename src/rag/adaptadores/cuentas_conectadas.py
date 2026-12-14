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
SECCIONES = {
    "koofr": ("type = koofr", "provider = koofr"),
    "mega": ("type = mega",),
    "google": ("type = drive", "scope = drive.file"),
    "box": ("type = box",),
}
CON_PERMISO = ("google", "box")  # usan el permiso que dio su página (ADR-052)
CAMPO_DE_CLAVE = {"koofr": "password", "mega": "pass"}
CAPACIDAD_POR_DEFECTO = {"koofr": 10 * 10**9, "mega": 20 * 10**9, "google": 15 * 10**9,
                         "box": 10 * 10**9}  # fmt: skip
MAXIMO_POR_OBJETO = {"box": 250 * 10**6}
# El nombre que ya usa el script, para que sea la misma cuenta.
NOMBRES = {"google": "rag-gmail"}
LIMITE_S = 90

Correr = Callable[[list[str], str], Awaitable[str]]
Telegram = Callable[[str, str], CuentaDeAlmacen]  # (nombre, chat)
Muestra = Callable[[str], Awaitable[str | None]]  # un objeto que la cuenta ya guarda


async def correr_rclone(orden: list[str], entrada: str = "") -> str:
    def ejecutar() -> str:
        try:
            hecho = subprocess.run(  # noqa: S603 - sin shell; los datos van por la entrada
                orden,
                input=entrada,
                capture_output=True,
                text=True,
                encoding="utf-8",  # en Windows, sin esto una ñ de la clave se estropea
                timeout=LIMITE_S,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ErrorDeCuenta("rclone no terminó") from error
        if hecho.returncode:  # su salida puede traer el correo: no se repite (RNF-32)
            raise ErrorDeCuenta(f"rclone salió con {hecho.returncode}")
        return hecho.stdout

    return await asyncio.to_thread(ejecutar)


def _claves(datos: dict[str, Any]) -> tuple[str, ...]:
    if datos["proveedor"] in CON_PERMISO:
        if not datos["usuario"]:  # sin aplicación propia: la que trae rclone
            return (f"token = {datos['token']}",)
        return (
            f"client_id = {datos['usuario']}",
            f"client_secret = {datos['secreto']}",
            f"token = {datos['token']}",
        )
    campo = CAMPO_DE_CLAVE[datos["proveedor"]]
    return (f"user = {datos['usuario']}", f"{campo} = {datos['clave']}")


def _seccion(datos: dict[str, Any]) -> str:
    lineas = (f"[{datos['nombre']}]", MARCA, *SECCIONES[datos["proveedor"]], *_claves(datos))
    return "\n".join(lineas) + "\n"


def _bloque(texto: str, nombre: str) -> re.Match[str] | None:
    return re.search(rf"(?ms)^\[{re.escape(nombre)}\]\r?\n.*?(?=^\[|\Z)", texto)


def _token_en(config: Path, nombre: str) -> str:
    bloque = _bloque(config.read_text(encoding="utf-8"), nombre)
    hallado = re.search(r"(?m)^token = (.+?)\r?$", bloque.group(0)) if bloque else None
    return hallado.group(1) if hallado else ""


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
        muestra: Muestra | None = None,
    ) -> None:
        self._url = database_url
        self._boveda = boveda
        self._ejecutable = ejecutable
        self._config = config
        self._cuentas = cuentas  # la misma lista que usa todo el sistema
        self._al_terminar = al_terminar
        self._correr = correr
        self._telegram = telegram
        self._tokens: dict[str, str] = {}
        self._muestra = muestra
        # La lista y el retiro se leen, cambian y reescriben enteros: de a uno.
        self._cerrojo = asyncio.Lock()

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
        actual = _bloque(texto, datos["nombre"])
        if actual and MARCA in actual.group(0) and not siempre:
            return
        resto = (texto[: actual.start()] + texto[actual.end() :] if actual else texto).rstrip()
        self._config.write_text(f"{resto}\n\n{_seccion(datos)}", encoding="utf-8")

    def _al_usar(self, nombre: str) -> Callable[[], Awaitable[None]]:
        """Box cambia su permiso al usarse: se anota para cuando la semilla cambie."""

        async def terminar() -> None:
            await self._al_terminar()
            token = _token_en(self._config, nombre)
            if not token or self._tokens.get(nombre) == token:
                return
            async with self._cerrojo:
                guardadas = await self._leer()
                for datos in guardadas:
                    if datos["nombre"] == nombre and "token" in datos:
                        datos["token"] = token
                        await self._guardar_lista(guardadas)
                        self._tokens[nombre] = token

        return terminar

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
                datos.get("maximo") or datos["capacidad"],
                self._ejecutable,
                self._config,
                al_terminar=self._al_usar(nombre),
            )
            self._cuentas.append(nueva)
            return nueva
        if isinstance(cuenta, CuentaRclone):
            cuenta.al_terminar = self._al_usar(cuenta.nombre)
        return cuenta

    async def cargar(self) -> None:
        estado = await self._retiro()
        # Antes de sumar: una quitada no debe ocupar el sitio de la que se conectó después.
        self._cuentas[:] = [c for c in self._cuentas if c.nombre not in estado["retiradas"]]
        for datos in await self._leer():
            if datos["nombre"] in estado["retiradas"]:
                continue
            if datos["proveedor"] == "telegram":
                self._sumar_canal(datos)
            else:
                self._sumar(datos)
        for cuenta in self._cuentas:
            cuenta.saliendo = cuenta.nombre in estado["saliendo"]
        await self._al_terminar()

    async def _retiro(self) -> dict[str, list[str]]:
        fila = await sistema.leer_credencial(self._url, RETIRO)
        guardado = json.loads(self._boveda.abrir(fila[0])) if fila else {}
        return {"saliendo": [], "retiradas": [], **guardado}

    async def _guardar_retiro(self, estado: dict[str, list[str]]) -> None:
        sellado = self._boveda.sellar(json.dumps(estado).encode())
        await sistema.guardar_credencial(self._url, RETIRO, sellado, "")

    async def _guardar_lista(self, cuentas: list[dict[str, Any]]) -> None:
        sellado = self._boveda.sellar(json.dumps(cuentas).encode())
        await sistema.guardar_credencial(self._url, NOMBRE, sellado, "")

    async def marcar_saliente(self, nombre: str) -> None:
        async with self._cerrojo:
            estado = await self._retiro()
            estado["saliendo"] = sorted({*estado["saliendo"], nombre})
            await self._guardar_retiro(estado)

    async def cancelar(self, nombre: str) -> None:
        async with self._cerrojo:
            estado = await self._retiro()
            estado["saliendo"] = [n for n in estado["saliendo"] if n != nombre]
            await self._guardar_retiro(estado)

    async def retirar(self, nombre: str) -> None:
        """No vuelve al reiniciar, venga de RAG_CUENTAS o del bot; sus claves no se quedan."""
        async with self._cerrojo:
            await self._guardar_lista([c for c in await self._leer() if c["nombre"] != nombre])
            estado = await self._retiro()
            estado["saliendo"] = [n for n in estado["saliendo"] if n != nombre]
            estado["retiradas"] = sorted({*estado["retiradas"], nombre})
            await self._guardar_retiro(estado)
        self._borrar_seccion(nombre)
        await self._al_terminar()

    def _borrar_seccion(self, nombre: str) -> None:
        texto = self._config.read_text(encoding="utf-8")
        if actual := _bloque(texto, nombre):
            resto = texto[: actual.start()] + texto[actual.end() :]
            self._config.write_text(resto, encoding="utf-8")

    async def _volver(self, nombre: str) -> None:
        """Se conecta otra vez una que se había quitado."""
        estado = await self._retiro()
        if nombre in estado["retiradas"]:
            estado["retiradas"] = [n for n in estado["retiradas"] if n != nombre]
            await self._guardar_retiro(estado)

    async def _guardar(self, datos: dict[str, Any]) -> None:
        async with self._cerrojo:
            otras = [c for c in await self._leer() if c["proveedor"] != datos["proveedor"]]
            await self._guardar_lista([*otras, datos])
            await self._volver(datos["nombre"])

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

    async def _probar(self, datos: dict[str, Any]) -> int:
        """Entra con esos datos; devuelve el tamaño si el proveedor lo dice."""
        nombre = datos["nombre"]
        with tempfile.TemporaryDirectory(prefix="rag-") as carpeta:
            prueba = Path(carpeta) / "rclone.conf"
            prueba.write_text(_seccion(datos), encoding="utf-8")
            comunes = ["--config", str(prueba), "--retries=1"]
            try:
                salida = await self._correr(
                    [str(self._ejecutable), "about", f"{nombre}:", "--json", *comunes], ""
                )
            except ErrorDeCuenta:
                if datos["proveedor"] not in CON_PERMISO:
                    raise
                salida = ""  # no todos dicen su tamaño: basta con poder listar
                await self._correr([str(self._ejecutable), "lsd", f"{nombre}:", *comunes], "")
            if token := _token_en(prueba, nombre):
                datos["token"] = token  # la prueba pudo renovarlo
        try:
            return int(json.loads(salida).get("total") or 0)
        except ValueError:
            return 0

    async def conectar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        puesto = any(c.proveedor == proveedor for c in self._cuentas)
        if puesto or proveedor not in (*SECCIONES, "telegram"):
            raise ErrorDeCuenta("ese proveedor no se puede sumar")
        if proveedor == "telegram":
            return await self._conectar_canal(usuario)
        nombre = NOMBRES.get(proveedor, f"rag-{proveedor}")
        datos = await self._datos(nombre, proveedor, usuario, clave)
        total = await self._probar(datos)
        datos["capacidad"] = total or CAPACIDAD_POR_DEFECTO[proveedor]
        if maximo := MAXIMO_POR_OBJETO.get(proveedor):
            datos["maximo"] = maximo
        await self._guardar(datos)
        cuenta = self._sumar(datos, nueva_clave=True)
        await self._al_terminar()
        return cuenta

    async def _datos(self, nombre: str, proveedor: str, usuario: str, clave: str) -> dict[str, Any]:
        datos: dict[str, Any] = {"nombre": nombre, "proveedor": proveedor, "usuario": usuario}
        if proveedor in CON_PERMISO:
            datos.update(json.loads(clave))
        else:
            oculta = await self._correr([str(self._ejecutable), "obscure", "-"], clave)
            datos["clave"] = oculta.strip()
        return datos

    async def renovar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        """Cambia las claves de una conectada; sus archivos y su nombre se quedan."""
        cuenta = next((c for c in self._cuentas if c.proveedor == proveedor), None)
        if cuenta is None or proveedor not in SECCIONES:
            raise ErrorDeCuenta("no hay nada que renovar")
        datos = await self._datos(cuenta.nombre, proveedor, usuario, clave)
        await self._probar(datos)
        await self._comprobar_que_es_la_misma(datos)
        datos["capacidad"], datos["maximo"] = cuenta.capacidad, cuenta.maximo_objeto
        self._tokens.pop(cuenta.nombre, None)
        await self._guardar(datos)
        cuenta = self._sumar(datos, nueva_clave=True)
        await self._al_terminar()
        return cuenta

    async def _comprobar_que_es_la_misma(self, datos: dict[str, Any]) -> None:
        """Con otra cuenta del mismo proveedor, lo guardado dejaría de encontrarse."""
        objeto = await self._muestra(datos["nombre"]) if self._muestra else None
        if objeto is None:
            return
        with tempfile.TemporaryDirectory(prefix="rag-") as carpeta:
            prueba = Path(carpeta) / "rclone.conf"
            prueba.write_text(_seccion(datos), encoding="utf-8")
            cuenta = self._cuenta_de_prueba(datos, prueba)
            await cuenta.bajar(objeto, Path(carpeta) / "muestra")

    def _cuenta_de_prueba(self, datos: dict[str, Any], config: Path) -> CuentaDeAlmacen:
        nombre = datos["nombre"]
        return CuentaRclone(nombre, datos["proveedor"], nombre, 0, 0, self._ejecutable, config)
