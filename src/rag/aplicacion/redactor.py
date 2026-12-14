"""Arma el documento que pide un chat conectado, con las fotos pegadas (ADR-048).

El chat no puede descargar los originales: lo hace el sistema, que solo usa lo que ese chat ya puede
leer. El documento se entrega en el chat, con un enlace de media hora; al bot, solo si ella lo pide.
"""

import asyncio
import secrets
import tempfile
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from rag.aplicacion.acceso_externo import AccesoExterno
from rag.aplicacion.lectura_externa import Lectura
from rag.dominio.busqueda import llano
from rag.dominio.documento import Documento, leer_documento
from rag.dominio.persona import Persona
from rag.puertos.acceso_externo import Secreto
from rag.puertos.informes import Documentos
from rag.puertos.reloj import Reloj

VIDA_DEL_DOCUMENTO = timedelta(minutes=30)
EN_MEMORIA = 5  # los enlaces viven en el proceso; el documento además queda en el bot

Conversacion = Callable[[UUID], Awaitable[str | None]]
EnviarArchivo = Callable[[str, Path, str, str], Awaitable[object]]


def nombre_de_archivo(titulo: str, formato: str) -> str:
    letras = "".join(c if c.isalnum() else " " for c in llano(titulo))
    base = "-".join(letras.split())[:60] or "informe"
    return f"{base}.{'docx' if formato == 'word' else 'pdf'}"


class Redactor:
    def __init__(
        self,
        lectura: Lectura,
        acceso: AccesoExterno,
        documentos: Documentos,
        conversacion: Conversacion,
        enviar: EnviarArchivo,
        reloj: Reloj,
        base: str,
    ) -> None:
        self._lectura = lectura
        self._acceso = acceso
        self._documentos = documentos
        self._conversacion = conversacion
        self._enviar = enviar
        self._reloj = reloj
        self._base = base
        self._hechos: OrderedDict[str, tuple[bytes, str, str, datetime]] = OrderedDict()

    async def crear(self, secreto: Secreto, datos: dict[str, object]) -> str:
        """Levanta ValueError o NoEncontrado; devuelve lo que se le dice al chat."""
        documento = leer_documento(datos)
        persona = secreto.persona
        fuentes = [await self._lectura.fuente(persona, f) for f in documento.fuentes]
        nombre = nombre_de_archivo(documento.titulo, documento.formato)
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = Path(temporal)
            imagenes, faltan = await self._imagenes(persona, documento, carpeta)
            destino = carpeta / nombre
            await asyncio.to_thread(self._documentos.libre, documento, fuentes, imagenes, destino)
            contenido = await asyncio.to_thread(destino.read_bytes)
            chat = None
            if documento.al_bot:
                chat = await self._conversacion(persona.usuario_id)
            if chat:
                pie = f"🤖 «{documento.titulo[:200]}», armado desde tu chat de IA."
                await self._enviar(chat, destino, nombre, pie)
        ficha = secrets.token_urlsafe(32)
        vence = self._reloj.ahora() + VIDA_DEL_DOCUMENTO
        self._hechos[ficha] = (contenido, nombre, secreto.datos["clave"], vence)
        while len(self._hechos) > EN_MEMORIA:
            self._hechos.popitem(last=False)
        dicho = [
            f"Listo: «{nombre}». Dale a la persona este enlace para descargarlo (vale 30 minutos): "
            f"{self._base}/documento/{ficha}"
        ]
        if documento.al_bot:
            dicho.append("También le llegó a su bot." if chat else "No pude enviarlo a su bot.")
        if faltan:
            dicho.append(f"No pude poner estas imágenes: {', '.join(faltan)}. Díselo.")
        return "\n".join(dicho)

    async def _imagenes(
        self, persona: Persona, documento: Documento, carpeta: Path
    ) -> tuple[dict[int, Path], list[str]]:
        """Las imágenes por posición de su bloque, y las que no se pudieron."""
        hechas: dict[int, Path] = {}
        faltan: list[str] = []
        for posicion, bloque in enumerate(documento.bloques):
            if bloque.tipo != "imagen":
                continue
            fuente = await self._lectura.fuente(persona, bloque.archivo)  # lo sensible, no
            original, destino = carpeta / f"{posicion}.original", carpeta / f"{posicion}.jpg"
            if await self._lectura.traer(persona, fuente.archivo_id, original) and (
                await asyncio.to_thread(self._documentos.imagen, original, bloque.dentro, destino)
            ):
                hechas[posicion] = destino
            else:
                faltan.append(bloque.dentro or fuente.nombre)
        return hechas, faltan

    async def abrir(self, ficha: str) -> tuple[bytes, str] | None:
        hecho = self._hechos.get(ficha)
        if hecho is None:
            return None
        contenido, nombre, clave, vence = hecho
        if self._reloj.ahora() > vence or not await self._acceso.vigente(clave):
            return None
        return contenido, nombre
