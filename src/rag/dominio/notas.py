"""Lo que se escribe en el modo «Guardar» se conserva como un archivo de texto más (C04 §6)."""

import re
from datetime import timedelta

PLAZO_SIN_ACTIVIDAD = timedelta(minutes=30)  # un modo olvidado no se traga las búsquedas
LARGO_DEL_NOMBRE = 40


def nombre_de_nota(texto: str) -> str:
    """De su primera línea, para reconocerla en la lista y encontrarla por nombre."""
    primera = texto.strip().split("\n", 1)[0]
    limpio = re.sub(r"[^\w ,()-]", "", primera)[:LARGO_DEL_NOMBRE].strip()
    return f"{limpio or 'nota'}.txt"
