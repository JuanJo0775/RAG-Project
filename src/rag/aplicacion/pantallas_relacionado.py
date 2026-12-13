"""Desde un archivo: su historial (R5) y lo que tiene que ver con él (R3), RQF-24 y RQF-27."""

from collections.abc import Sequence
from uuid import UUID

from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado
from rag.dominio.busqueda import fecha_corta
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.formato import esc, negrita
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.organizacion import clave
from rag.dominio.persona import Persona
from rag.dominio.relacionado import Grupo, cambios, relacionados
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo

MOSTRADOS = 8  # botones; el resto va en el paquete


class PantallasDeRelacionado:
    def __init__(
        self, catalogo: Catalogo, canal: Canal, paquete: PantallasDePaquete | None = None
    ) -> None:
        self._catalogo = catalogo
        self._canal = canal
        self._paquete = paquete

    async def botones(self, persona: Persona, archivo_id: UUID) -> Filas:
        """Solo los que llevan a algo: sin versiones ni temas compartidos no se ofrece."""
        fila = []
        if await self._catalogo.versiones(persona, archivo_id):
            fila.append(Boton("🕘 Historial", f"arc:his:{archivo_id.hex}"))
        if await self._grupos(persona, archivo_id):
            fila.append(Boton("🔗 Relacionado", f"arc:rel:{archivo_id.hex}"))
        return (tuple(fila),) if fila else ()

    async def historial(self, persona: Persona, mensaje: Mensaje, guardado: Guardado) -> None:
        otras = set(await self._catalogo.versiones(persona, guardado.archivo_id))
        cadena = sorted(
            (
                g
                for g in await self._catalogo.listar(persona)
                if g.archivo_id in otras | {guardado.archivo_id}
            ),
            key=lambda g: g.fecha,
            reverse=True,
        )
        lineas = [negrita(f"🕘 Historial de {guardado.visible[:40]}"), ""]
        for version in cadena:
            estado = "versión anterior" if version.anterior else "la vigente"
            lineas.append(f"• {esc(version.visible)} · {fecha_corta(version.fecha)} · {estado}")
        dichas = await self._dichas(persona, [g.archivo_id for g in cadena])
        if distintos := cambios(dichas):
            lineas += ["", "Lo que cambió:", *(f"• {esc(c)}" for c in distintos)]
        filas = [_ver(g) for g in cadena[:MOSTRADOS]]
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def relacionado(self, persona: Persona, mensaje: Mensaje, guardado: Guardado) -> None:
        grupos = await self._grupos(persona, guardado.archivo_id)
        if not grupos:
            await self._decir(mensaje, "🔗 Todavía no hay nada relacionado con este archivo.")
            return
        lineas = [negrita(f"🔗 Relacionado con {guardado.visible[:40]}")]
        for grupo in grupos:
            lineas += ["", f"{esc(grupo.titulo)}:"]
            lineas += [f"• {esc(g.visible)} · {fecha_corta(g.fecha)}" for g in grupo.archivos]
        juntos = [g for grupo in grupos for g in grupo.archivos]
        filas = [_ver(g) for g in juntos[:MOSTRADOS]]
        if self._paquete:
            ids = [guardado.archivo_id, *(g.archivo_id for g in juntos)]
            filas.append((self._paquete.ofrecer(persona, ids),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _grupos(self, persona: Persona, archivo_id: UUID) -> list[Grupo]:
        guardados = await self._catalogo.listar(persona)
        versiones = await self._catalogo.versiones(persona, archivo_id)
        temas = await self._catalogo.temas(persona)
        nombres = await self._catalogo.nombres_de_temas(persona)
        # Quien envía no es un tema: su nombre juntaría todo lo que esa persona guardó.
        autores = {clave(g.quien) for g in guardados}
        utiles = {t: n for t, n in nombres.items() if clave(n) not in autores}
        return relacionados(archivo_id, guardados, versiones, temas, utiles)

    async def _dichas(self, persona: Persona, archivos: Sequence[UUID]) -> list[Afirmacion]:
        """En el orden de `archivos` al revés: de la versión más vieja a la más nueva."""
        orden = {a: n for n, a in enumerate(reversed(archivos))}
        dichas = await self._catalogo.afirmaciones(persona)
        return sorted(
            (a for a in dichas if a.archivo_id in orden), key=lambda a: orden[a.archivo_id]
        )

    async def _decir(self, mensaje: Mensaje, texto: str, filas: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, filas)


def _ver(guardado: Guardado) -> tuple[Boton, ...]:
    return (Boton(f"📄 {guardado.visible[:32]}", f"ver:{guardado.archivo_id.hex}"),)
