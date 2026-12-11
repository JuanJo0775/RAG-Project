"""RQF-54, RQF-55, RQF-57: qué archivo es de verdad, si cabe y cuándo avisar."""

from rag.dominio.cuota import LIMITE_DEL_CANAL, Limites, decidir, fisico, umbral
from rag.dominio.mensaje import Adjunto
from rag.dominio.tipos import compatible, declarada, reconocer

MB = 1024 * 1024


def foto(nombre: str, tamano: int, tipo: str = "foto") -> Adjunto:
    return Adjunto(tipo, nombre, nombre, tamano)


def test_rqf55_reconoce_por_contenido() -> None:
    assert reconocer(b"\xff\xd8\xff\xe0abc") == "imagen"
    assert reconocer(b"\x89PNG\r\n\x1a\n") == "imagen"
    assert reconocer(b"GIF89a") == "imagen"
    assert reconocer(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "imagen"
    assert reconocer(b"%PDF-1.7") == "pdf"
    assert reconocer(b"ID3\x04\x00") == "audio"
    assert reconocer(b"OggS\x00") == "audio"
    assert reconocer(b"\x00\x00\x00\x20ftypM4A ") == "audio"
    assert reconocer(b"\x00\x00\x00\x20ftypisom") == "video"
    assert reconocer(b"\x1a\x45\xdf\xa3") == "video"
    assert reconocer("acta de reunión".encode()) == "texto"
    assert reconocer(b"MZ\x90\x00\x03\x00") is None


def test_rqf55_los_documentos_de_oficina_se_distinguen_por_el_indice_del_zip() -> None:
    zip_ = b"PK\x03\x04"
    assert reconocer(zip_, ["[Content_Types].xml", "word/document.xml"]) == "word"
    assert reconocer(zip_, ["xl/workbook.xml"]) == "hoja"
    assert reconocer(zip_, ["ppt/presentation.xml"]) == "presentacion"
    assert reconocer(zip_, ["fotos/a.jpg"]) == "zip"


def test_rqf55_un_pdf_que_es_ejecutable_no_es_pdf() -> None:
    assert declarada("documento", "informe.PDF") == "pdf"
    assert reconocer(b"MZ\x90\x00") != declarada("documento", "informe.pdf")
    assert declarada("foto", "foto_1.jpg") == "imagen"
    assert declarada("documento", "cosa.xyz") is None


def test_rqf54_decidir_admite_en_orden_hasta_que_no_cabe() -> None:
    limites = Limites(10 * MB, 1, None, 50 * MB)
    cinco = [foto(f"f{n}.jpg", 4 * MB) for n in range(5)]
    admitidos, rechazos = decidir(limites, 0, cinco)
    assert [a.nombre for a in admitidos] == ["f0.jpg", "f1.jpg"]
    assert {r.motivo for r in rechazos} == {"cuota"} and len(rechazos) == 3
    doble = decidir(Limites(10 * MB, 2, None, 50 * MB), 0, cinco)
    assert len(doble[0]) == 1
    assert fisico(4 * MB, 2) == 8 * MB


def test_rqf65_mientras_se_vacia_no_se_admite_nada() -> None:
    limites = Limites(10 * MB, 1, None, 50 * MB, vaciando=True)
    admitidos, rechazos = decidir(limites, 0, [foto("a.jpg", 1), foto("b.jpg", 1)])
    assert admitidos == [] and {r.motivo for r in rechazos} == {"vaciando"}


def test_rqf54_lo_ya_ocupado_cuenta() -> None:
    limites = Limites(10 * MB, 1, None, 50 * MB)
    admitidos, rechazos = decidir(limites, 8 * MB, [foto("a.jpg", 4 * MB)])
    assert admitidos == [] and rechazos[0].motivo == "cuota"


def test_rqf54_tipo_no_permitido_tamano_y_video() -> None:
    solo_pdf = Limites(100 * MB, 1, frozenset({"pdf"}), 50 * MB)
    _, rechazos = decidir(solo_pdf, 0, [foto("a.jpg", 1)])
    assert rechazos[0].motivo == "tipo"
    limites = Limites(100 * MB, 1, None, 50 * MB)
    _, rechazos = decidir(limites, 0, [foto("g.jpg", LIMITE_DEL_CANAL + 1)])
    assert rechazos[0].motivo == "tamano"
    chico = Limites(100 * MB, 1, None, 1 * MB)
    _, rechazos = decidir(chico, 0, [foto("m.jpg", 2 * MB)])
    assert rechazos[0].motivo == "tamano"
    _, rechazos = decidir(limites, 0, [Adjunto("video", "v", "v.mp4", 10)])
    assert rechazos[0].motivo == "video"


def test_rqf54_un_tipo_desconocido_se_admite_si_se_permite_todo() -> None:
    limites = Limites(100 * MB, 1, None, 50 * MB)
    admitidos, _ = decidir(limites, 0, [Adjunto("documento", "r", "datos.xyz", 5)])
    assert len(admitidos) == 1


def test_rqf57_umbral() -> None:
    assert umbral(79, 80, 100) == 80
    assert umbral(80, 94, 100) is None
    assert umbral(90, 96, 100) == 95
    assert umbral(70, 99, 100) == 95
    assert umbral(96, 99, 100) is None
    assert umbral(95, 40, 100) is None


def test_rqf55_los_formatos_de_oficina_antiguos_se_reconocen_y_son_compatibles() -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    assert reconocer(ole) == "oficina_antigua"
    for declarado in ("word", "hoja", "presentacion"):
        assert compatible(declarado, "oficina_antigua")
    assert not compatible("pdf", "oficina_antigua")


def test_rqf55_compatible_exige_coincidir_y_solo_admite_dos_excepciones() -> None:
    assert compatible("pdf", "pdf") and compatible("imagen", "imagen")
    assert compatible("hoja", "texto")  # un .csv es texto
    assert not compatible("pdf", None) and not compatible("pdf", "texto")
    assert not compatible("imagen", "video") and not compatible("word", "zip")
