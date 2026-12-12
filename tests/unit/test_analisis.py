"""RQF-07, RQF-08: qué se hace con cada archivo y cuándo una transcripción es de fiar."""

import struct
import wave
from pathlib import Path

from rag.dominio.analisis import Segmento, Transcripcion, clase_de, duracion_de, verificar


def test_rqf07_la_clase_sale_del_tipo_y_del_nombre() -> None:
    assert clase_de("voz", "voz.ogg") == "audio"
    assert clase_de("documento", "nota.MP3") == "audio"
    assert clase_de("foto", "foto.jpg") == "imagen"
    assert clase_de("documento", "acta.pdf") == "pdf"
    assert clase_de("documento", "acta.docx") == "word"
    assert clase_de("documento", "notas.xlsx") == "hoja"
    assert clase_de("documento", "datos.csv") == "texto"
    assert clase_de("documento", "leeme.txt") == "texto"
    assert clase_de("documento", "charla.PPTX") == "diapositivas"
    assert clase_de("documento", "fotos.zip") == "zip"
    assert clase_de("documento", "clase.rar") is None  # va en la parte 1B


def test_rqf08_la_duracion_de_un_wav_y_de_un_ogg(tmp_path: Path) -> None:
    ruta = tmp_path / "a.wav"
    with wave.open(str(ruta), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\0\0" * 8000 * 3)
    assert duracion_de(ruta) == 3.0

    def pagina(posicion: int, cuerpo: bytes) -> bytes:
        cabecera = b"OggS\x00\x00" + struct.pack("<q", posicion) + bytes(12)
        return cabecera + bytes([1, len(cuerpo)]) + cuerpo

    (tmp_path / "v.ogg").write_bytes(pagina(0, b"OpusHead" + bytes(11)) + pagina(48000 * 7, b"x"))
    assert duracion_de(tmp_path / "v.ogg") == 7.0
    (tmp_path / "m").write_bytes(b"ID3 cualquier cosa")
    assert duracion_de(tmp_path / "m") is None


def _t(*tramos: tuple[float, float, str], completa: bool = True) -> Transcripcion:
    return Transcripcion(tuple(Segmento(*t) for t in tramos), completa)


FRASE = "la reunión del taller de lectura es el doce de julio a las tres de la tarde"
BUENA = _t((0, 6, FRASE), (6, 12, "traigan el libro y el cuaderno de notas"))


def test_rqf08_una_transcripcion_completa_y_coincidente_se_da_por_buena() -> None:
    assert verificar(BUENA, BUENA, 12.5) == []


def test_rqf08_cada_fallo_tiene_su_motivo() -> None:
    cortada = Transcripcion(BUENA.segmentos, False)
    assert "cortada" in verificar(cortada, BUENA, 12)
    assert "sin_duracion" in verificar(BUENA, BUENA, None)
    assert "no_cubre" in verificar(BUENA, BUENA, 120)  # falta el final
    tarde = _t((40, 50, FRASE))
    assert "no_cubre" in verificar(tarde, tarde, 50)  # falta el principio
    hueco = _t((0, 5, FRASE), (200, 210, FRASE))
    assert "no_cubre" in verificar(hueco, hueco, 210)
    assert "vacia" in verificar(_t(), _t(), 10)
    bucle = _t(*((i, i + 1, "gracias por ver el video") for i in range(8)))
    assert "repetida" in verificar(bucle, bucle, 8)
    borrosa = _t((0, 10, "[inaudible] hola [inaudible] sí [inaudible]"))
    assert "ininteligible" in verificar(borrosa, borrosa, 10)
    otra = _t((0, 12, "el informe de compras quedó para el viernes por la mañana"))
    assert "no_coincide" in verificar(BUENA, otra, 12)


def test_rqf08_tildes_mayusculas_y_puntuacion_no_cuentan_como_diferencia() -> None:
    otra = _t((0, 12, BUENA.texto.upper().replace("Ó", "O") + "."))
    assert verificar(BUENA, otra, 12) == []


def test_rqf08_tiempos_imposibles_no_autorizan_a_borrar() -> None:
    nan = float("nan")
    for tramos in (
        ((nan, nan, FRASE),),
        ((0, nan, FRASE),),
        ((0, float("inf"), FRASE),),
        ((-5, 10, FRASE),),
        ((10, 2, FRASE),),
        ((0, 500, FRASE),),  # más largo que el audio
        ((6, 12, FRASE), (0, 6, FRASE)),  # desordenados
    ):
        rara = _t(*tramos)
        assert "no_cubre" in verificar(rara, rara, 12), tramos


def test_rqf08_un_tramo_que_dice_cubrirlo_todo_con_pocas_palabras_no_vale() -> None:
    perezosa = _t((0, 600, FRASE))  # diez minutos «cubiertos» con una sola frase
    assert "no_cubre" in verificar(perezosa, perezosa, 600)
    rala = _t(*((i * 50, i * 50 + 50, "sí claro") for i in range(12)))
    assert "poca_densidad" in verificar(rala, rala, 600)


def test_rqf08_la_segunda_escucha_tambien_tiene_que_cubrir_el_audio() -> None:
    corta = _t((0, 3, BUENA.texto))
    assert "no_cubre" in verificar(BUENA, corta, 40)


def test_rqf08_los_tramos_sin_palabras_no_cubren_nada() -> None:
    relleno = _t((0, 20, FRASE), (20, 70, ""), (70, 120, "[inaudible]"))
    assert "no_cubre" in verificar(relleno, relleno, 120)


def test_rqf08_cada_minuto_necesita_sus_palabras() -> None:
    junto = " ".join([FRASE] * 20)  # mucho texto al principio y casi nada después
    desigual = _t((0, 60, junto), (60, 120, "sí"), (120, 180, "claro"))
    assert "poca_densidad" in verificar(desigual, desigual, 180)
    pareja = _t(*((i * 20, i * 20 + 20, f"punto {i}: {FRASE}") for i in range(9)))
    assert verificar(pareja, pareja, 180) == []
