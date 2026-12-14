"""El PIN opcional (RQF-68, ADR-025): tras 12 h sin uso y antes de borrar.

Enviar archivos nunca se frena: recibir no muestra nada de lo guardado.
"""

import hmac
import secrets
from datetime import datetime
from uuid import UUID

from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.pin import BLOQUEO, FRESCO, Pin, derivar, hace_falta
from rag.dominio.teclado import LARGO, mascara, teclas
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.pin import Pines
from rag.puertos.reloj import Reloj

_DESTRUCTIVOS = ("quitar_si:", "esp:borrar", "esp:vaciar", "dep:si", "borsi:", "mv:", "sug:b:")
_ELEGIR = "Elige un PIN de 6 dígitos."
_PEDIDOS = {
    "entrar": "Marca tu PIN y después repite lo que pedías.",
    "nuevo": _ELEGIR,
    "repetir": "Márcalo otra vez para confirmar.",
    "cambiar": "Marca tu PIN actual.",
    "quitar": "Marca tu PIN actual para quitarlo.",
}
_BLOQUEADO = (
    "🔒 Tu PIN está bloqueado 24 horas tras cinco fallos. Si lo olvidaste, "
    "pide a la administración que lo quite."
)


def es_destructivo(dato: str) -> bool:
    return dato.startswith(_DESTRUCTIVOS)


def _bloqueado(pin: Pin, ahora: datetime) -> bool:
    return pin.bloqueado_hasta is not None and pin.bloqueado_hasta > ahora


