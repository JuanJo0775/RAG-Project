"""Indexar lo analizado y encontrar por significado (RQF-25, RQF-48).

Lo de un espacio sensible no se vectoriza ni se consulta fuera (DS-10).
"""

import logging
from datetime import datetime, timedelta
from uuid import UUID

from rag.dominio.persona import Persona
from rag.dominio.significado import cercanos, fragmentos
from rag.puertos.ia import ErrorDeIA
from rag.puertos.reloj import Reloj
from rag.puertos.significado import IndiceDeSignificado, Vectorizador

registro = logging.getLogger(__name__)

ESPERA = timedelta(minutes=15)


class Significado:
    def __init__(
        self,
        indice: IndiceDeSignificado,
        ia: Vectorizador,
        reloj: Reloj,
        consultas: Vectorizador | None = None,
    ) -> None:
        self._indice = indice
        self._ia = ia
        self._consultas = consultas or ia  # las preguntas de la persona no esperan al tope
        self._reloj = reloj
        self._hasta: datetime | None = None  # sin cupo: cuándo volver

    async def procesar_pendientes(self) -> None:
        self._hasta = None
        if not await self._indice.disponible():
            return
        while pendiente := await self._indice.siguiente():
            try:
                trozos = fragmentos(pendiente.nombre, pendiente.resumen, pendiente.texto)
                vectores = await self._ia.vectorizar_varios(trozos, "documento")
            except ErrorDeIA as error:
                registro.warning("significado_fallido", extra={"motivo": str(error)})
                if error.temporal:
                    self._hasta = self._reloj.ahora() + ESPERA
                    return
                await self._indice.fallar(pendiente.espacio_id, pendiente.archivo_id)
                continue
            await self._indice.guardar(pendiente.espacio_id, pendiente.archivo_id, vectores)

    async def proxima(self) -> datetime | None:
        return self._hasta

    async def parecidos(self, persona: Persona, texto: str) -> list[UUID]:
        """Vacío si no se puede: la búsqueda sigue por palabras."""
        if not await self._indice.disponible():
            return []
        if not await self._indice.permitido(persona.espacio_id):  # DS-10
            return []
        try:
            vector = await self._consultas.vectorizar(texto[:300], "consulta")
        except ErrorDeIA:
            return []
        return cercanos(await self._indice.parecidos(persona, vector))
