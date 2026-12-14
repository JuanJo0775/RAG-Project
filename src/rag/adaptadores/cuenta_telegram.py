"""Un canal privado de Telegram como cuenta de solo segundas copias (ADR-050).

Cada objeto es un documento ya cifrado; Telegram solo lo entrega por el mensaje en que llegó, que
se anota en `objeto_telegram`.
"""

from pathlib import Path
from typing import Protocol

from rag.puertos.canal import ErrorDeCanal
from rag.puertos.cuenta import ErrorDeCuenta

# No hay tope de gigas publicado: este número solo ordena y no se suma a la capacidad de nube.
SIN_TOPE = 10**12
MAXIMO = 20_000_000  # el bot no puede bajar archivos de más de 20 MB


class CanalDeObjetos(Protocol):
    async def guardar_documento(self, chat: str, ruta: Path, nombre: str) -> tuple[str, str]: ...

    async def descargar_referencia(self, referencia: str, destino: Path) -> None: ...

    async def retirar_documento(self, chat: str, mensaje: str) -> None: ...


class RegistroDeObjetos(Protocol):
    async def anotar(self, objeto: str, chat: str, mensaje: str, referencia: str) -> None: ...

    async def buscar(self, objeto: str) -> tuple[str, str, str] | None:
        """(chat, mensaje, referencia) o None."""
        ...

    async def olvidar(self, objeto: str) -> None: ...


class CuentaTelegram:
    proveedor = "telegram"
    solo_respaldo = True
    saliendo = False
    capacidad = SIN_TOPE
    maximo_objeto = MAXIMO

    def __init__(
        self, nombre: str, chat: str, canal: CanalDeObjetos, registro: RegistroDeObjetos
    ) -> None:
        self.nombre = nombre
        self._chat = chat
        self._canal = canal
        self._registro = registro

    async def subir(self, origen: Path, objeto: str) -> None:
        try:
            mensaje, referencia = await self._canal.guardar_documento(self._chat, origen, objeto)
        except ErrorDeCanal as error:
            raise ErrorDeCuenta(str(error)) from None
        await self._registro.anotar(objeto, self._chat, mensaje, referencia)

    async def bajar(self, objeto: str, destino: Path) -> None:
        fila = await self._registro.buscar(objeto)
        if fila is None:
            raise ErrorDeCuenta("objeto desconocido")
        try:
            await self._canal.descargar_referencia(fila[2], destino)
        except ErrorDeCanal as error:
            raise ErrorDeCuenta(str(error)) from None

    async def borrar(self, objeto: str) -> None:
        fila = await self._registro.buscar(objeto)
        if fila is None:
            return
        try:
            await self._canal.retirar_documento(fila[0], fila[1])
        except ErrorDeCanal as error:
            raise ErrorDeCuenta(str(error)) from None
        await self._registro.olvidar(objeto)
