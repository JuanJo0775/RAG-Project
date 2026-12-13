"""Borrar un archivo, ver la papelera y recuperar (ADR-042)."""

from collections.abc import Awaitable, Callable
from datetime import timedelta
from uuid import UUID

from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado
from rag.dominio.busqueda import fecha_corta
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.canal import Canal
from rag.puertos.papelera import DIAS_EN_LA_PAPELERA, PapeleraDeArchivos
from rag.puertos.reloj import Reloj

TOQUES = ("bor", "borsi", "pape", "rest")
MAXIMO_EN_LA_LISTA = 10
NO_ES_TUYO = "Solo puedes borrar lo que tú enviaste; lo demás lo borra quien creó el espacio."
_VOLVER = (Boton("⬅️ Mis archivos", "arc:res"),)

Buscar = Callable[[Persona, str], Awaitable[Guardado | None]]


class PantallasDePapelera:
    def __init__(
        self, papelera: PapeleraDeArchivos, canal: Canal, reloj: Reloj, buscar: Buscar
    ) -> None:
        self._papelera = papelera
        self._canal = canal
        self._reloj = reloj
        self._buscar = buscar

    async def _decir(self, mensaje: Mensaje, texto: str, filas: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, filas)

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion not in TOQUES:
            return False
        if accion == "pape":
            await self._lista(persona, mensaje)
        elif accion == "bor":
            await self._preguntar(persona, mensaje, resto)
        else:
            await (self._borrar if accion == "borsi" else self._recuperar)(persona, mensaje, resto)
        return True

    async def _preguntar(self, persona: Persona, mensaje: Mensaje, hexa: str) -> None:
        guardado = await self._buscar(persona, hexa)
        if guardado is None:
            return
        texto = (
            f"¿Borrar «{esc(guardado.visible)}»?\n"
            f"Va a la papelera {DIAS_EN_LA_PAPELERA} días. Después se borran el original, su texto "
            "y lo que se entendió de él; en los respaldos puede quedar un tiempo."
        )
        botones = (Boton("🗑 Sí, borrar", f"borsi:{hexa}"), Boton("No", f"ver:{hexa}"))
        await self._decir(mensaje, texto, (botones,))

    async def _borrar(self, persona: Persona, mensaje: Mensaje, hexa: str) -> None:
        archivo = _id(hexa)
        cuando = self._reloj.ahora() + timedelta(days=DIAS_EN_LA_PAPELERA)
        de_todos = persona.rol == ADMINISTRADOR
        if archivo is None or not await self._papelera.borrar(persona, archivo, cuando, de_todos):
            await self._decir(mensaje, NO_ES_TUYO, (_VOLVER,))
            return
        texto = f"🗑 Está en la papelera. Se borra del todo el {fecha_corta(cuando)}."
        await self._decir(mensaje, texto, ((Boton("↩️ Recuperar", f"rest:{hexa}"),), _VOLVER))

    async def _recuperar(self, persona: Persona, mensaje: Mensaje, hexa: str) -> None:
        archivo = _id(hexa)
        de_todos = persona.rol == ADMINISTRADOR
        if archivo is None or not await self._papelera.restaurar(persona, archivo, de_todos):
            await self._decir(mensaje, "Eso ya no está en la papelera.", (_VOLVER,))
            return
        botones = ((Boton("Ver su ficha", f"ver:{hexa}"),), _VOLVER)
        await self._decir(mensaje, "↩️ Recuperé el archivo.", botones)

    async def _lista(self, persona: Persona, mensaje: Mensaje) -> None:
        borrados = await self._papelera.listar(persona, persona.rol == ADMINISTRADOR)
        if not borrados:
            await self._decir(mensaje, "♻️ La papelera de este espacio está vacía.", (_VOLVER,))
            return
        lineas = ["♻️ Archivos borrados. Toca uno para recuperarlo."]
        filas: list[tuple[Boton, ...]] = []
        for archivo, nombre, cuando in borrados[:MAXIMO_EN_LA_LISTA]:
            lineas.append(f"• {esc(nombre)} · se borra el {fecha_corta(cuando)}")
            filas.append((Boton(f"↩️ {nombre[:30]}", f"rest:{archivo.hex}"),))
        filas.append(_VOLVER)
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))


def _id(hexa: str) -> UUID | None:
    try:
        return UUID(hex=hexa)
    except ValueError:
        return None
