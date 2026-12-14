"""Tope mensual de IA: se anota cada llamada y, agotado, lo de fondo espera (DO-07).

Recibir y conservar no usan IA, así que siguen igual (RNF-44). Las consultas de la persona
siguen con el modelo ligero; el análisis, la organización, el índice y los informes quedan
en cola hasta el mes siguiente.
"""

import logging
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Protocol

from rag.dominio.gasto import microdolares, umbral
from rag.puertos.gasto import RegistroDeGasto
from rag.puertos.ia import ErrorDeIA, IAConArchivos, Respuesta, Subido
from rag.puertos.reloj import Reloj
from rag.puertos.significado import Vectorizador

registro = logging.getLogger(__name__)

MODELO_DE_VECTORES = "gemini-embedding"  # se cuenta al precio alto: unas 4 letras por ficha
Avisar = Callable[[str], Awaitable[None]]


class Presupuesto:
    def __init__(
        self, gasto: RegistroDeGasto, reloj: Reloj, tope_usd: float, avisar: Avisar
    ) -> None:
        self._gasto = gasto
        self._reloj = reloj
        self._tope = round(tope_usd * 10**6)
        self._avisar = avisar

    def _mes(self) -> str:
        return f"{self._reloj.ahora():%Y-%m}"

    async def agotado(self) -> bool:
        return await self._gasto.total(self._mes()) >= self._tope

    async def anotar(self, modelo: str, fichas: int) -> None:
        total = await self._gasto.sumar(self._mes(), microdolares(modelo, fichas))
        alcanzado = umbral(total, self._tope)
        if not alcanzado or not await self._gasto.estrenar_aviso(self._mes(), alcanzado):
            return
        texto = f"💸 La IA lleva el {alcanzado}% del tope de este mes ({await self.resumen()})."
        if alcanzado == 100:
            texto += (
                "\nSigo recibiendo y guardando todo; leer, ordenar e informar esperan al mes "
                "que viene o a que subas RAG_IA_TOPE_USD."
            )
        try:
            await self._avisar(texto)
        except Exception:  # un aviso que no sale no puede tumbar lo que se estaba haciendo
            registro.warning("aviso_de_gasto_fallido", exc_info=True)

    async def resumen(self) -> str:
        gastado = await self._gasto.total(self._mes()) / 10**6
        return f"USD {gastado:.2f} de {self._tope / 10**6:.2f}, estimado".replace(".", ",")


class _Modelos(IAConArchivos, Vectorizador, Protocol):
    pass


class IAContada:
    """La misma IA, anotando lo que gasta; si `detiene`, al tope ya no llama."""

    def __init__(self, ia: _Modelos, presupuesto: Presupuesto, detiene: bool) -> None:
        self._ia = ia
        self._presupuesto = presupuesto
        self._detiene = detiene

    async def _permiso(self) -> None:
        if self._detiene and await self._presupuesto.agotado():
            raise ErrorDeIA("tope de gasto", temporal=True)

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes | Subido = b"", mime: str = ""
    ) -> Respuesta:
        await self._permiso()
        respuesta = await self._ia.generar(instruccion, modelo, datos, mime)
        await self._presupuesto.anotar(modelo, respuesta.fichas)
        return respuesta

    async def subir(self, ruta: Path, mime: str) -> Subido:
        await self._permiso()  # lo que cuesta se anota al leerlo
        return await self._ia.subir(ruta, mime)

    async def olvidar(self, subido: Subido) -> None:
        await self._ia.olvidar(subido)

    async def vectorizar(self, texto: str, tarea: str) -> list[float]:
        await self._permiso()
        vector = await self._ia.vectorizar(texto, tarea)
        await self._presupuesto.anotar(MODELO_DE_VECTORES, len(texto) // 4 + 1)
        return vector

    async def vectorizar_varios(self, textos: Sequence[str], tarea: str) -> list[list[float]]:
        await self._permiso()
        vectores = await self._ia.vectorizar_varios(textos, tarea)
        await self._presupuesto.anotar(MODELO_DE_VECTORES, sum(map(len, textos)) // 4 + 1)
        return vectores