class PantallasDePin:
    def __init__(self, pines: Pines, canal: Canal, reloj: Reloj) -> None:
        self._pines = pines
        self._canal = canal
        self._reloj = reloj

    async def esperando(self, persona: Persona) -> bool:
        pin = await self._pines.leer(persona.usuario_id)
        return pin is not None and pin.esperando is not None

    async def paso(self, persona: Persona, mensaje: Mensaje, destructiva: bool) -> bool:
        """True si puede seguir; si no, se le pide el PIN y lo pedido se descarta."""
        pin = await self._pines.leer(persona.usuario_id)
        if pin is None or pin.huella is None:
            return True
        ahora = self._reloj.ahora()
        if not (_bloqueado(pin, ahora) or hace_falta(pin, ahora, destructiva)):
            await self._pines.ver(persona.usuario_id, ahora)
            return True
        await self._pedir(persona, mensaje, pin, "entrar")
        return False

    async def orden(self, persona: Persona, mensaje: Mensaje, orden: str) -> bool:
        if orden != "/pin":
            return False
        pin = await self._pines.leer(persona.usuario_id)
        if pin is None or pin.huella is None:
            await self._pedir(persona, mensaje, pin, "nuevo")
        else:
            botones = (Boton("Cambiarlo", "pinm:cambiar"), Boton("Quitarlo", "pinm:quitar"))
            await self._canal.enviar(mensaje.conversacion, "🔒 Tienes PIN.", (botones,))
        return True

    async def menu(self, persona: Persona, mensaje: Mensaje, que: str) -> None:
        pin = await self._pines.leer(persona.usuario_id)
        if pin is not None and que in ("cambiar", "quitar"):
            await self._pedir(persona, mensaje, pin, que)

    async def cancelar(self, persona: Persona) -> None:
        pin = await self._pines.leer(persona.usuario_id)
        if pin is not None and pin.esperando is not None:
            await self._pines.esperar(persona.usuario_id, pin.sal, None)

    async def tecla(self, persona: Persona, mensaje: Mensaje, tecla: str) -> bool:
        """Un toque del teclado; False si no es para el PIN."""
        pin = await self._pines.leer(persona.usuario_id)
        if pin is None or pin.esperando is None:
            return False
        if tecla == "x":
            await self.cancelar(persona)
            await self._editar(mensaje, "Cancelado.")
        elif tecla == "b" or (len(tecla) == 1 and tecla.isdigit()):
            digitos = await self._pines.teclear(persona.usuario_id, tecla)
            if digitos is None:
                return True
            if len(digitos) < LARGO:
                texto = f"{_PEDIDOS[pin.esperando]}\n\n{mascara(digitos)}"
                await self._editar(mensaje, texto, teclas(respaldo=False))
            else:
                await self._resolver(persona, mensaje, pin, digitos)
        return True

    async def escrito(self, persona: Persona, mensaje: Mensaje) -> bool:
        """El PIN tecleado como mensaje: se borra del chat. False si no era un PIN."""
        texto = mensaje.texto.strip()
        pin = await self._pines.leer(persona.usuario_id)
        if pin is None or pin.esperando is None:
            return False
        if len(texto) != LARGO or not texto.isdecimal():
            await self.cancelar(persona)  # cambió de idea
            return False
        try:
            await self._canal.borrar(mensaje.conversacion, mensaje.id)
        except ErrorDeCanal:
            await self._canal.enviar(mensaje.conversacion, "Borra tú el mensaje con tu PIN.")
        await self._resolver(persona, mensaje, pin, texto)
        return True

    async def _pedir(
        self, persona: Persona, mensaje: Mensaje, pin: Pin | None, que: str, antes: str = ""
    ) -> None:
        if pin and _bloqueado(pin, self._reloj.ahora()):
            await self._canal.enviar(mensaje.conversacion, _BLOQUEADO)
            return
        sal = pin.sal if pin else secrets.token_bytes(16)
        await self._pines.esperar(persona.usuario_id, sal, que)
        texto = f"{antes}🔒 {_PEDIDOS[que]}\n\n{mascara('')}"
        await self._canal.enviar(mensaje.conversacion, texto, teclas(respaldo=False))

    async def _resolver(self, persona: Persona, mensaje: Mensaje, pin: Pin, digitos: str) -> None:
        usuario, ahora = persona.usuario_id, self._reloj.ahora()
        huella = derivar(digitos, pin.sal)
        que = pin.esperando
        await self._pines.esperar(usuario, pin.sal, None)
        actual = await self._pines.leer(usuario)
        if actual is not None and _bloqueado(actual, ahora):  # otro intento acaba de bloquear
            await self._decir(mensaje, _BLOQUEADO)
            return
        if que == "nuevo":
            await self._pines.proponer(usuario, huella)
            await self._pedir(persona, mensaje, pin, "repetir")
        elif que == "repetir":
            await self._estrenar(persona, mensaje, pin, usuario, huella)
        elif pin.huella is None or not hmac.compare_digest(huella, pin.huella):
            await self._fallo(persona, mensaje, pin, que or "entrar")
        elif que == "quitar":
            await self._pines.quitar(usuario)
            await self._decir(mensaje, "Quité tu PIN.")
        else:
            await self._pines.confirmar(usuario, ahora, ahora + FRESCO)
            if que == "cambiar":
                await self._pedir(persona, mensaje, pin, "nuevo")
            else:
                await self._decir(mensaje, "✅ Listo. Repite lo que pedías.")

    async def _estrenar(
        self, persona: Persona, mensaje: Mensaje, pin: Pin, usuario: UUID, huella: bytes
    ) -> None:
        actual = await self._pines.leer(usuario)
        if actual is None or actual.propuesta is None:
            return
        if not hmac.compare_digest(huella, actual.propuesta):
            await self._pedir(persona, mensaje, pin, "nuevo", "No coinciden.\n")
            return
        ahora = self._reloj.ahora()
        await self._pines.fijar(usuario, ahora, ahora + FRESCO)
        horas = int(BLOQUEO.total_seconds() // 3600)
        await self._decir(
            mensaje,
            "✅ PIN activado. Lo pediré tras 12 horas sin usarlo y antes de borrar. "
            f"Cinco fallos lo bloquean {horas} horas.",
        )

    async def _fallo(self, persona: Persona, mensaje: Mensaje, pin: Pin, que: str) -> None:
        if await self._pines.fallar(persona.usuario_id, self._reloj.ahora()):
            await self._decir(mensaje, _BLOQUEADO)
            return
        await self._pedir(persona, mensaje, pin, que, "❌ Ese no es.\n")

    async def _decir(self, mensaje: Mensaje, texto: str) -> None:
        await self._canal.enviar(mensaje.conversacion, texto)

    async def _editar(self, mensaje: Mensaje, texto: str, botones: Filas = ()) -> None:
        try:
            await self._canal.editar(mensaje.conversacion, mensaje.id, texto, botones)
        except ErrorDeCanal:
            await self._canal.enviar(mensaje.conversacion, texto, botones)
