"""La administración conecta otra nube desde el bot (RQF-78, RQF-80).

Una nube con clave usa un enlace de un solo uso y la clave se escribe en una página del sistema,
nunca en el chat (ADR-049). Un canal de Telegram se enlaza publicando en él un código (ADR-050).
"""

import asyncio
import base64
import hashlib
import json
import secrets
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from rag.puertos.cuenta import Autorizador, Conector, CuentaDeAlmacen, ErrorDeCuenta
from rag.puertos.reloj import Reloj

# Una sola cuenta por proveedor: no se suman cupos con varias (soul, ADR-006).
PROVEEDORES = {
    "google": "Google Drive",
    "mega": "MEGA",
    "box": "Box",
    "koofr": "Koofr",
    "telegram": "Telegram",
}
CON_PERMISO = frozenset({"google", "box"})  # autorizan en su propia página (ADR-052)
VIGENCIA = timedelta(minutes=10)
INTENTOS = 5
LARGO = 200
LARGO_DE_PERMISO = 8_000  # lo que imprime «rclone authorize»


@dataclass
class _Enlace:
    huella: str
    proveedor: str
    vence: datetime
    intentos: int = INTENTOS
    estado: str = ""  # huella de lo que viaja al proveedor
    cliente: str = ""
    secreto: str = ""
    renueva: bool = False  # cambia las claves de una ya conectada


def _huella(ficha: str) -> str:
    return hashlib.sha256(ficha.encode()).hexdigest()


def _sirve(valor: str) -> bool:
    """Nada vacío ni con saltos de línea: va a un archivo de configuración."""
    return 0 < len(valor) <= LARGO and valor.isprintable()


def _permiso(pegado: str) -> str | None:
    """El permiso que imprime «rclone authorize», en una línea; None si no se puede renovar.

    Según su versión lo da tal cual o dentro de un sobre en base64, y entre marcas «--->».
    """
    if len(pegado) > LARGO_DE_PERMISO:
        return None
    texto = pegado.split("--->", 1)[-1].split("<---", 1)[0].strip()
    try:
        if not texto.startswith("{"):
            sobre = "".join(texto.split())
            texto = json.loads(base64.urlsafe_b64decode(sobre + "=" * (-len(sobre) % 4)))["token"]
        datos = json.loads(texto)
    except ValueError, KeyError, TypeError:
        return None
    if not isinstance(datos, dict) or not datos.get("refresh_token"):
        return None
    return json.dumps(datos, separators=(",", ":"))


