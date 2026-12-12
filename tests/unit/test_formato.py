"""RQF-66: texto con formato seguro y barras de uso."""

from rag.dominio.cuota import gb
from rag.dominio.formato import barra, codigo, esc, negrita


def test_rqf66_esc_neutraliza_etiquetas_y_ampersands() -> None:
    texto = esc('<b>&"x"')
    assert "<" not in texto and "&" not in texto.replace("&lt;", "").replace("&gt;", "").replace(
        "&amp;", ""
    )
    assert negrita("a<b") == "<b>a&lt;b</b>"
    assert codigo("x&y") == "<code>x&amp;y</code>"


def test_rqf66_barra_cuantos_llenos() -> None:
    assert barra(0, 10) == "⬜" * 10
    assert barra(5, 10) == "🟩" * 5 + "⬜" * 5
    assert barra(10, 10) == "🟥" * 10
    assert barra(5, 0) == "⬜" * 10  # sin tamaño: todo vacío
    assert barra(99, 10) == "🟥" * 10  # nunca más del ancho


def test_rqf66_barra_se_pone_roja_desde_90() -> None:
    assert "🟥" in barra(90, 100) and "🟥" in barra(100, 100)
    assert "🟥" not in barra(89, 100)
    assert len(barra(37, 100, ancho=4)) == 4


def test_rqf66_con_casi_nada_guardado_la_barra_se_ve_vacia() -> None:
    assert barra(1_700_000, 5 * 10**9) == "⬜" * 10  # dos archivos pequeños
    assert barra(5 * 10**7, 5 * 10**9) == "🟩" + "⬜" * 9  # desde el 1 % ya se marca


def test_rqf66_lo_pequeno_se_dice_en_kb_y_mb_y_no_en_cero_gb() -> None:
    assert gb(0) == "0 GB"
    assert gb(565) == "1 KB"
    assert gb(1_700_000) == "1,7 MB"
    assert gb(40_000_000) == "40 MB"
    assert gb(5 * 10**8) == "0,5 GB"
    assert gb(5 * 10**9) == "5 GB"
