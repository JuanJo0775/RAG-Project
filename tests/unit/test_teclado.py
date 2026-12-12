"""RNF-45: el teclado numérico enseña cuántos dígitos van sin enseñar cuáles."""

from rag.dominio.teclado import LARGO, mascara, teclas


def test_rnf45_mascara_cuenta_los_digitos() -> None:
    assert mascara("") == "🔒 " + " ".join(["○"] * LARGO)
    assert mascara("12") == "🔒 ● ● ○ ○ ○ ○"
    assert mascara("123456") == "🔒 " + " ".join(["●"] * LARGO)


def test_rnf45_teclas_trae_diez_digitos_borrar_cancelar_y_respaldo() -> None:
    datos = [b.dato for fila in teclas() for b in fila]
    assert {f"pin:{n}" for n in range(10)} <= set(datos)
    assert {"pin:b", "pin:x", "pin:r"} <= set(datos)
