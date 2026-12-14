"""RQF-07, RQF-08, RQF-13, RNF-30: entender cada archivo y borrar el audio solo si es seguro."""

import asyncio
import io
import wave
import zipfile
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.extraccion import abrir_zip
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.analisis import Analizador
from rag.puertos.analisis import Trabajo
from rag.puertos.ia import ErrorDeIA, Respuesta, Subido
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import CanalFalso, RelojFalso

FRASE = "la reunión del taller de lectura es el doce de julio a las tres"


def _wav(segundos: int) -> bytes:
    salida = io.BytesIO()
    with wave.open(salida, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\0\0" * 8000 * segundos)
    return salida.getvalue()


def _segmentos(texto: str = FRASE) -> Respuesta:
    return Respuesta({"segmentos": [{"inicio": 0, "fin": 9, "texto": texto}]}, True, 50)


class ColaFalsa:
    def __init__(self) -> None:
        self.trabajos: list[Trabajo] = []
        self.guardados: dict[UUID, tuple[str, str, bool, str | None]] = {}
        self.cerrados: dict[UUID, tuple[str, str]] = {}
        self.reintentos: list[tuple[UUID, datetime, str]] = []
        self.descartados: list[UUID] = []
        self.usos: list[tuple[str, str, int]] = []
        self.falta = False
        self.de_dentro: dict[UUID, list[tuple[str, str]]] = {}
        self.permitidos = 1000  # cuántos envíos quedan antes de volverse sensible

    async def permitido(self, espacio_id: UUID) -> bool:
        self.permitidos -= 1
        return self.permitidos >= 0

    async def tomar(self, ahora: datetime) -> Trabajo | None:
        return self.trabajos.pop(0) if self.trabajos else None

    async def guardar(
        self,
        trabajo: Trabajo,
        resumen: str,
        texto: str,
        descartar: bool,
        motivo: str | None,
        contenidos: Sequence[tuple[str, str]] = (),
    ) -> None:
        self.de_dentro[trabajo.archivo_id] = list(contenidos)
        self.guardados[trabajo.archivo_id] = (resumen, texto, descartar, motivo)

    async def cerrar(self, trabajo: Trabajo, estado: str, motivo: str) -> None:
        self.cerrados[trabajo.archivo_id] = (estado, motivo)

    async def reintentar(self, trabajo: Trabajo, cuando: datetime, motivo: str) -> None:
        self.reintentos.append((trabajo.archivo_id, cuando, motivo))

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None:
        self.usos.append((modelo, tarea, fichas))

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        self.repositorio.quitar(archivo_id, cuenta)

    async def audio_descartado(self, trabajo: Trabajo) -> None:
        self.descartados.append(trabajo.archivo_id)

    async def queda_algo(self, espacio_id: UUID, conversacion: str) -> bool:
        return self.falta

    async def proxima(self) -> datetime | None:
        return None

    repositorio: Repositorio


class Repositorio(RepositorioFalso):
    def quitar(self, archivo_id: UUID, cuenta: str) -> None:
        self._copias[archivo_id] = [c for c in self._copias[archivo_id] if c.cuenta != cuenta]


class IAFalsa:
    def __init__(self, *respuestas: Respuesta | Exception) -> None:
        self.respuestas = list(respuestas)
        self.pedidos: list[tuple[str, str, str]] = []  # (modelo, mime, instrucción)
        self.subidos: list[str] = []
        self.olvidados = 0

    async def subir(self, ruta: Path, mime: str) -> Subido:
        self.subidos.append(mime)
        return Subido("files/x", "https://g.test/files/x")

    async def olvidar(self, subido: Subido) -> None:
        self.olvidados += 1

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes | Subido = b"", mime: str = ""
    ) -> Respuesta:
        self.pedidos.append((modelo, mime, instruccion))
        siguiente = self.respuestas.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente


