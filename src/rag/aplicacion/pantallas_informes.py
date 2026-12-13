"""Encargar un informe desde el chat (RQF-31)."""

import tempfile
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from uuid import UUID

from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.pantallas_preguntas import legible
from rag.aplicacion.plantillas import Plantillas, es_plantilla
from rag.aplicacion.presupuesto import Presupuesto
from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado, categoria
from rag.dominio.formato import esc
from rag.dominio.informe import (
    MAXIMO_DE_FUENTES,
    pide_informe,
    pide_plantilla,
    pide_tabla,
)
from rag.dominio.mensaje import Mensaje
from rag.dominio.organizacion import fecha_legible
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo
from rag.puertos.informes import Documentos, Hoja, RepositorioDeInformes

EJEMPLO = "«informe de julio» o «informe del taller de lectura»"
Hallar = Callable[[Persona, str], Awaitable[list[Guardado]]]


class PantallasDeInformes:
    def __init__(
        self,
        repositorio: RepositorioDeInformes,
        hallar: Hallar,
        paquete: PantallasDePaquete,
        canal: Canal,
        catalogo: Catalogo,
        documentos: Documentos,
        despertar: Callable[[], None] | None = None,
        plantillas: Plantillas | None = None,
        presupuesto: Presupuesto | None = None,
    ) -> None:
        self._repo = repositorio
        self._hallar = hallar
        self._paquete = paquete
        self._canal = canal
        self._catalogo = catalogo
        self._documentos = documentos
        self._despertar = despertar
        self._plantillas = plantillas
        self._presupuesto = presupuesto

    async def pedir(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """Falso si no es un encargo: entonces es una consulta."""
        de_tabla = pide_tabla(escrito)
        if de_tabla is not None:
            await self._tabla(persona, mensaje, de_tabla)
            return True
        plantilla, sin_plantilla = pide_plantilla(escrito)
        tema = pide_informe(sin_plantilla)
        if tema is None:
            return False
        if plantilla and await self._falta(persona, mensaje, plantilla):
            return True
        if not tema:
            await responder(self._canal, mensaje, f"¿De qué? Por ejemplo {EJEMPLO}.")
            return True
        # Una plantilla dice cómo escribir, no es una fuente.
        hallados = [g for g in await self._hallar(persona, tema) if not es_plantilla(g)]
        if not hallados:
            texto = f"No encontré nada de «{esc(tema[:40])}» para el informe."
            await responder(self._canal, mensaje, texto)
        elif len(hallados) > MAXIMO_DE_FUENTES:
            texto = f"Son {len(hallados)} archivos, demasiados. Añade una fecha o un tema."
            await responder(self._canal, mensaje, texto)
        elif not await self._repo.permitido(persona.espacio_id):  # DS-10
            boton = self._paquete.ofrecer(persona, [g.archivo_id for g in hallados])
            texto = "En un espacio sensible no redacto con IA. Sí puedo juntarte los originales."
            await responder(self._canal, mensaje, texto, ((boton,),))
        else:
            ids = [g.archivo_id for g in hallados]
            await self._repo.encargar(persona, mensaje.conversacion, escrito[:200], ids)
            cuantos = f"{len(ids)} archivo{'' if len(ids) == 1 else 's'}"
            texto = f"📝 Preparo el informe con {cuantos}. Te lo envío en un momento."
            if await self._repo.frenada(persona.espacio_id):
                texto = (
                    f"📝 Encargado con {cuantos}, pero este espacio ya gastó su parte de IA "
                    "del mes: lo haré cuando haya. Si lo quieres ya, pide «… para mi IA»."
                )
            if self._presupuesto and await self._presupuesto.agotado():
                texto = (
                    f"📝 Encargado con {cuantos}, pero el tope de IA de este mes está agotado: "
                    "lo haré el mes que viene. Si lo quieres ya, pide «… para mi IA»."
                )
            await responder(self._canal, mensaje, texto)
            if self._despertar:
                self._despertar()
        return True

    async def _falta(self, persona: Persona, mensaje: Mensaje, plantilla: str) -> bool:
        """Avisa si no existe la plantilla nombrada, y dice cuáles hay."""
        if not self._plantillas or await self._plantillas.hallar(persona, plantilla):
            return False
        hay = ", ".join(await self._plantillas.nombres(persona))
        texto = f"No tengo la plantilla «{esc(plantilla[:40])}». Hay: {esc(hay)}."
        await responder(self._canal, mensaje, texto)
        return True

    async def _tabla(self, persona: Persona, mensaje: Mensaje, tema: str) -> None:
        """Sin IA: lo hallado y los datos que afirma (C06 §2)."""
        hallados = await self._hallar(persona, tema) if tema else []
        if not hallados:
            texto = f"¿De qué la hago? Por ejemplo «hazme la tabla de julio». {esc(tema[:40])}"
            if tema:
                texto = f"No encontré nada de «{esc(tema[:40])}» para la tabla."
            await responder(self._canal, mensaje, texto.strip())
            return
        temas = await self._catalogo.temas(persona)
        nombres = await self._catalogo.nombres_de_temas(persona)
        archivos = [
            (
                fecha_legible(g.acontecio, g.precision) if g.acontecio else "",
                g.visible,
                categoria(g.tipo, g.nombre),
                ", ".join(sorted(nombres.get(t, "") for t in temas.get(g.archivo_id, ()))),
                g.quien,
                g.nombre,
            )
            for g in hallados
        ]
        ids = {g.archivo_id for g in hallados}
        datos = [
            (a.asunto, a.atributo, legible(a.valor), a.vigencia.replace("_", " "), a.titulo)
            for a in await self._catalogo.afirmaciones(persona)
            if a.archivo_id in ids
        ]
        hojas: list[Hoja] = [
            (
                "Archivos",
                ("Fecha", "Título", "Tipo", "Temas", "Enviado por", "Archivo"),
                archivos,
            ),
            ("Datos", ("Asunto", "Qué es", "Valor", "Vigencia", "Según"), datos),
        ]
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "tabla.xlsx"
            self._documentos.excel(hojas, destino)
            pie = f"📊 {len(archivos)} archivos y {len(datos)} datos."
            await self._canal.enviar_archivo(mensaje.conversacion, destino, "tabla.xlsx", pie)

    async def _avisar_cambios(
        self, persona: Persona, mensaje: Mensaje, ids: Sequence[UUID]
    ) -> None:
        """El informe no cambia, pero se dice si sus fuentes ya no son lo último (RQF-36)."""
        citados = set(ids)
        cambiadas = {
            g.archivo_id
            for g in await self._catalogo.listar(persona)
            if g.anterior and g.archivo_id in citados
        }
        cambiadas |= {
            a.archivo_id
            for a in await self._catalogo.afirmaciones(persona)
            if a.vigencia == "sustituida" and a.archivo_id in citados
        }
        if cambiadas:
            texto = (
                f"⚠️ Desde ese informe cambiaron {len(cambiadas)} de sus fuentes. Pídelo de nuevo."
            )
            await self._canal.enviar(mensaje.conversacion, texto)

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion != "inf":
            return False
        try:
            resultado = UUID(hex=resto)
        except ValueError:
            return True
        ids = await self._repo.citados(persona, resultado)
        if ids:
            await self._avisar_cambios(persona, mensaje, ids)
            await self._paquete.entregar(persona, mensaje, ids)
        return True
