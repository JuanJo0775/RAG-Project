"""Cuánto lleva gastado la IA y cuándo avisar (DO-07, C09 §6).

Los precios cambian y no siempre se publican igual: se estima por lo alto, contando
todas las fichas al precio de salida, para que el tope nunca se pase sin saberlo.
"""

_USD_POR_MILLON_LIGERO = 1.5
_USD_POR_MILLON = 4.5
UMBRALES = (100, 80, 50)


def microdolares(modelo: str, fichas: int) -> int:
    precio = _USD_POR_MILLON_LIGERO if "lite" in modelo else _USD_POR_MILLON
    return round(fichas * precio)  # fichas por USD/millón ya son millonésimas de dólar


def umbral(gastado: int, tope: int) -> int:
    """El mayor porcentaje ya alcanzado: 0, 50, 80 o 100."""
    return next((u for u in UMBRALES if gastado * 100 >= u * tope), 0)
