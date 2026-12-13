"""Lo encontrado, junto en un ZIP con su índice (RQF-28, C03 §8)."""

import logging
import tempfile
import zipfile
from collections import OrderedDict
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid7

from rag.aplicacion.almacen import NoRecuperable
from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado
from rag.dominio.busqueda import HORA_LOCAL
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Mensaje
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo

registro = logging.getLogger(__name__)

# El canal admite 50 MB por archivo; se deja margen para el propio ZIP.
TOPE_POR_ENVIO = 45 * 1024 * 1024
RECORDADOS = 200


class Originales(Protocol):
    async def recuperar(self, espacio_id: UUID, archivo_id: UUID, destino: Path) -> None: ...


def _seguro(nombre: str) -> str:
    """Un nombre de archivo sin carpetas ni caracteres de control."""
    limpio = "".join(c for c in nombre.replace("\\", "/") if c.isprintable())
    return limpio.rsplit("/", 1)[-1].lstrip(".")[-120:] or "archivo"


class PantallasDePaquete:
    def __init__(
        self,
        catalogo: Catalogo,
        originales: Originales,
        canal: Canal,
        tope: int = TOPE_POR_ENVIO,
    ) -> None:
        self._catalogo = catalogo
        self._originales = originales
        self._canal = canal
        self._tope = tope
        # ponytail: en memoria (un solo proceso, ADR-009); tras reiniciar se vuelve a buscar.
        self._ofrecidos: OrderedDict[str, tuple[UUID, UUID, tuple[UUID, ...]]] = OrderedDict()

    def ofrecer(self, persona: Persona, archivos: Sequence[UUID]) -> Boton:
        marca = uuid7().hex
        self._ofrecidos[marca] = persona.usuario_id, persona.espacio_id, tuple(archivos)
        while len(self._ofrecidos) > RECORDADOS:
            self._ofrecidos.popitem(last=False)
        return Boton(f"📦 Enviar los {len(archivos)} en ZIP", f"zip:{marca}")

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion != "zip":
            return False
        ofrecido = self._ofrecidos.get(resto)
        if ofrecido is None or ofrecido[:2] != (persona.usuario_id, persona.espacio_id):
            await responder(self._canal, mensaje, "Ese paquete ya no está: vuelve a buscar.")
            return True
        await self.entregar(persona, mensaje, ofrecido[2])
        return True

    async def entregar(self, persona: Persona, mensaje: Mensaje, ids: Sequence[UUID]) -> None:
        pedidos = set(ids)
        # Se vuelve a listar: solo sale lo que sigue en su espacio.
        guardados = [g for g in await self._catalogo.listar(persona) if g.archivo_id in pedidos]
        await self._entregar(persona, mensaje, guardados)

    async def _entregar(
        self, persona: Persona, mensaje: Mensaje, guardados: Sequence[Guardado]
    ) -> None:
        await self._canal.escribiendo(mensaje.conversacion)
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = Path(temporal)
            partes: list[list[tuple[str, Path]]] = [[]]
            perdidos, peso = [], 0
            for numero, guardado in enumerate(guardados, 1):
                nombre = f"{numero:02d} - {_seguro(guardado.nombre)}"
                destino = carpeta / str(numero)
                detalle = await self._catalogo.detalle(persona, guardado.archivo_id)
                if detalle and detalle.descartado:  # del audio queda el texto (AC-12)
                    nombre += ".txt"
                    destino.write_text(detalle.texto, encoding="utf-8")
                else:
                    try:
                        await self._originales.recuperar(
                            persona.espacio_id, guardado.archivo_id, destino
                        )
                    except NoRecuperable:
                        registro.warning("no_recuperable", exc_info=True)
                        perdidos.append(guardado.nombre)
                        continue
                if partes[-1] and peso + destino.stat().st_size > self._tope:
                    partes.append([])
                    peso = 0
                partes[-1].append((nombre, destino))
                peso += destino.stat().st_size
            await self._enviar(mensaje, carpeta, [p for p in partes if p], guardados)
        if perdidos:
            faltan = esc(", ".join(perdidos))
            await self._canal.enviar(mensaje.conversacion, f"⚠️ No pude recuperar: {faltan}")

    async def _enviar(
        self,
        mensaje: Mensaje,
        carpeta: Path,
        partes: list[list[tuple[str, Path]]],
        guardados: Sequence[Guardado],
    ) -> None:
        for numero, parte in enumerate(partes, 1):
            sufijo = f"_{numero}" if len(partes) > 1 else ""
            nombre = f"encontrados{sufijo}.zip"
            ruta = carpeta / nombre
            incluidos = {n for n, _ in parte}
            indice = "\n".join(
                f"{n:02d} - {_seguro(g.nombre)} · {g.visible} · "
                f"{g.fecha.astimezone(HORA_LOCAL):%Y-%m-%d} · {g.quien}"
                for n, g in enumerate(guardados, 1)
                if any(i.startswith(f"{n:02d} - ") for i in incluidos)
            )
            with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as comprimido:
                comprimido.writestr("indice.txt", indice)
                for dentro, origen in parte:
                    comprimido.write(origen, dentro)
            pie = f"📦 {len(parte)} archivos" + (f" · parte {numero}" if sufijo else "")
            await self._canal.enviar_archivo(mensaje.conversacion, ruta, nombre, pie)