class Escena:
    def __init__(self, *respuestas: Respuesta | Exception) -> None:
        self.cuenta = CuentaFalsa("a", "uno", 10**9, 10**9)
        self.repositorio = Repositorio()
        self.almacen = Almacen([self.cuenta], CifradorAesGcm(bytes(32)), self.repositorio)
        self.cola = ColaFalsa()
        self.cola.repositorio = self.repositorio
        self.ia = IAFalsa(*respuestas)
        self.canal = CanalFalso()
        self.reloj = RelojFalso()
        self.analizador = Analizador(
            self.cola,
            self.almacen,
            self.repositorio,
            [self.cuenta],
            self.ia,
            self.canal,
            self.reloj,
            self._extraer,
            abrir_zip,
            "ligero",
            "segundo",
            self._trocear,
        )
        self.leido: str | None = None  # lo que "lee" el lector; None: el archivo tal cual
        self.tramos: list[tuple[str, bytes]] = []
        self.espacio = uuid7()

    def _extraer(self, clase: str, ruta: Path) -> str:
        return ruta.read_text(encoding="utf-8") if self.leido is None else self.leido

    def _trocear(self, ruta: Path, carpeta: Path, tope: int) -> list[tuple[str, Path]]:
        partes = []
        for numero, (nombre, contenido) in enumerate(self.tramos):
            parte = carpeta / f"tramo{numero}"
            parte.write_bytes(contenido)
            partes.append((nombre, parte))
        return partes

    def poner(self, clase: str, nombre: str, contenido: bytes, tmp: Path, **cambios: Any) -> UUID:
        (tmp / "o").write_bytes(contenido)
        archivo = asyncio.run(self.almacen.conservar(self.espacio, tmp / "o", "x"))
        datos: Mapping[str, Any] = {
            "sensible": False,
            "descartar": False,
            "intentos": 1,
            "duracion": 0.0,
            **cambios,
        }
        self.cola.trabajos.append(Trabajo(self.espacio, archivo.id, clase, nombre, "100", **datos))
        return archivo.id

    def correr(self) -> None:
        asyncio.run(self.analizador.procesar_pendientes())


def test_rqf08_un_audio_verificado_se_transcribe_y_se_borra(tmp_path: Path) -> None:
    escena = Escena(_segmentos(), _segmentos(FRASE.upper()))
    audio = escena.poner("audio", "voz.wav", _wav(10), tmp_path)
    escena.correr()
    resumen, texto, descartar, motivo = escena.cola.guardados[audio]
    assert descartar and motivo is None and texto.startswith("[00:00] la reunión")
    assert resumen.startswith("la reunión")
    assert escena.cola.descartados == [audio] and escena.cuenta.objetos == {}
    assert [(m, mime) for m, mime, _ in escena.ia.pedidos] == [
        ("ligero", "audio/wav"),
        ("segundo", "audio/wav"),
    ]
    assert [u[1:] for u in escena.cola.usos] == [("audio", 50), ("audio", 50)]
    aviso = escena.canal.textos("100")[0]
    assert "Transcripción de voz.wav" in aviso and "El audio se borra" in aviso
    assert "Listo" not in " ".join(escena.canal.textos("100"))


def test_rqf08_si_la_segunda_escucha_no_coincide_el_audio_se_queda(tmp_path: Path) -> None:
    otra = _segmentos("el informe de compras quedó para el viernes por la mañana temprano")
    escena = Escena(_segmentos(), otra)
    audio = escena.poner("audio", "voz.wav", _wav(10), tmp_path)
    escena.correr()
    assert escena.cola.guardados[audio][2:] == (False, "no_coincide")
    assert escena.cola.descartados == [] and len(escena.cuenta.objetos) == 1
    assert "Conservé el audio" in escena.canal.textos("100")[0]


