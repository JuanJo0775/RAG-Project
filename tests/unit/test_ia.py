"""RQF-07: leer Word, Excel y texto sin IA; pedir a Gemini sin filtrar la clave."""

import asyncio
import base64
import hashlib
import json
import tracemalloc
import zipfile
from pathlib import Path

import docx
import httpx
import openpyxl  # type: ignore[import-untyped]
import pytest

from rag.adaptadores.extraccion import (
    MAXIMO_DE_FILAS,
    MAXIMO_DE_TEXTO,
    MAXIMO_DESCOMPRIMIDO,
    DocumentoExcesivo,
    abrir_zip,
    extraer_texto,
)
from rag.adaptadores.gemini import IAGemini
from rag.puertos.ia import ErrorDeIA


def test_rqf07_word_con_parrafos_y_tablas(tmp_path: Path) -> None:
    documento = docx.Document()
    documento.add_paragraph("Acta del taller ficticio")
    tabla = documento.add_table(rows=1, cols=2)
    tabla.rows[0].cells[0].text, tabla.rows[0].cells[1].text = "Fecha", "12 de julio"
    documento.save(str(tmp_path / "a.docx"))
    texto = extraer_texto("word", tmp_path / "a.docx")
    assert "Acta del taller ficticio" in texto and "Fecha | 12 de julio" in texto


def test_rqf07_excel_por_hojas_y_texto_plano_con_tope(tmp_path: Path) -> None:
    libro = openpyxl.Workbook()
    libro.active.title = "Notas"
    libro.active.append(["Nombre", "Nota"])
    libro.active.append(["Ana ficticia", 4.5])
    libro.save(tmp_path / "n.xlsx")
    texto = extraer_texto("hoja", tmp_path / "n.xlsx")
    assert "# Notas" in texto and "Ana ficticia | 4.5" in texto
    (tmp_path / "l.txt").write_bytes("canción".encode("latin-1") + b"x" * MAXIMO_DE_TEXTO)
    assert len(extraer_texto("texto", tmp_path / "l.txt")) == MAXIMO_DE_TEXTO


def _ia(responder: httpx.MockTransport) -> IAGemini:
    return IAGemini("clave-inventada", httpx.AsyncClient(transport=responder))


def _respuesta(texto: str, fin: str = "STOP") -> dict[str, object]:
    candidato = {"content": {"parts": [{"text": texto}]}, "finishReason": fin}
    return {"candidates": [candidato], "usageMetadata": {"totalTokenCount": 12}}


