"""Texto con formato para el chat (subconjunto de HTML de Telegram) y barras de uso (RQF-66)."""

from html import escape

LLENO, ROJO, VACIO = "🟩", "🟥", "⬜"
UMBRAL_ROJO = 90  # por ciento


def esc(texto: str) -> str:
    """Todo texto de una persona pasa por aquí antes de ir dentro de un mensaje con formato."""
    return escape(texto, quote=False)


def negrita(texto: str) -> str:
    return f"<b>{esc(texto)}</b>"


def codigo(texto: str) -> str:
    return f"<code>{esc(texto)}</code>"


def barra(ocupado: int, tamano: int, ancho: int = 10) -> str:
    """Cuánto de `tamano` está usado; roja desde el 90 %; nunca pasa de `ancho` casillas.
    Por debajo del 1 % se ve vacía: con una casilla parecería que ya hay algo lleno."""
    if tamano <= 0 or ocupado * 100 < tamano:
        return VACIO * ancho
    llenos = min(ancho, max(1, int(ocupado * ancho / tamano + 0.5)))
    marca = ROJO if ocupado * 100 >= UMBRAL_ROJO * tamano else LLENO
    return marca * llenos + VACIO * (ancho - llenos)