def test_rqf08_sin_duracion_conocida_no_se_gasta_una_segunda_escucha(tmp_path: Path) -> None:
    escena = Escena(_segmentos())
    audio = escena.poner("audio", "voz.mp3", b"ID3 ficticio", tmp_path)
    escena.correr()
    assert escena.cola.guardados[audio][2:] == (False, "sin_duracion")
    assert len(escena.ia.pedidos) == 1 and len(escena.cuenta.objetos) == 1


def test_rqf08_una_respuesta_rara_no_borra_nada(tmp_path: Path) -> None:
    rara = Respuesta({"segmentos": [{"inicio": "x"}]}, True)
    escena = Escena(rara, _segmentos(), _segmentos(), rara)
    primero = escena.poner("audio", "a.wav", _wav(10), tmp_path)
    segundo = escena.poner("audio", "b.wav", _wav(11), tmp_path)
    escena.correr()
    assert escena.cola.reintentos[0][0] == primero  # sin texto: se vuelve a pedir
    assert escena.cola.guardados[segundo][2] is False  # la revisión falló: no se borra
    assert escena.cola.descartados == [] and len(escena.cuenta.objetos) == 2


def test_rqf13_si_ya_estaba_verificado_solo_se_borra_sin_preguntar_a_la_ia(tmp_path: Path) -> None:
    escena = Escena()
    audio = escena.poner("audio", "voz.wav", _wav(1), tmp_path, descartar=True)
    escena.correr()
    assert escena.cola.descartados == [audio] and escena.ia.pedidos == []


def test_rqf13_si_la_nube_falla_al_borrar_se_reintenta(tmp_path: Path) -> None:
    escena = Escena()
    audio = escena.poner("audio", "voz.wav", _wav(1), tmp_path, descartar=True)
    escena.cuenta.caida = True
    escena.correr()
    assert escena.cola.descartados == [] and escena.cola.reintentos[0][0] == audio


def test_rnf30_lo_de_un_espacio_sensible_no_sale_de_aqui(tmp_path: Path) -> None:
    escena = Escena()
    audio = escena.poner("audio", "voz.wav", _wav(1), tmp_path, sensible=True)
    escena.correr()
    assert escena.cola.cerrados[audio] == ("omitida", "sensible")
    assert escena.ia.pedidos == [] and escena.cuenta.objetos


def test_rqf07_fotos_pdf_y_documentos(tmp_path: Path) -> None:
    escena = Escena(
        Respuesta({"descripcion": "Un cuadro rojo", "texto": "ALTO"}, True),
        Respuesta({"resumen": "Acta", "texto": "[página 1] acta"}, True),
        Respuesta({"resumen": "Notas del curso"}, True),
    )
    foto = escena.poner("imagen", "f.jpg", b"\xff\xd8\xff ficticia", tmp_path)
    pdf = escena.poner("pdf", "a.pdf", b"%PDF ficticio", tmp_path)
    word = escena.poner("word", "n.docx", b"texto de prueba", tmp_path)
    escena.correr()
    assert escena.cola.guardados[foto][:2] == ("Un cuadro rojo", "ALTO")
    assert escena.cola.guardados[pdf][:2] == ("Acta", "[página 1] acta")
    assert escena.cola.guardados[word][:2] == ("Notas del curso", "texto de prueba")
    assert [mime for _, mime, _ in escena.ia.pedidos] == ["image/jpeg", "application/pdf", ""]
    assert "texto de prueba" in escena.ia.pedidos[2][2]  # va delimitado en la instrucción
    assert "Listo" in escena.canal.textos("100")[-1]


def test_rqf07_un_pdf_largo_que_no_cabe_entero_se_queda_con_el_resumen(tmp_path: Path) -> None:
    escena = Escena(Respuesta({}, False), Respuesta({"resumen": "Un manual largo"}, True))
    pdf = escena.poner("pdf", "a.pdf", b"%PDF ficticio", tmp_path)
    escena.correr()
    assert escena.cola.guardados[pdf][:2] == ("Un manual largo", "")


