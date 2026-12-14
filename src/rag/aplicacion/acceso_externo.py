"""Quién puede leer desde fuera: claves del bot, OAuth 2.1 y enlaces que vencen (RQF-37, RNF-33).

Todo sale de la clave de la persona: quitarla corta las conexiones y los enlaces.
"""

import base64
import hashlib
import hmac
import json
import secrets
from collections.abc import Sequence
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from rag.dominio.persona import Persona
from rag.puertos.acceso_externo import (
    ACCESO,
    CLAVE,
    CODIGO,
    RENOVACION,
    AccesosExternos,
    Clave,
    Secreto,
)
from rag.puertos.reloj import Reloj

PREFIJO = "rag_"
VIDA_DEL_CODIGO = timedelta(minutes=5)
VIDA_DEL_ACCESO = timedelta(hours=1)
VIDA_DE_RENOVACION = timedelta(days=90)
VIDA_DEL_ENLACE = timedelta(minutes=30)
MAXIMO_DE_CLAVES = 5
MAXIMO_DE_DESTINOS = 5
LARGO_DE_DESTINO = 400
LOCALES = ("localhost", "127.0.0.1", "::1")
# Programas de escritorio que vuelven por su propio esquema; el resto usa el equipo (127.0.0.1).
APLICACIONES = ("cursor", "vscode", "vscode-insiders", "windsurf")


