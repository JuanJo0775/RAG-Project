"""Encargar un informe desde el chat (RQF-31)."""

from collections.abc import Awaitable, Callable
from uuid import UUID

from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado
from rag.dominio.formato import esc
from rag.dominio.informe import MAXIMO_DE_FUENTES, pide_informe
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal
from rag.puertos.informes import RepositorioDeInformes

EJEMPLO = "«informe de julio» o «informe del taller de lectura»"
Hallar = Callable[[Persona, str], Awaitable[list[Guardado]]]


class PantallasDeInformes:
    def __init__(
        self,
        repositorio: RepositorioDeInformes,
        hallar: Hallar,
        paquete: PantallasDePaquete,
        canal: Canal,
        despertar: Callable[[], None] | None = None,
    ) -> None:
        self._repo = repositorio
        self._hallar = hallar
        self._paquete = paquete
        self._canal = canal
        self._despertar = despertar

    async def pedir(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """Falso si no es un encargo: entonces es una consulta."""
        tema = pide_informe(escrito)
        if tema is None:
            return False
        if not tema:
            await responder(self._canal, mensaje, f"¿De qué? Por ejemplo {EJEMPLO}.")
            return True
        hallados = await self._hallar(persona, tema)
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
            await responder(self._canal, mensaje, texto)
            if self._despertar:
                self._despertar()
        return True

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion != "inf":
            return False
        try:
            resultado = UUID(hex=resto)
        except ValueError:
            return True
        ids = await self._repo.citados(persona, resultado)
        if ids:
            await self._paquete.entregar(persona, mensaje, ids)
        return True
