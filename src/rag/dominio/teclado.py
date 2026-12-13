"""El teclado numérico del chat: cuántos dígitos van, sin decir cuáles (RNF-45)."""

from rag.dominio.mensaje import Boton, Filas

LARGO = 6


def mascara(digitos: str) -> str:
    puestos = min(len(digitos), LARGO)
    return "🔒 " + " ".join(["●"] * puestos + ["○"] * (LARGO - puestos))


def teclas(respaldo: bool = True) -> Filas:
    numeros = [
        tuple(Boton(str(n), f"pin:{n}") for n in fila) for fila in ((1, 2, 3), (4, 5, 6), (7, 8, 9))
    ]
    return (
        *numeros,
        (Boton("⌫", "pin:b"), Boton("0", "pin:0"), Boton("✖", "pin:x")),
        *([(Boton("Usar código de respaldo", "pin:r"),)] if respaldo else []),
    )
