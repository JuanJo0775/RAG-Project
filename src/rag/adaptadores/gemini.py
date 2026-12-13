"""Gemini por HTTP (ADR-011). La clave va en la cabecera, nunca en la dirección."""

import asyncio
import base64
import json
from collections.abc import Sequence
from typing import Any

import httpx

from rag.puertos.ia import ErrorDeIA, Respuesta

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
ESPERA_S = 180.0
LOTE_DE_VECTORES = 100  # lo que admite una llamada
MODELO_DE_VECTORES = "gemini-embedding-001"
DIMENSIONES = 768  # las de la columna (migración 0015)
_TAREAS = {"documento": "RETRIEVAL_DOCUMENT", "consulta": "RETRIEVAL_QUERY"}
# Una clave mal puesta o sin cupo se arregla sin perder el trabajo pendiente.
TEMPORALES = {401, 403, 404, 408, 409, 429}


class IAGemini:
    def __init__(self, clave: str, cliente: httpx.AsyncClient | None = None) -> None:
        self._clave = clave
        self._cliente = cliente or httpx.AsyncClient(timeout=ESPERA_S)

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes = b"", mime: str = ""
    ) -> Respuesta:
        partes: list[dict[str, object]] = [{"text": instruccion}]
        if datos:
            codificado = await asyncio.to_thread(lambda: base64.b64encode(datos).decode())
            partes.append({"inline_data": {"mime_type": mime, "data": codificado}})
        cuerpo: dict[str, object] = {
            "contents": [{"parts": partes}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
        }
        return _leer(await self._pedir(f"{modelo}:generateContent", cuerpo))

    async def vectorizar(self, texto: str, tarea: str) -> list[float]:
        cuerpo = _pedido_de_vector(texto, tarea)
        respuesta = await self._pedir(f"{MODELO_DE_VECTORES}:embedContent", cuerpo)
        try:
            return _vector(respuesta.json()["embedding"])
        except LookupError, TypeError, ValueError:
            raise ErrorDeIA("sin vector", temporal=False) from None

    async def vectorizar_varios(self, textos: Sequence[str], tarea: str) -> list[list[float]]:
        vectores: list[list[float]] = []
        for desde in range(0, len(textos), LOTE_DE_VECTORES):
            lote = textos[desde : desde + LOTE_DE_VECTORES]
            modelo = {"model": f"models/{MODELO_DE_VECTORES}"}
            cuerpo: dict[str, object] = {
                "requests": [modelo | _pedido_de_vector(t, tarea) for t in lote]
            }
            respuesta = await self._pedir(f"{MODELO_DE_VECTORES}:batchEmbedContents", cuerpo)
            try:
                dados = [_vector(e) for e in respuesta.json()["embeddings"]]
            except LookupError, TypeError, ValueError:
                raise ErrorDeIA("sin vectores", temporal=False) from None
            if len(dados) != len(lote):
                raise ErrorDeIA("faltan vectores", temporal=False)
            vectores += dados
        return vectores

    async def _pedir(self, ruta: str, cuerpo: dict[str, object]) -> httpx.Response:
        try:
            respuesta = await self._cliente.post(
                f"{BASE}/{ruta}",
                headers={"x-goog-api-key": self._clave},
                json=cuerpo,
                timeout=ESPERA_S,
            )
        except httpx.HTTPError as error:
            raise ErrorDeIA(type(error).__name__, temporal=True) from None
        codigo = respuesta.status_code
        if codigo != 200:
            temporal = codigo >= 500 or codigo in TEMPORALES
            raise ErrorDeIA(f"respuesta {codigo}", temporal)
        return respuesta

    async def cerrar(self) -> None:
        await self._cliente.aclose()


def _leer(respuesta: httpx.Response) -> Respuesta:
    try:
        cuerpo = respuesta.json()
        candidato = cuerpo["candidates"][0]
        texto = "".join(p.get("text", "") for p in candidato["content"]["parts"])
    except LookupError, TypeError, ValueError:
        raise ErrorDeIA("sin respuesta", temporal=False) from None
    fichas = int(cuerpo.get("usageMetadata", {}).get("totalTokenCount", 0))
    try:
        datos = json.loads(texto)
    except ValueError:
        return Respuesta({}, False, fichas)
    if not isinstance(datos, dict):
        return Respuesta({}, False, fichas)
    return Respuesta(datos, candidato.get("finishReason") == "STOP", fichas)


def _pedido_de_vector(texto: str, tarea: str) -> dict[str, object]:
    return {
        "content": {"parts": [{"text": texto}]},
        "taskType": _TAREAS[tarea],
        "outputDimensionality": DIMENSIONES,
    }


def _vector(dado: Any) -> list[float]:
    vector = [float(x) for x in dado["values"]]
    if len(vector) != DIMENSIONES:
        raise ErrorDeIA("vector de otro tamaño", temporal=False)
    return vector
