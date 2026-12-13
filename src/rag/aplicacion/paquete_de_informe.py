"""El paquete de un informe: documento, evidencias, fuentes e índice (C06 §7)."""

import csv
import hashlib
import io
import logging
import zipfile
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

from rag.aplicacion.almacen import NoRecuperable
from rag.aplicacion.pantallas_paquete import TOPE_POR_ENVIO, Originales, seguro
from rag.dominio.archivo import categoria
from rag.dominio.informe import Fuente

registro = logging.getLogger(__name__)


async def empaquetar(
    originales: Originales,
    espacio_id: UUID,
    fuentes: Sequence[Fuente],
    documentos: Sequence[tuple[str, Path]],
    destino: Path,
) -> list[str] | None:
    """Los nombres que no se pudieron incluir; None si no cabe en un envío."""
    indice = io.StringIO()
    tabla = csv.writer(indice)
    tabla.writerow(["nombre", "identificador", "huella", "fecha", "titulo", "citado_como"])
    faltan: list[str] = []
    usados: set[str] = set()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as comprimido:
        for nombre, ruta in documentos:
            comprimido.write(ruta, nombre)
        for numero, fuente in enumerate(fuentes, 1):
            original = destino.parent / f"original-{numero}"
            try:
                await originales.recuperar(espacio_id, fuente.archivo_id, original)
            except NoRecuperable:
                registro.warning("no_recuperable", exc_info=True)
                faltan.append(fuente.nombre)
                continue
            es_foto = categoria("documento", fuente.nombre) == "foto"
            carpeta = "evidencias" if es_foto else "fuentes"
            fecha = f"{fuente.fecha.isoformat()}_" if fuente.fecha else ""
            suyo = seguro(fuente.nombre).replace(";", ",")  # va también en el índice
            dentro = f"{carpeta}/{fecha}{suyo}"
            if dentro in usados:
                dentro = f"{carpeta}/{numero}_{fecha}{suyo}"
            usados.add(dentro)
            comprimido.write(original, dentro)
            with original.open("rb") as abierto:
                huella = hashlib.file_digest(abierto, "sha256").hexdigest()
            tabla.writerow(
                [
                    dentro,
                    fuente.archivo_id,
                    huella,
                    fuente.fecha or "",
                    celda(fuente.titulo),
                    f"[{numero}]",
                ]
            )
        # Con marca de orden para que las hojas de cálculo lean las tildes.
        comprimido.writestr("indice.csv", indice.getvalue().encode("utf-8-sig"))
    return None if destino.stat().st_size > TOPE_POR_ENVIO else faltan


def celda(texto: str) -> str:
    """Que una hoja de cálculo no lo tome por fórmula, tampoco al separar por «;»."""
    limpio = " ".join(texto.split()).replace(";", ",")
    return f"'{limpio}" if limpio.startswith(("=", "+", "-", "@")) else limpio
