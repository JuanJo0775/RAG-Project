"""Gemini por HTTP (ADR-011). La clave va en la cabecera, nunca en la dirección."""

import asyncio
import base64
import json
from collections.abc import AsyncIterator, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any

import httpx

from rag.puertos.ia import ErrorDeIA, Respuesta, Subido

API = "https://generativelanguage.googleapis.com/v1beta"
BASE = f"{API}/models"
SUBIDA = "https://generativelanguage.googleapis.com/upload/v1beta/files"
CONSULTAS_DE_ESTADO = 120  # cuántas veces se mira si lo subido ya se puede leer
ESPERA_S = 180.0
LOTE_DE_VECTORES = 100  # lo que admite una llamada
MODELO_DE_VECTORES = "gemini-embedding-001"
DIMENSIONES = 768  # las de la columna (migración 0015)
_TAREAS = {"documento": "RETRIEVAL_DOCUMENT", "consulta": "RETRIEVAL_QUERY"}
# Una clave mal puesta o sin cupo se arregla sin perder el trabajo pendiente.
TEMPORALES = {401, 403, 404, 408, 409, 429}


class IAGemini:
    def __init__(
        self,
        clave: str,
        cliente: httpx.AsyncClient | None = None,
        espera_de_estado_s: float = 5,
    ) -> None:
        self._espera = espera_de_estado_s
        self._clave = clave
        self._cliente = cliente or httpx.AsyncClient(timeout=ESPERA_S)

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes | Subido = b"", mime: str = ""
    ) -> Respuesta:
        partes: list[dict[str, object]] = [{"text": instruccion}]
        if isinstance(datos, Subido):
            partes.append({"file_data": {"mime_type": mime, "file_uri": datos.uri}})
        elif datos:
            codificado = await asyncio.to_thread(lambda: base64.b64encode(datos).decode())
            partes.append({"inline_data": {"mime_type": mime, "data": codificado}})
        cuerpo: dict[str, object] = {
            "contents": [{"parts": partes}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
        }
        return _leer(await self._pedir(f"{modelo}:generateContent", cuerpo))

    async def subir(self, ruta: Path, mime: str) -> Subido:
        """Para lo que no cabe en el pedido: se sube por partes y se espera a que esté listo."""
        tamano = ruta.stat().st_size
        cabeceras = {
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(tamano),
            "X-Goog-Upload-Header-Content-Type": mime,
        }
        try:
            inicio = await self._llamar(
                "POST", SUBIDA, headers=cabeceras, json={"file": {"display_name": "rag"}}
            )
            envio = {
                "Content-Length": str(tamano),
                "X-Goog-Upload-Offset": "0",
                "X-Goog-Upload-Command": "upload, finalize",
            }
            destino = inicio.headers["x-goog-upload-url"]
            fin = await self._llamar("POST", destino, headers=envio, content=_trozos(ruta))
            ficha = fin.json()["file"]
            for _ in range(CONSULTAS_DE_ESTADO):
                if ficha["state"] != "PROCESSING":
                    break
                await asyncio.sleep(self._espera)
                ficha = (await self._llamar("GET", f"{API}/{ficha['name']}")).json()
            subido = Subido(str(ficha["name"]), str(ficha["uri"]))
            estado = ficha["state"]
        except LookupError, TypeError, ValueError:
            raise ErrorDeIA("subida sin respuesta", temporal=False) from None
        if estado != "ACTIVE":
            with suppress(ErrorDeIA):
                await self.olvidar(subido)
            raise ErrorDeIA("el archivo subido no quedó listo", temporal=estado == "PROCESSING")
        return subido

    async def olvidar(self, subido: Subido) -> None:
        await self._llamar("DELETE", f"{API}/{subido.nombre}")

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
        return await self._llamar("POST", f"{BASE}/{ruta}", json=cuerpo)

    async def _llamar(
        self, metodo: str, url: str, headers: dict[str, str] | None = None, **datos: Any
    ) -> httpx.Response:
        try:
            respuesta = await self._cliente.request(
                metodo,
                url,
                headers={"x-goog-api-key": self._clave, **(headers or {})},
                timeout=ESPERA_S,
                **datos,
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


async def _trozos(ruta: Path) -> AsyncIterator[bytes]:
    archivo = await asyncio.to_thread(ruta.open, "rb")
    try:
        while trozo := await asyncio.to_thread(archivo.read, 1024 * 1024):
            yield trozo
    finally:
        archivo.close()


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