class ConexionDeCuentas:
    def __init__(
        self,
        conector: Conector,
        cuentas: Sequence[CuentaDeAlmacen],
        reloj: Reloj,
        base: str,
        avisar: Callable[[str], Awaitable[None]],
        autorizador: Autorizador | None = None,
    ) -> None:
        self._autorizador = autorizador
        self._conector = conector
        self._cuentas = cuentas
        self._reloj = reloj
        self._base = base
        self._avisar = avisar
        self._enlace: _Enlace | None = None  # uno a la vez; se pierde al reiniciar y se pide otro
        self._codigo: _Enlace | None = None
        self._turno = asyncio.Lock()
        self.al_conectar: Callable[[], Awaitable[None]] | None = None

    def renovables(self) -> list[tuple[str, str]]:
        """Las conectadas cuyas claves se pueden cambiar sin desconectarlas."""
        puestos = {c.proveedor for c in self._cuentas if not c.saliendo}
        puestos -= {"telegram"} if self._autorizador else {"telegram", *CON_PERMISO}
        return [(clave, nombre) for clave, nombre in PROVEEDORES.items() if clave in puestos]

    def disponibles(self) -> list[tuple[str, str]]:
        puestos = {c.proveedor for c in self._cuentas}
        fuera = puestos if self._autorizador else puestos | CON_PERMISO
        return [(clave, nombre) for clave, nombre in PROVEEDORES.items() if clave not in fuera]

    def enlace(self, proveedor: str, renueva: bool = False) -> str | None:
        posibles = self.renovables() if renueva else self.disponibles()
        if proveedor == "telegram" or proveedor not in dict(posibles):
            return None
        ficha = secrets.token_urlsafe(32)
        vence = self._reloj.ahora() + VIGENCIA
        self._enlace = _Enlace(_huella(ficha), proveedor, vence, renueva=renueva)
        return f"{self._base}/cuenta/{ficha}"

    def codigo(self) -> str | None:
        """El que se publica en el canal de Telegram para enlazarlo."""
        if "telegram" not in dict(self.disponibles()):
            return None
        codigo = f"RAG-{secrets.token_hex(6).upper()}"
        self._codigo = _Enlace(_huella(codigo), "telegram", self._reloj.ahora() + VIGENCIA)
        return codigo

    def es_codigo(self, texto: str) -> bool:
        return self._valido(self._codigo, texto.strip()) is not None

    async def canal_recibido(self, chat: str, texto: str, publico: bool = False) -> bool:
        """Verdadero si el texto era el código, haya salido bien o no la conexión."""
        async with self._turno:
            if not self.es_codigo(texto):
                return False
            if publico:  # el código sigue sirviendo
                await self._avisar(
                    "Ese canal es público: lo guardado quedaría a la vista. Hazlo privado y "
                    "publica el código otra vez."
                )
                return False
            self._codigo = None
            try:
                await self._conector.conectar("telegram", chat, "")
            except ErrorDeCuenta:
                aviso = (
                    "No pude usar ese canal: el bot debe ser administrador y poder publicar y "
                    "borrar mensajes. Pide otro código en Control → Nubes."
                )
            else:
                aviso = "✈️ Telegram quedó conectado: guardará segundas copias de hasta 20 MB."
                await self._despertar()
        await self._avisar(aviso)
        return True

    async def _despertar(self) -> None:
        if self.al_conectar:
            await self.al_conectar()

    def _vivo(self, ficha: str) -> _Enlace | None:
        return self._valido(self._enlace, ficha)

    def _valido(self, enlace: _Enlace | None, ficha: str) -> _Enlace | None:
        if (
            enlace is None
            or enlace.intentos <= 0
            or self._reloj.ahora() > enlace.vence
            or not secrets.compare_digest(enlace.huella, _huella(ficha))
        ):
            return None
        return enlace

    def pendiente(self, ficha: str) -> str | None:
        enlace = self._vivo(ficha)
        return enlace.proveedor if enlace else None

    @property
    def vuelta(self) -> str:
        """La dirección que se registra en la aplicación de Google o Box."""
        return f"{self._base}/cuenta/autorizado"

    def autorizar(self, ficha: str, cliente: str, secreto: str) -> str | None:
        """A dónde mandar el navegador; None si el enlace o los datos no sirven."""
        enlace = self._vivo(ficha)
        cliente, secreto = cliente.strip(), secreto.strip()
        if enlace is None or self._autorizador is None or enlace.proveedor not in CON_PERMISO:
            return None
        if not (_sirve(cliente) and _sirve(secreto)):
            return None
        estado = secrets.token_urlsafe(32)
        enlace.estado, enlace.cliente, enlace.secreto = _huella(estado), cliente, secreto
        return self._autorizador.direccion(enlace.proveedor, cliente, self.vuelta, estado)

    async def pegar(self, ficha: str, pegado: str) -> str:
        """Box sin aplicación propia: el permiso se saca con rclone y se pega (ADR-052)."""
        async with self._turno:
            enlace = self._vivo(ficha)
            if enlace is None:
                return "vencido"
            token = _permiso(pegado)
            if enlace.proveedor != "box" or token is None:
                return "no"
            enlace.intentos -= 1
            try:
                cuenta = await self._unir(enlace, "", json.dumps({"token": token}))
            except ErrorDeCuenta:
                return "no"
            self._enlace = None
        await self._anunciar(enlace, cuenta)
        return "lista"

    def esperado(self, estado: str) -> str | None:
        """El proveedor que se está autorizando con ese estado."""
        enlace = self._enlace
        if (
            enlace is None
            or not enlace.estado
            or enlace.intentos <= 0
            or self._reloj.ahora() > enlace.vence
            or not secrets.compare_digest(enlace.estado, _huella(estado))
        ):
            return None
        return enlace.proveedor

    async def volver(self, estado: str, codigo: str) -> str:
        """«lista», «no» o «vencido», como `conectar`."""
        async with self._turno:
            enlace, autorizador = self._enlace, self._autorizador
            if enlace is None or autorizador is None or self.esperado(estado) is None:
                return "vencido"
            enlace.intentos -= 1
            try:
                token = await autorizador.canjear(
                    enlace.proveedor, enlace.cliente, enlace.secreto, codigo, self.vuelta
                )
                clave = json.dumps({"secreto": enlace.secreto, "token": token})
                cuenta = await self._unir(enlace, enlace.cliente, clave)
            except ErrorDeCuenta:
                return "no"
            self._enlace = None
        await self._anunciar(enlace, cuenta)
        return "lista"

    async def _unir(self, enlace: _Enlace, usuario: str, clave: str) -> CuentaDeAlmacen:
        accion = self._conector.renovar if enlace.renueva else self._conector.conectar
        return await accion(enlace.proveedor, usuario, clave)

    async def _anunciar(self, enlace: _Enlace, cuenta: CuentaDeAlmacen) -> None:
        await self._despertar()
        nombre = PROVEEDORES[enlace.proveedor]
        if enlace.renueva:
            await self._avisar(f"🔑 {nombre} volvió a quedar conectada.")
            return
        await self._avisar(f"☁️ {nombre} quedó conectada: {cuenta.capacidad / 10**9:.0f} GB más.")

    async def conectar(self, ficha: str, usuario: str, clave: str) -> str:
        """«lista», «no» (se puede reintentar) o «vencido»."""
        async with self._turno:
            enlace = self._vivo(ficha)
            if enlace is None:
                return "vencido"
            usuario, clave = usuario.strip(), clave.strip()
            if not (_sirve(usuario) and _sirve(clave)):
                return "no"
            enlace.intentos -= 1
            try:
                cuenta = await self._unir(enlace, usuario, clave)
            except ErrorDeCuenta:
                return "no"
            self._enlace = None
        await self._anunciar(enlace, cuenta)
        return "lista"
