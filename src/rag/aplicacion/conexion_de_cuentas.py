"""La administración conecta otra nube desde el bot (RQF-78, RQF-80).

Una nube con clave usa un enlace de un solo uso y la clave se escribe en una página del sistema,
nunca en el chat (ADR-049). Un canal de Telegram se enlaza publicando en él un código (ADR-050).
"""

import asyncio
import hashlib
import secrets
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from rag.puertos.cuenta import Conector, CuentaDeAlmacen, ErrorDeCuenta
from rag.puertos.reloj import Reloj

# Una sola cuenta por proveedor: no se suman cupos con varias (soul, ADR-006).
PROVEEDORES = {"koofr": "Koofr", "mega": "MEGA", "telegram": "Telegram"}
VIGENCIA = timedelta(minutes=10)
INTENTOS = 5
LARGO = 200


@dataclass
class _Enlace:
    huella: str
    proveedor: str
    vence: datetime
    intentos: int = INTENTOS


def _huella(ficha: str) -> str:
    return hashlib.sha256(ficha.encode()).hexdigest()


def _sirve(valor: str) -> bool:
    """Nada vacío ni con saltos de línea: va a un archivo de configuración."""
    return 0 < len(valor) <= LARGO and valor.isprintable()


class ConexionDeCuentas:
    def __init__(
        self,
        conector: Conector,
        cuentas: Sequence[CuentaDeAlmacen],
        reloj: Reloj,
        base: str,
        avisar: Callable[[str], Awaitable[None]],
    ) -> None:
        self._conector = conector
        self._cuentas = cuentas
        self._reloj = reloj
        self._base = base
        self._avisar = avisar
        self._enlace: _Enlace | None = None  # uno a la vez; se pierde al reiniciar y se pide otro
        self._codigo: _Enlace | None = None
        self._turno = asyncio.Lock()

    def disponibles(self) -> list[tuple[str, str]]:
        puestos = {c.proveedor for c in self._cuentas}
        return [(clave, nombre) for clave, nombre in PROVEEDORES.items() if clave not in puestos]

    def enlace(self, proveedor: str) -> str | None:
        if proveedor == "telegram" or proveedor not in dict(self.disponibles()):
            return None
        ficha = secrets.token_urlsafe(32)
        self._enlace = _Enlace(_huella(ficha), proveedor, self._reloj.ahora() + VIGENCIA)
        return f"{self._base}/cuenta/{ficha}"

    def codigo(self) -> str | None:
        """El que se publica en el canal de Telegram para enlazarlo."""
        if "telegram" not in dict(self.disponibles()):
            return None
        codigo = f"RAG-{secrets.token_hex(6).upper()}"
        self._codigo = _Enlace(_huella(codigo), "telegram", self._reloj.ahora() + VIGENCIA)
        return codigo

    async def canal_recibido(self, chat: str, texto: str) -> bool:
        """Verdadero si el texto era el código, haya salido bien o no la conexión."""
        async with self._turno:
            if self._valido(self._codigo, texto.strip()) is None:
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
        await self._avisar(aviso)
        return True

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
                cuenta = await self._conector.conectar(enlace.proveedor, usuario, clave)
            except ErrorDeCuenta:
                return "no"
            self._enlace = None
        await self._avisar(
            f"☁️ {PROVEEDORES[enlace.proveedor]} quedó conectada: "
            f"{cuenta.capacidad / 10**9:.0f} GB más."
        )
        return "lista"
