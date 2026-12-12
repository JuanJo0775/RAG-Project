"""Cómo contesta una pantalla: editando el mensaje tocado o enviando uno nuevo (RQF-66)."""

from collections import OrderedDict

from rag.dominio.mensaje import Filas, Mensaje, Menu
from rag.puertos.canal import Canal, ErrorDeCanal

# Toques que ya editaron su mensaje: una segunda respuesta no debe pisar la primera.
_contestados: OrderedDict[str, None] = OrderedDict()
RECORDADOS = 1000


async def responder(
    canal: Canal, mensaje: Mensaje, texto: str, botones: Filas = (), menu: Menu = ()
) -> None:
    """Un toque edita su propio mensaje; con menú (teclado de abajo) siempre se envía."""
    if mensaje.toque and not menu and mensaje.toque not in _contestados:
        _contestados[mensaje.toque] = None
        while len(_contestados) > RECORDADOS:
            _contestados.popitem(last=False)
        try:
            await canal.editar(mensaje.conversacion, mensaje.id, texto, botones)
            return
        except ErrorDeCanal:
            pass  # mensaje viejo o que ya no se deja editar: se envía uno nuevo
    await canal.enviar(mensaje.conversacion, texto, botones, menu)
