"""Renombrar un tema desde su lista; con el nombre de otro, se unen (ADR-043)."""

from uuid import UUID

from rag.aplicacion.respuesta import responder
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.organizacion import LARGO_DEL_NOMBRE
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo
from rag.puertos.temas import Temas

TOQUES = ("tem", "temsi", "temno")
_VOLVER = (Boton("⬅️ Temas", "arc:temas:0"),)
_YA_NO = "Ese tema ya no está."


class PantallasDeTemas:
    def __init__(self, temas: Temas, catalogo: Catalogo, canal: Canal) -> None:
        self._temas = temas
        self._catalogo = catalogo
        self._canal = canal

    async def _decir(self, mensaje: Mensaje, texto: str, filas: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, filas)

    def _ver(self, tema: UUID) -> tuple[Boton, ...]:
        return (Boton("Ver el tema", f"arc:tema:{tema.hex}:0"),)

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion not in TOQUES:
            return False
        if accion == "tem":
            await self._pedir(persona, mensaje, resto)
            return True
        esperado = await self._temas.pendiente(persona)
        await self._temas.pedir(persona, None)
        if accion == "temsi" and esperado and esperado[1]:
            await self._unir(persona, mensaje, esperado[0], esperado[1])
        else:
            await self._decir(mensaje, "Está bien, no cambié nada.", (_VOLVER,))
        return True

    async def _pedir(self, persona: Persona, mensaje: Mensaje, hexa: str) -> None:
        nombres = await self._catalogo.nombres_de_temas(persona)
        tema = next((t for t in nombres if t.hex == hexa), None)
        if tema is None:
            await self._decir(mensaje, _YA_NO, (_VOLVER,))
            return
        await self._temas.pedir(persona, tema)
        texto = (
            f"✏️ Escribe el nombre nuevo para «{esc(nombres[tema])}».\n"
            "Si pones el de otro tema, te pregunto si los uno."
        )
        await self._decir(mensaje, texto, ((Boton("✖ Cancelar", "temno"),),))

    async def texto(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """True si ese texto era el nombre que se estaba esperando."""
        esperado = await self._temas.pendiente(persona)
        if esperado is None:
            return False
        await self._temas.pedir(persona, None)
        tema, destino = esperado
        nombre = " ".join(escrito.split())[:LARGO_DEL_NOMBRE]
        if destino is not None or not nombre:
            return False  # quedó una unión sin contestar: esto es otra cosa
        if otro := await self._temas.mismo_nombre(persona, tema, nombre):
            await self._temas.pedir(persona, tema, otro[0])
            botones = (Boton("Sí, unirlos", "temsi"), Boton("No", "temno"))
            texto = f"Ya hay un tema «{esc(otro[1])}». ¿Los uno en ese?"
            await self._decir(mensaje, texto, (botones,))
        elif await self._temas.renombrar(persona, tema, nombre):
            texto = f"✅ Ahora se llama «{esc(nombre)}»."
            await self._decir(mensaje, texto, (self._ver(tema), _VOLVER))
        else:
            await self._decir(mensaje, _YA_NO, (_VOLVER,))
        return True

    async def _unir(self, persona: Persona, mensaje: Mensaje, tema: UUID, destino: UUID) -> None:
        if not await self._temas.unir(persona, tema, destino):
            await self._decir(mensaje, _YA_NO, (_VOLVER,))
            return
        nombre = (await self._catalogo.nombres_de_temas(persona)).get(destino, "")
        texto = f"✅ Uní los dos en «{esc(nombre)}»."
        await self._decir(mensaje, texto, (self._ver(destino), _VOLVER))
