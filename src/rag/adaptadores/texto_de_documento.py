"""El texto que comparten los documentos que arma el sistema."""

from rag.dominio.informe import Fuente
from rag.dominio.organizacion import fecha_legible

# Los caracteres de control no caben en el XML del documento.
_CONTROL = dict.fromkeys(c for c in range(32) if c not in (9, 10, 13))


def limpio(texto: str) -> str:
    return texto.translate(_CONTROL)


def fuente_legible(numero: int, fuente: Fuente) -> str:
    fecha = f" · {fecha_legible(fuente.fecha, 'dia')}" if fuente.fecha else ""
    return f"[{numero}] {fuente.titulo}{fecha} · {fuente.nombre}"
