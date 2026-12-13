"""Lo que se entrega a una IA son fragmentos con su lugar, para poder citar (C03 §6, DR-04)."""

from rag.dominio.fragmentos import mejores, partir, partir_contenidos


def _lugares(nombre: str, texto: str, largo: int = 1500) -> list[str]:
    return [f.lugar for f in partir(nombre, texto, largo)]


def test_rqf37_cada_pagina_dice_cual_es() -> None:
    texto = "[página 1]\nObjetivos de la unidad.\n[página 2] La evaluación es el 22."
    partes = partir("plan.pdf", texto)
    assert [f.lugar for f in partes] == ["página 1", "página 2"]
    assert partes[1].texto == "La evaluación es el 22."


def test_rqf37_hojas_diapositivas_y_apartados() -> None:
    assert _lugares("notas.xlsx", "# Notas\na | 1\n# Faltas\nb | 2") == [
        "hoja Notas",
        "hoja Faltas",
    ]
    assert _lugares("clase.pptx", "# Diapositiva 3\nEl río") == ["diapositiva 3"]
    assert _lugares("guia.md", "# Meta\nLeer más") == ["apartado «Meta»"]


def test_rqf37_el_audio_dice_entre_que_minutos() -> None:
    texto = "[00:00] Buenos días.\n[00:30] Hoy leemos.\n[01:10] Cierre."
    assert _lugares("voz.ogg", texto, largo=45) == ["minuto 00:00 a 00:30", "minuto 01:10"]


def test_rqf37_sin_marcas_se_numeran_las_partes_y_nada_se_pierde() -> None:
    texto = "\n".join(f"Párrafo número {n} del acta." for n in range(200))
    partes = partir("acta.docx", texto, largo=500)
    assert partes[0].lugar == "parte 1" and partes[-1].lugar == f"parte {len(partes)}"
    assert "\n".join(f.texto for f in partes) == texto
    assert _lugares("corto.txt", "Una línea") == [""]
    assert partir("vacio.txt", "  \n ") == []


def test_rqf37_una_linea_enorme_se_parte() -> None:
    partes = partir("x.txt", "a" * 1200, largo=500)
    assert [len(f.texto) for f in partes] == [500, 500, 200]


def test_rqf37_primero_los_que_responden_a_lo_pedido() -> None:
    partes = partir("plan.pdf", "[página 1] Portada.\n[página 2] La evaluación escrita.")
    assert [f.lugar for f in mejores(partes, "cuándo es la evaluacion", 1)] == ["página 2"]
    assert [f.lugar for f in mejores(partes, "zoológico", 1)] == ["página 1"]


def test_rqf12_de_un_zip_cada_fragmento_dice_de_que_archivo_es() -> None:
    contenidos = [("acta.pdf", "[página 2] acuerdos"), ("notas.txt", "comprar tiza")]
    partes = partir_contenidos("curso.zip", "todo junto", contenidos)
    assert [(p.lugar, p.texto) for p in partes] == [
        ("acta.pdf · página 2", "acuerdos"),
        ("notas.txt", "comprar tiza"),
    ]
    assert partir_contenidos("a.txt", "solo", ())[0].texto == "solo"  # lo que no es un ZIP