def test_rqf13_lo_temporal_se_reintenta_y_lo_permanente_no(tmp_path: Path) -> None:
    escena = Escena(ErrorDeIA("429", True), ErrorDeIA("400", False))
    primero = escena.poner("imagen", "a.jpg", b"\xff\xd8\xff a", tmp_path)
    segundo = escena.poner("imagen", "b.jpg", b"\xff\xd8\xff b", tmp_path)
    escena.correr()
    archivo, cuando, motivo = escena.cola.reintentos[0]
    assert (archivo, motivo) == (primero, "429")
    assert cuando == escena.reloj.ahora() + timedelta(minutes=1)
    assert escena.cola.cerrados[segundo] == ("fallida", "400")


def test_rqf10_un_formato_que_la_ia_no_admite_o_un_documento_roto(tmp_path: Path) -> None:
    escena = Escena()
    gif = escena.poner("imagen", "a.gif", b"GIF89a ficticio", tmp_path)
    roto = escena.poner("texto", "a.txt", b"\xff\xfe\xff", tmp_path)  # el lector falla
    escena.correr()
    assert escena.cola.cerrados[gif] == ("omitida", "formato")
    assert escena.cola.cerrados[roto] == ("fallida", "ilegible")


def test_rnf30_si_se_marca_sensible_a_mitad_no_se_envia_nada_mas(tmp_path: Path) -> None:
    escena = Escena(_segmentos())  # la primera escucha; después se marca sensible
    escena.cola.permitidos = 1
    audio = escena.poner("audio", "voz.wav", _wav(10), tmp_path)
    escena.correr()
    assert escena.cola.cerrados[audio] == ("omitida", "sensible")
    assert len(escena.ia.pedidos) == 1 and escena.cuenta.objetos
    assert escena.cola.descartados == []


def test_rqf13_un_archivo_que_siempre_falla_deja_de_intentarse(tmp_path: Path) -> None:
    escena = Escena()
    foto = escena.poner("imagen", "a.jpg", b"\xff\xd8\xff a", tmp_path, intentos=16)
    audio = escena.poner("audio", "v.wav", _wav(1), tmp_path, intentos=40, descartar=True)
    escena.correr()
    assert escena.cola.cerrados[foto] == ("fallida", "demasiados intentos")
    assert escena.ia.pedidos == [] and escena.cola.descartados == [audio]  # borrar sí termina


def _zip(**partes: bytes) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as paquete:
        for nombre, datos in partes.items():
            paquete.writestr(nombre.replace("__", "."), datos)
    return salida.getvalue()


def test_rqf07_de_un_zip_se_entiende_cada_archivo_y_no_se_borra_nada(tmp_path: Path) -> None:
    escena = Escena(
        _segmentos(),
        Respuesta({"descripcion": "Un cuadro rojo", "texto": ""}, True),
        Respuesta({"resumen": "Apuntes"}, True),
    )
    contenido = _zip(
        voz__wav=_wav(9),
        foto__jpg=b"\xff\xd8\xff ficticia",
        notas__txt=b"texto de prueba",
        raro__bin=b"0",
    )
    comprimido = escena.poner("zip", "curso.zip", contenido, tmp_path)
    escena.correr()
    resumen, texto, descartar, _ = escena.cola.guardados[comprimido]
    assert resumen == "4 archivos: voz.wav, foto.jpg, notas.txt, raro.bin"
    for dicho in ("## voz.wav", "reunión del taller", "Un cuadro rojo", "texto de prueba"):
        assert dicho in texto
    assert descartar is False and escena.cuenta.objetos
    dentro = dict(escena.cola.de_dentro[comprimido])  # RQF-12: cada uno, por su cuenta
    assert list(dentro) == ["voz.wav", "foto.jpg", "notas.txt", "raro.bin"]
    assert dentro["notas.txt"] == "texto de prueba" and dentro["raro.bin"] == ""
    assert "Listo" in escena.canal.textos("100")[-1]


