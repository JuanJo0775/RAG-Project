"""Lo que un chat pide armar: contenido y estilo, con límites (RQF-31, RQF-32)."""

from pathlib import Path

import pytest
from PIL import Image

from rag.adaptadores.documento_libre import PIXELES_MAXIMOS, preparar_imagen
from rag.dominio.documento import POR_DEFECTO, leer_documento


def test_rqf77_se_leen_secciones_tablas_fotos_y_fuentes() -> None:
    documento = leer_documento(
        {
            "titulo": "Informe",
            "bloques": [
                {"tipo": "seccion", "texto": "Resumen"},
                {"tipo": "parrafo", "texto": "Hay cuatro pendientes [1]."},
                {"tipo": "tabla", "columnas": ["a", "b"], "filas": [["1", 2]], "leyenda": "Gastos"},
                {"tipo": "imagen", "id": "ab", "dentro": "foto.jpg", "leyenda": "Mural"},
            ],
            "fuentes": ["ab"],
        }
    )
    assert documento.formato == "pdf" and documento.estilo == POR_DEFECTO
    assert [b.tipo for b in documento.bloques] == ["seccion", "parrafo", "tabla", "imagen"]
    assert documento.bloques[2].filas == (("1", "2"),) and documento.fuentes == ("ab",)


def test_rqf32_el_estilo_que_pida_la_persona_manda_y_se_acota() -> None:
    estilo = leer_documento(
        {
            "titulo": "t",
            "bloques": [{"tipo": "parrafo", "texto": "x"}],
            "estilo": {"letra": "Arial", "tamano": 90, "color_titulos": "#1F3864", "margen_cm": 3},
        }
    ).estilo
    assert (estilo.letra, estilo.tamano, estilo.margen_mm) == ("Arial", 24, 30)
    assert estilo.color_titulos == "1F3864" and estilo.interlineado == POR_DEFECTO.interlineado


@pytest.mark.parametrize(
    "datos",
    [
        {"titulo": "t", "bloques": []},
        {"titulo": "", "bloques": [{"tipo": "parrafo", "texto": "x"}]},
        {"titulo": "t", "bloques": [{"tipo": "macro", "texto": "x"}]},
        {"titulo": "t", "bloques": [{"tipo": "imagen"}]},
        {"titulo": "t", "bloques": [{"tipo": "tabla", "columnas": []}]},
        {"titulo": "t", "bloques": [{"tipo": "parrafo", "texto": "x"}] * 500},
    ],
)
def test_rqf77_lo_que_no_sirve_se_rechaza(datos: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        leer_documento(datos)


def test_rqf77_una_imagen_enorme_se_rechaza_antes_de_abrirla(tmp_path: Path) -> None:
    pequena, enorme = tmp_path / "a.png", tmp_path / "b.png"
    Image.new("1", (100, 100)).save(pequena)
    Image.new("1", (PIXELES_MAXIMOS // 1000 + 1, 1000)).save(enorme)  # pesa muy poco en disco
    assert preparar_imagen(pequena, "", tmp_path / "a.jpg")
    assert not preparar_imagen(enorme, "", tmp_path / "b.jpg")


def test_rqf77_lo_que_el_chat_numera_no_sale_dos_veces() -> None:
    documento = leer_documento(
        {
            "titulo": "t",
            "bloques": [
                {"tipo": "seccion", "texto": "1. Resumen"},
                {"tipo": "seccion", "texto": "2026 en cifras"},
                {"tipo": "tabla", "columnas": ["a"], "leyenda": "Tabla 1. Gastos"},
                {"tipo": "imagen", "id": "ab", "leyenda": "Figura 2: Mural"},
                {"tipo": "seccion", "texto": "5. Fuentes"},
                {"tipo": "lista", "elementos": ["[1] acta"]},
                {"tipo": "seccion", "texto": "Anexos"},
                {"tipo": "parrafo", "texto": "queda"},
            ],
            "fuentes": ["ab"],
        }
    )
    textos = [b.texto for b in documento.bloques]
    assert textos == ["Resumen", "2026 en cifras", "", "", "Anexos", "queda"]
    assert [b.leyenda for b in documento.bloques[2:4]] == ["Gastos", "Mural"]


def test_rqf77_sin_numeracion_ni_fuentes_del_sistema_se_respeta_lo_escrito() -> None:
    documento = leer_documento(
        {
            "titulo": "t",
            "bloques": [
                {"tipo": "seccion", "texto": "1. Resumen"},
                {"tipo": "seccion", "texto": "Fuentes"},
                {"tipo": "parrafo", "texto": "mías"},
            ],
            "estilo": {"numerar_secciones": False},
        }
    )
    assert [b.texto for b in documento.bloques] == ["1. Resumen", "Fuentes", "mías"]
