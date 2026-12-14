"""Mover un archivo a otro espacio: se guarda allí y aquí va a la papelera (RQF-74)."""

from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import timedelta

from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import ADMINISTRADOR, Persona, Resumen
from rag.puertos.bandeja import BandejaDeEntrada
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo
from rag.puertos.espacios import Espacios
from rag.puertos.papelera import DIAS_EN_LA_PAPELERA, PapeleraDeArchivos
from rag.puertos.reloj import Reloj

TOQUES = ("mov", "mv")
LETRAS_DEL_ESPACIO = 8  # el final del identificador basta entre los suyos y cabe en el botón

Buscar = Callable[[Persona, str], Awaitable[Guardado | None]]


class PantallasDeMover:
    def __init__(
        self,
        catalogo: Catalogo,
        espacios: Espacios,
        bandeja: BandejaDeEntrada,
        papelera: PapeleraDeArchivos,
        canal: Canal,
        reloj: Reloj,
        buscar: Buscar,
        al_recibir: Callable[[], None],
    ) -> None:
        self._catalogo = catalogo
        self._espacios = espacios
        self._bandeja = bandeja
        self._papelera = papelera
        self._canal = canal
        self._reloj = reloj
        self._buscar = buscar
        self._al_recibir = al_recibir

    async def _decir(self, mensaje: Mensaje, texto: str, filas: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, filas)

    async def _otros(self, persona: Persona) -> list[Resumen]:
        return [
            r
            for r in await self._espacios.listar(persona)
            if r.espacio_id != persona.espacio_id and r.estado == "activo"
        ]

    async def puede(self, persona: Persona) -> bool:
        return bool(await self._otros(persona))

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion not in TOQUES:
            return False
        hexa, _, final = resto.partition(":")
        guardado = await self._buscar(persona, hexa)
        if guardado is None:
            return True
        volver = (Boton("⬅️ Ficha", f"ver:{hexa}"),)
        detalle = await self._catalogo.detalle(persona, guardado.archivo_id)
        if detalle and detalle.sensible:
            await self._decir(
                mensaje, "Está marcado sensible: quita la marca para moverlo.", (volver,)
            )
        elif accion == "mov":
            await self._elegir(persona, mensaje, guardado, hexa, volver)
        else:
            await self._mover(persona, mensaje, guardado, final, volver)
        return True

    async def _elegir(
        self,
        persona: Persona,
        mensaje: Mensaje,
        guardado: Guardado,
        hexa: str,
        volver: tuple[Boton, ...],
    ) -> None:
        filas = [
            (Boton(self._etiqueta(r), f"mv:{hexa}:{r.espacio_id.hex[-LETRAS_DEL_ESPACIO:]}"),)
            for r in await self._otros(persona)
        ]
        texto = (
            f"📦 ¿A qué espacio muevo «{esc(guardado.visible)}»?\n"
            "Allí se vuelve a leer y organizar; las correcciones que hiciste no pasan.\n"
            "En uno compartido lo verán sus miembros."
        )
        await self._decir(mensaje, texto, (*filas, volver))

    def _etiqueta(self, r: Resumen) -> str:
        return f"{r.nombre[:30]}{' · compartido' if r.tipo == 'compartido' else ''}"

    async def _mover(
        self,
        persona: Persona,
        mensaje: Mensaje,
        guardado: Guardado,
        final: str,
        volver: tuple[Boton, ...],
    ) -> None:
        destino = next(
            (r for r in await self._otros(persona) if r.espacio_id.hex.endswith(final)), None
        )
        original = await self._catalogo.original(persona, guardado.archivo_id)
        if destino is None or original is None or guardado.depurado:
            await self._decir(mensaje, "Ese archivo no se puede mover ahora.", (volver,))
            return
        ahora = self._reloj.ahora()
        purgar = ahora + timedelta(days=DIAS_EN_LA_PAPELERA)
        suyo = persona.rol == ADMINISTRADOR
        if not await self._papelera.borrar(persona, guardado.archivo_id, purgar, suyo):
            texto = "Solo puedes mover lo que tú enviaste; lo demás lo mueve quien creó el espacio."
            await self._decir(mensaje, texto, (volver,))
            return
        adjunto, nota = original
        llegada = replace(
            mensaje, id=f"mover:{guardado.archivo_id.hex}:{mensaje.id}", texto=nota, fecha=ahora
        )
        allí = replace(persona, espacio_id=destino.espacio_id, rol=destino.rol)
        admision = await self._bandeja.registrar(allí, llegada, (adjunto,))
        if not admision.admitidos:  # no cabe o no lo admite: se queda donde estaba
            await self._papelera.restaurar(persona, guardado.archivo_id, suyo)
            texto = f"No se pudo mover: «{esc(destino.nombre)}» no lo admite o no tiene espacio."
            await self._decir(mensaje, texto, (volver,))
            return
        self._al_recibir()
        texto = (
            f"📦 Lo estoy guardando en «{esc(destino.nombre)}».\n"
            f"Aquí quedó en la papelera {DIAS_EN_LA_PAPELERA} días, por si acaso."
        )
        await self._decir(mensaje, texto, ((Boton("⬅️ Mis archivos", "arc:res"),),))