def test_rqf10_un_zip_roto_o_excesivo_no_se_reintenta(tmp_path: Path) -> None:
    escena = Escena()
    roto = escena.poner("zip", "a.zip", b"PK no es un zip", tmp_path)
    escena.correr()
    assert escena.cola.cerrados[roto] == ("fallida", "ilegible")


def test_rqf10_un_archivo_malo_o_enorme_dentro_del_zip_no_echa_a_perder_el_resto(
    tmp_path: Path,
) -> None:
    escena = Escena(ErrorDeIA("400", False))
    contenido = _zip(
        rota__jpg=b"\xff\xd8\xff rota",
        enorme__jpg=b"\xff\xd8\xff" + bytes(21 * 1024 * 1024),
        notas__txt=b"texto de prueba",
    )
    comprimido = escena.poner("zip", "a.zip", contenido, tmp_path)
    escena.correr()
    assert "texto de prueba" in escena.cola.guardados[comprimido][1]
    assert len(escena.ia.pedidos) == 1  # la enorme no se envía


def test_rqf07_un_texto_corto_es_su_propio_resumen_y_no_gasta_cupo(tmp_path: Path) -> None:
    escena = Escena(Respuesta({"resumen": "Largo"}, True))
    corto = escena.poner("texto", "n.txt", b"comprar tiza", tmp_path)
    largo = escena.poner("texto", "m.txt", b"palabra " * 60, tmp_path)
    escena.correr()
    assert escena.cola.guardados[corto][:2] == ("comprar tiza", "comprar tiza")
    assert escena.cola.guardados[largo][0] == "Largo" and len(escena.ia.pedidos) == 1


def _grande(cabecera: bytes) -> bytes:
    return cabecera + b"\0" * (21 * 1024 * 1024)


def test_rqf84_un_audio_grande_se_sube_en_vez_de_omitirlo_y_luego_se_borra_alla(
    tmp_path: Path,
) -> None:
    escena = Escena(_segmentos())
    audio = escena.poner("audio", "largo.mp3", _grande(b"ID3"), tmp_path)
    escena.correr()
    assert escena.cola.guardados[audio][1].startswith("[00:00] la reunión")
    assert escena.ia.subidos == ["audio/mp3"] and escena.ia.olvidados == 1
    assert not escena.cola.cerrados


def test_rqf84_un_pdf_grande_con_texto_solo_pide_el_resumen(tmp_path: Path) -> None:
    escena = Escena(Respuesta({"resumen": "un informe"}, True, 10))
    escena.leido = "[página 1] " + "palabra " * 40
    pdf = escena.poner("pdf", "informe.pdf", _grande(b"%PDF"), tmp_path)
    escena.correr()
    assert escena.cola.guardados[pdf][0] == "un informe"
    assert escena.cola.guardados[pdf][1].startswith("[página 1] palabra")
    assert [mime for _, mime, _ in escena.ia.pedidos] == [""] and not escena.ia.subidos


def test_rqf84_un_pdf_grande_escaneado_se_lee_por_tramos(tmp_path: Path) -> None:
    def tramo(n: int) -> Respuesta:
        return Respuesta({"resumen": f"tramo {n}", "texto": f"texto {n}"}, True, 10)

    escena = Escena(tramo(1), tramo(2))
    escena.tramos = [("páginas 1-5", b"%PDF-uno"), ("páginas 6-9", b"%PDF-dos")]
    escena.leido = ""
    pdf = escena.poner("pdf", "escaneado.pdf", _grande(b"%PDF"), tmp_path)
    escena.correr()
    resumen, texto, _, _ = escena.cola.guardados[pdf]
    assert resumen == "tramo 1" and "texto 1" in texto and "texto 2" in texto
    assert "páginas 6-9" in texto