def test_pide_json_con_la_clave_en_la_cabecera_y_el_archivo_dentro() -> None:
    pedidos: list[httpx.Request] = []

    def atender(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        return httpx.Response(200, json=_respuesta('{"resumen": "hola"}'))

    ia = _ia(httpx.MockTransport(atender))
    respuesta = asyncio.run(ia.generar("Resume", "modelo-x", b"abc", "application/pdf"))
    assert (respuesta.datos, respuesta.completa, respuesta.fichas) == (
        {"resumen": "hola"},
        True,
        12,
    )
    assert pedidos[0].headers["x-goog-api-key"] == "clave-inventada"
    assert "clave-inventada" not in str(pedidos[0].url)
    partes = json.loads(pedidos[0].content)["contents"][0]["parts"]
    assert partes[1]["inline_data"] == {
        "mime_type": "application/pdf",
        "data": base64.b64encode(b"abc").decode(),
    }


def test_una_respuesta_cortada_o_que_no_es_json_no_se_da_por_completa() -> None:
    for cuerpo in (_respuesta('{"a": 1}', "MAX_TOKENS"), _respuesta("no soy json")):
        ia = _ia(httpx.MockTransport(lambda _, c=cuerpo: httpx.Response(200, json=c)))
        assert asyncio.run(ia.generar("x", "m")).completa is False


@pytest.mark.parametrize(
    ("codigo", "temporal"), [(429, True), (503, True), (403, True), (400, False)]
)
def test_los_errores_dicen_si_vale_la_pena_reintentar(codigo: int, temporal: bool) -> None:
    ia = _ia(httpx.MockTransport(lambda _: httpx.Response(codigo, json={"error": {}})))
    with pytest.raises(ErrorDeIA) as fallo:
        asyncio.run(ia.generar("x", "m"))
    assert fallo.value.temporal is temporal
    assert "clave-inventada" not in str(fallo.value)


def test_sin_conexion_es_temporal_y_sin_candidatos_no() -> None:
    def cortar(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("x")

    with pytest.raises(ErrorDeIA) as fallo:
        asyncio.run(_ia(httpx.MockTransport(cortar)).generar("x", "m"))
    assert fallo.value.temporal is True
    bloqueada = httpx.MockTransport(lambda _: httpx.Response(200, json={"candidates": []}))
    with pytest.raises(ErrorDeIA) as fallo:
        asyncio.run(_ia(bloqueada).generar("x", "m"))
    assert fallo.value.temporal is False


def test_un_documento_que_se_infla_al_abrirlo_se_rechaza(tmp_path: Path) -> None:
    ruta = tmp_path / "bomba.docx"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as paquete:
        paquete.writestr("word/document.xml", b"0" * (MAXIMO_DESCOMPRIMIDO + 1))
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("word", ruta)


def test_una_hoja_con_filas_lejanas_se_corta(tmp_path: Path) -> None:
    libro = openpyxl.Workbook()
    libro.active["A1"] = "principio"
    libro.active.cell(row=MAXIMO_DE_FILAS + 5, column=1, value="lejos")
    libro.save(tmp_path / "h.xlsx")
    texto = extraer_texto("hoja", tmp_path / "h.xlsx")
    assert "principio" in texto and "lejos" not in texto


def test_un_zip_que_miente_sobre_su_tamano_se_rechaza(tmp_path: Path) -> None:
    ruta = tmp_path / "mentira.docx"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as paquete:
        paquete.writestr("word/document.xml", b"0" * 5_000_000)
    datos = bytearray(ruta.read_bytes())
    for firma, donde in ((b"PK\x03\x04", 22), (b"PK\x01\x02", 24)):
        inicio = datos.index(firma) + donde
        datos[inicio : inicio + 4] = (10).to_bytes(4, "little")  # dice pesar 10 octetos
    ruta.write_bytes(bytes(datos))
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("word", ruta)


def test_un_zip_con_entradas_solapadas_se_rechaza_sin_descomprimirlas(tmp_path: Path) -> None:
    ruta = tmp_path / "solapado.docx"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as paquete:
        paquete.writestr("word/document.xml", hashlib.shake_256(b"ficticio").digest(10_000))
        paquete.filelist.extend([paquete.filelist[0]] * 20)  # 21 entradas, los mismos octetos
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("word", ruta)


def _diapositiva(*lineas: str) -> str:
    parrafos = "".join(f"<a:p><a:r><a:t>{linea}</a:t></a:r></a:p>" for linea in lineas)
    return f'<p:sld xmlns:a="http://a" xmlns:p="http://p">{parrafos}</p:sld>'


def test_rqf07_de_una_presentacion_salen_diapositivas_y_notas_en_orden(tmp_path: Path) -> None:
    ruta = tmp_path / "charla.pptx"
    with zipfile.ZipFile(ruta, "w") as paquete:
        paquete.writestr("ppt/slides/slide10.xml", _diapositiva("cierre"))
        paquete.writestr("ppt/slides/slide2.xml", _diapositiva("agenda", "taller ficticio"))
        paquete.writestr("ppt/notesSlides/notesSlide2.xml", _diapositiva("recordar saludo"))
    assert extraer_texto("diapositivas", ruta) == (
        "# Diapositiva 2\nagenda\ntaller ficticio\nNotas: recordar saludo\n# Diapositiva 10\ncierre"
    )


def test_una_presentacion_con_dtd_se_rechaza(tmp_path: Path) -> None:
    ruta = tmp_path / "mala.pptx"
    with zipfile.ZipFile(ruta, "w") as paquete:
        paquete.writestr("ppt/slides/slide1.xml", '<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("diapositivas", ruta)


def test_un_zip_se_abre_sin_usar_sus_nombres_como_rutas(tmp_path: Path) -> None:
    ruta, destino = tmp_path / "a.zip", tmp_path / "destino"
    destino.mkdir()
    with zipfile.ZipFile(ruta, "w") as paquete:
        paquete.writestr("../../fuera.txt", "uno")
        paquete.writestr("carpeta/", "")
        paquete.writestr("carpeta/dos.txt", "dos")
        paquete.writestr("secreto.txt", "tres")
        paquete.filelist[-1].flag_bits |= 1  # dice estar cifrado
    partes = abrir_zip(ruta, destino)
    assert [nombre for nombre, _ in partes] == ["fuera.txt", "carpeta/dos.txt", "secreto.txt"]
    assert partes[2][1] is None  # con contraseña: solo se sabe que está
    for _, parte in partes[:2]:
        assert parte is not None and parte.parent == destino
    assert not (tmp_path / "fuera.txt").exists()


def test_un_zip_que_al_abrirse_ocupa_demasiado_se_rechaza(tmp_path: Path) -> None:
    ruta = tmp_path / "bomba.zip"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as paquete:
        paquete.writestr("ceros.bin", bytes(251 * 1024 * 1024))
    with pytest.raises(DocumentoExcesivo):
        abrir_zip(ruta, tmp_path)


def _pptx(tmp_path: Path, **partes: bytes) -> Path:
    ruta = tmp_path / "x.pptx"
    with zipfile.ZipFile(ruta, "w") as paquete:
        for nombre, datos in partes.items():
            paquete.writestr(f"ppt/slides/{nombre}.xml", datos)
    return ruta


def test_un_dtd_escrito_en_utf16_tambien_se_rechaza(tmp_path: Path) -> None:
    xml = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x [<!ENTITY a "bb">]><x>&a;</x>'
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("diapositivas", _pptx(tmp_path, slide1=xml.encode("utf-16")))


def test_parrafos_anidados_no_multiplican_el_texto(tmp_path: Path) -> None:
    xml = '<a:p xmlns:a="http://a">' + "<a:p>" * 40 + "<a:t>uno</a:t>" + "</a:p>" * 41
    texto = extraer_texto("diapositivas", _pptx(tmp_path, slide1=xml.encode()))
    assert texto == "# Diapositiva 1\nuno"


def test_un_xml_demasiado_hondo_se_rechaza(tmp_path: Path) -> None:
    xml = "<x>" * 5000 + "</x>" * 5000
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("diapositivas", _pptx(tmp_path, slide1=xml.encode()))


def test_cada_diapositiva_se_lee_una_sola_vez(tmp_path: Path) -> None:
    ruta = _pptx(tmp_path, slide1=_diapositiva("uno").encode(), slide01=b"<no-es-una/>")
    with zipfile.ZipFile(ruta, "a") as paquete, pytest.warns(UserWarning):
        paquete.writestr("ppt/slides/slide1.xml", _diapositiva("uno"))  # nombre repetido
    assert extraer_texto("diapositivas", ruta) == "# Diapositiva 1\nuno"


def _memoria_al_leer(ruta: Path) -> tuple[str, int]:
    tracemalloc.start()
    try:
        texto = extraer_texto("diapositivas", ruta)
        return texto, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_un_espacio_de_nombres_enorme_no_se_copia_en_cada_elemento(tmp_path: Path) -> None:
    hijos = "".join(f"<n:e{i}/>" for i in range(2000))
    xml = f'<x xmlns:n="http://{"a" * 100_000}">{hijos}</x>'
    _, memoria = _memoria_al_leer(_pptx(tmp_path, slide1=xml.encode()))
    assert memoria < 20 * 1024 * 1024


def test_un_texto_partido_en_millones_de_trozos_no_se_acumula(tmp_path: Path) -> None:
    xml = '<a:p xmlns:a="http://a"><a:t>' + "x\n" * 500_000 + "</a:t></a:p>"
    texto, memoria = _memoria_al_leer(_pptx(tmp_path, slide1=xml.encode()))
    assert len(texto) == MAXIMO_DE_TEXTO
    assert memoria < 20 * 1024 * 1024


def test_una_diapositiva_demasiado_grande_no_llega_al_analizador_de_xml(tmp_path: Path) -> None:
    nombres = "".join(f"<e{i}/>" for i in range(300_000))  # nombres distintos: cada uno ocupa
    with pytest.raises(DocumentoExcesivo):
        extraer_texto("diapositivas", _pptx(tmp_path, slide1=f"<x>{nombres}</x>".encode()))


def test_rqf25_los_vectores_se_piden_en_lotes() -> None:
    lotes: list[int] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos = json.loads(pedido.content)["requests"]
        assert pedido.url.path.endswith(":batchEmbedContents")
        assert pedidos[0]["taskType"] == "RETRIEVAL_DOCUMENT"
        lotes.append(len(pedidos))
        return httpx.Response(200, json={"embeddings": [{"values": [0.5] * 768}] * len(pedidos)})

    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    ia = IAGemini("clave", cliente)
    vectores = asyncio.run(ia.vectorizar_varios(["a"] * 130, "documento"))
    assert lotes == [100, 30] and len(vectores) == 130 and len(vectores[0]) == 768