def huella(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _de_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def destino_aceptable(uri: str) -> bool:
    """https, o http hacia el propio equipo, o el esquema de una aplicación (RFC 8252)."""
    partes = urlsplit(uri)
    if len(uri) > LARGO_DE_DESTINO or partes.fragment or not partes.scheme:
        return False
    if partes.scheme == "https":
        return bool(partes.hostname)
    if partes.scheme == "http":
        return partes.hostname in LOCALES
    return partes.scheme in APLICACIONES


def _mismo_destino(registrado: str, pedido: str) -> bool:
    if registrado == pedido:
        return True
    a, b = urlsplit(registrado), urlsplit(pedido)
    # Los programas de escritorio eligen el puerto al momento.
    return (
        a.scheme == b.scheme == "http"
        and a.hostname == b.hostname
        and a.hostname in LOCALES
        and (a.path, a.query) == (b.path, b.query)
        and not b.fragment
    )


class AccesoExterno:
    def __init__(self, accesos: AccesosExternos, reloj: Reloj, secreto: bytes) -> None:
        self._accesos = accesos
        self._reloj = reloj
        self._secreto = secreto

    async def crear_clave(self, persona: Persona, renovar: UUID | None = None) -> str | None:
        """Una clave más, o la nueva de `renovar`, que deja de valer con lo conectado a ella.

        None si el espacio no se puede compartir, ya hay demasiadas o `renovar` ya no existe.
        """
        if not await self._accesos.puede_compartir(persona.espacio_id):
            return None
        claves = await self._accesos.claves(persona)
        if renovar is None:
            usados = {c.numero for c in claves}
            libres = (n for n in range(1, MAXIMO_DE_CLAVES + 1) if n not in usados)
            numero = next(libres, None)
        else:
            numero = next((c.numero for c in claves if c.id == renovar), None)
            if numero is not None:
                await self._accesos.revocar(persona, renovar)
        if numero is None:
            return None
        clave = PREFIJO + secrets.token_urlsafe(32)
        await self._accesos.guardar(persona, CLAVE, huella(clave), {"numero": str(numero)}, None)
        return clave

    async def revocar(self, persona: Persona, clave_id: UUID | None = None) -> bool:
        return await self._accesos.revocar(persona, clave_id)

    async def desconectar(self, persona: Persona, ia: str) -> bool:
        return await self._accesos.desconectar(persona, ia)

    async def puede_compartir(self, persona: Persona) -> bool:
        return await self._accesos.puede_compartir(persona.espacio_id)

    async def claves(self, persona: Persona) -> list[Clave]:
        return await self._accesos.claves(persona)

    async def quien(self, token: str) -> Secreto | None:
        secreto = await self._accesos.resolver(huella(token), (CLAVE, ACCESO))
        if secreto is None:
            return None
        if secreto.clase == CLAVE:
            return Secreto(secreto.persona, CLAVE, secreto.creado, {"clave": huella(token)})
        return secreto

    def _firma(self, contenido: bytes, uso: str) -> str:
        return _b64(hmac.new(self._secreto, uso.encode() + contenido, hashlib.sha256).digest())

    def _sellar(self, datos: Any, uso: str) -> str:
        contenido = json.dumps(datos, separators=(",", ":")).encode()
        return f"{_b64(contenido)}.{self._firma(contenido, uso)}"

    def _abrir(self, sello: str, uso: str) -> Any:
        cuerpo, _, firma = sello.partition(".")
        try:
            contenido = _de_b64(cuerpo)
            if not hmac.compare_digest(firma.encode(), self._firma(contenido, uso).encode()):
                return None
            return json.loads(contenido)
        except ValueError:
            return None

    def registrar_cliente(self, destinos: Sequence[str], nombre: str) -> str | None:
        """Registro dinámico sin guardar nada: el identificador lleva sus destinos, firmados."""
        if not 0 < len(destinos) <= MAXIMO_DE_DESTINOS:
            return None
        if not all(destino_aceptable(d) for d in destinos):
            return None
        return self._sellar({"d": list(destinos), "n": nombre[:60]}, "cliente")

    def destino_valido(self, cliente: str, destino: str) -> str | None:
        """El nombre del cliente si ese destino es suyo."""
        datos = self._abrir(cliente, "cliente")
        if datos is None or not destino_aceptable(destino):
            return None
        if not any(_mismo_destino(d, destino) for d in datos["d"]):
            return None
        return str(datos["n"])

    async def autorizar(self, clave: str, cliente: str, destino: str, reto: str) -> str | None:
        """El código para canjear, si la clave vale."""
        secreto = await self._accesos.resolver(huella(clave.strip()), (CLAVE,))
        nombre = self.destino_valido(cliente, destino)
        if secreto is None or nombre is None or not reto:
            return None
        codigo = secrets.token_urlsafe(32)
        datos = {
            "clave": huella(clave.strip()),
            "cliente": huella(cliente),
            "destino": destino,
            "reto": reto,
            "ia": nombre or "App sin nombre",
        }
        vence = self._reloj.ahora() + VIDA_DEL_CODIGO
        await self._accesos.guardar(secreto.persona, CODIGO, huella(codigo), datos, vence)
        return codigo

    async def canjear(
        self, codigo: str, cliente: str, destino: str, verificador: str
    ) -> dict[str, Any] | None:
        secreto = await self._accesos.gastar(huella(codigo), (CODIGO,))
        if secreto is None:
            return None
        datos = secreto.datos
        reto = _b64(hashlib.sha256(verificador.encode()).digest())
        if (
            datos.get("cliente") != huella(cliente)
            or datos.get("destino") != destino
            or not hmac.compare_digest(reto.encode(), datos.get("reto", "").encode())
        ):
            return None
        return await self._emitir(
            secreto.persona, datos["clave"], datos["cliente"], datos.get("ia", "")
        )

    async def renovar(self, token: str, cliente: str) -> dict[str, Any] | None:
        secreto = await self._accesos.gastar(huella(token), (RENOVACION,))
        if secreto is None or secreto.datos.get("cliente") != huella(cliente):
            return None
        datos = secreto.datos
        return await self._emitir(
            secreto.persona, datos["clave"], huella(cliente), datos.get("ia", "")
        )

    async def _emitir(self, persona: Persona, clave: str, cliente: str, ia: str) -> dict[str, Any]:
        acceso, renovacion = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        datos, ahora = {"clave": clave, "cliente": cliente, "ia": ia}, self._reloj.ahora()
        await self._accesos.guardar(persona, ACCESO, huella(acceso), datos, ahora + VIDA_DEL_ACCESO)
        await self._accesos.guardar(
            persona, RENOVACION, huella(renovacion), datos, ahora + VIDA_DE_RENOVACION
        )
        return {
            "access_token": acceso,
            "token_type": "Bearer",
            "expires_in": int(VIDA_DEL_ACCESO.total_seconds()),
            "refresh_token": renovacion,
            "scope": "leer",
        }

    async def vigente(self, huella_de_la_clave: str) -> bool:
        return await self._accesos.resolver(huella_de_la_clave, (CLAVE,)) is not None

    def firmar_enlace(self, secreto: Secreto, archivo_id: UUID) -> str:
        vence = int((self._reloj.ahora() + VIDA_DEL_ENLACE).timestamp())
        return self._sellar([secreto.datos["clave"], archivo_id.hex, vence], "enlace")

    async def abrir_enlace(self, firma: str) -> tuple[Persona, UUID] | None:
        datos = self._abrir(firma, "enlace")
        if datos is None:
            return None
        clave, archivo, vence = datos
        if self._reloj.ahora().timestamp() > vence:
            return None
        secreto = await self._accesos.resolver(clave, (CLAVE,))
        return (secreto.persona, UUID(archivo)) if secreto else None
