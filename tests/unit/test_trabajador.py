"""RQF-02, RQF-13, RQF-14: "Recibido" solo con las copias hechas, y reintentos sin sondeo."""

import asyncio
import io
import zipfile
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen
from rag.dominio.mensaje import Adjunto, Filas
from rag.dominio.tarea import Tanda, Tarea
from rag.puertos.bandeja import Uso
from rag.puertos.canal import ErrorDeCanal
from rag.trabajadores.conservacion import Trabajador
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import CanalFalso, RelojFalso

JPEG = b"\xff\xd8\xff\xe0"


class ColaFalsa:
    def __init__(self, reloj: RelojFalso) -> None:
        self.reloj = reloj
        self.todas: dict[UUID, Tarea] = {}
        self.pendientes: list[tuple[datetime, Tarea]] = []
        self.hechas: list[UUID] = []
        self.fallidas: set[UUID] = set()
        self.aviso: str | None = None
        self.consultas = 0
        self.tanda_id = uuid7()
        self.espacio_id = uuid7()
        self.rechazadas: dict[UUID, str] = {}
        self.confirmado = 0
        self.tamano = 1000
        self.umbral = 0
        self.etiqueta = ""

    def agregar(
        self,
        nombre: str = "foto.jpg",
        copias: int | None = 2,
        tipo: str = "foto",
        referencia: str = "ref",
        tamano: int = 4,
        maximo: int = 20 * 1024 * 1024,
    ) -> Tarea:
        adjunto = Adjunto(tipo, referencia, nombre, tamano, tipo == "foto")
        tarea = Tarea(
            uuid7(), self.espacio_id, "100", "usuario:1", adjunto, 0, self.tanda_id, copias, maximo
        )
        self.todas[tarea.id] = tarea
        self.pendientes.append((self.reloj.ahora(), tarea))
        return tarea

    async def tomar(self, ahora: datetime) -> Tarea | None:
        self.consultas += 1
        for indice, (cuando, tarea) in enumerate(self.pendientes):
            if cuando <= ahora:
                del self.pendientes[indice]
                return replace(tarea, intentos=tarea.intentos + 1)
        return None

    async def rechazar(self, tarea: Tarea, motivo: str) -> None:
        self.rechazadas[tarea.id] = motivo

    async def uso(self, tarea: Tarea) -> Uso:
        return Uso(self.confirmado, self.tamano, self.umbral)

    async def anotar_umbral(self, tarea: Tarea, umbral: int) -> None:
        self.umbral = umbral

    async def terminar(self, tarea: Tarea, archivo_id: UUID) -> None:
        self.confirmado += tarea.adjunto.tamano * (tarea.copias or 1)
        self.hechas.append(tarea.id)
        self.fallidas.discard(tarea.id)

    async def reintentar(self, tarea: Tarea, cuando: datetime, error: str) -> None:
        self.fallidas.add(tarea.id)
        self.pendientes.append((cuando, tarea))

    async def tanda(self, tarea: Tarea, hecha: bool) -> Tanda:
        listas = set(self.hechas) | ({tarea.id} if hecha else set())
        fallan = self.fallidas - listas
        fuera = set(self.rechazadas)
        return Tanda(
            self.aviso,
            tuple((self.todas[i].adjunto.tipo, self.todas[i].adjunto.nombre) for i in listas),
            len(self.todas) - len(listas) - len(fallan) - len(fuera),
            tuple(self.todas[i].adjunto.nombre for i in fallan),
            tuple((self.todas[i].adjunto.nombre, self.rechazadas[i]) for i in fuera),
            self.etiqueta,
        )

    async def anotar_aviso(self, tarea: Tarea, mensaje_id: str) -> None:
        self.aviso = mensaje_id

    async def proxima(self) -> datetime | None:
        return min((cuando for cuando, _ in self.pendientes), default=None)


class Escena:
    def __init__(self) -> None:
        self.reloj = RelojFalso()
        self.canal = CanalFalso()
        self.canal.archivos["ref"] = JPEG + b"hola"
        self.cuentas = [CuentaFalsa("a", "uno"), CuentaFalsa("b", "dos")]
        almacen = Almacen(self.cuentas, CifradorAesGcm(bytes(32)), RepositorioFalso())
        self.cola = ColaFalsa(self.reloj)
        self.trabajador = Trabajador(self.cola, almacen, self.canal, self.reloj)

    def procesar(self) -> None:
        asyncio.run(self.trabajador.procesar_pendientes())

    def aviso(self) -> str:
        """Lo que se ve ahora en el único aviso de la tanda."""
        return self.canal.editados[-1][1] if self.canal.editados else self.canal.textos("100")[-1]


def test_rqf02_un_solo_aviso_por_tanda_y_guardado_al_final() -> None:
    escena = Escena()
    escena.cola.agregar("foto_1.jpg")
    escena.cola.agregar("foto_2.jpg")
    escena.procesar()
    assert len(escena.canal.textos("100")) == 1
    assert escena.canal.textos("100")[0] == "⏳ Guardando 2 archivos…"
    assert escena.aviso() == "✅ Guardado: 2 fotos"
    assert escena.canal.botones["100"] == ["arch:t:0"]
    assert [len(cuenta.objetos) for cuenta in escena.cuentas] == [1, 1]


def test_adr022_respeta_las_copias_del_espacio() -> None:
    escena = Escena()
    escena.cola.agregar(copias=1)
    escena.procesar()
    assert sum(len(cuenta.objetos) for cuenta in escena.cuentas) == 1


def test_rqf13_sin_copias_no_dice_guardado_y_reintenta_con_espera_creciente() -> None:
    escena = Escena()
    escena.cuentas[1].caida = True
    escena.cola.agregar()
    esperas = []
    for _ in range(6):
        escena.procesar()
        cuando = asyncio.run(escena.cola.proxima())
        assert cuando is not None
        esperas.append(cuando - escena.reloj.ahora())
        escena.reloj.hora = cuando
    assert esperas == [timedelta(minutes=m) for m in (1, 5, 15, 60, 360, 360)]
    assert len(escena.canal.textos("100")) == 1  # RQF-14: se avisa sin repetir mensajes
    assert "reintentar" in escena.aviso() and "Guardado" not in escena.aviso()
    escena.cuentas[1].caida = False
    escena.procesar()
    assert escena.aviso() == "✅ Guardado: 1 foto"


def test_si_no_se_puede_confirmar_la_tarea_queda_para_despues() -> None:
    escena = Escena()
    escena.cola.agregar()
    escena.canal.caido = False
    descargar = escena.canal.descargar

    async def y_se_cae(adjunto: Adjunto, destino: Path) -> None:
        await descargar(adjunto, destino)
        escena.canal.caido = True

    escena.canal.descargar = y_se_cae  # type: ignore[method-assign]
    escena.procesar()
    assert escena.cola.hechas == []
    assert len(escena.cola.pendientes) == 1


def test_si_borraron_el_aviso_se_envia_otro() -> None:
    escena = Escena()
    escena.cola.agregar()
    escena.cola.aviso = "99"

    editar = escena.canal.editar

    async def el_99_ya_no_esta(conversacion: str, mensaje_id: str, texto: str, b: Filas) -> None:
        if mensaje_id == "99":
            raise ErrorDeCanal("el mensaje ya no está")
        await editar(conversacion, mensaje_id, texto, b)

    escena.canal.editar = el_99_ya_no_esta  # type: ignore[assignment,method-assign]
    escena.procesar()
    assert len(escena.canal.textos("100")) == 1
    assert escena.cola.aviso == "1" and escena.aviso() == "✅ Guardado: 1 foto"


def test_en_reposo_no_vuelve_a_consultar_hasta_que_lo_despiertan() -> None:
    escena = Escena()

    async def correr() -> tuple[int, int]:
        tarea = asyncio.create_task(escena.trabajador.ejecutar())
        await asyncio.sleep(0.05)
        en_reposo = escena.cola.consultas
        escena.cola.agregar()
        escena.trabajador.despertar()
        for _ in range(200):
            if escena.cola.hechas:
                break
            await asyncio.sleep(0.01)
        tarea.cancel()
        return en_reposo, len(escena.cola.hechas)

    assert asyncio.run(correr()) == (1, 1)


def _docx() -> bytes:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as z:
        z.writestr("[Content_Types].xml", "<x/>")
        z.writestr("word/document.xml", "<w/>")
    return memoria.getvalue()


def test_rqf55_un_exe_con_nombre_pdf_se_rechaza_y_no_se_guarda() -> None:
    escena = Escena()
    escena.canal.archivos["falso"] = b"MZ\x90\x00\x03\x00 programa"
    tarea = escena.cola.agregar("informe.pdf", tipo="documento", referencia="falso")
    escena.procesar()
    assert escena.cola.rechazadas == {tarea.id: "tipo"} and escena.cola.hechas == []
    assert sum(len(c.objetos) for c in escena.cuentas) == 0
    assert "informe.pdf" in escena.aviso() and "no coincide con su tipo" in escena.aviso()
    assert escena.cola.pendientes == []  # un rechazo no se reintenta


def test_rqf55_un_video_con_nombre_de_foto_se_rechaza() -> None:
    escena = Escena()
    escena.canal.archivos["v"] = b"\x00\x00\x00\x20ftypisom0000"
    escena.cola.agregar("foto.jpg", referencia="v")
    escena.procesar()
    assert list(escena.cola.rechazadas.values()) == ["tipo"]


def test_rqf55_un_docx_y_un_doc_antiguo_se_aceptan_como_word() -> None:
    escena = Escena()
    escena.canal.archivos["nuevo"] = _docx()
    escena.canal.archivos["viejo"] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 resto"
    escena.cola.agregar("a.docx", tipo="documento", referencia="nuevo")
    escena.cola.agregar("b.doc", tipo="documento", referencia="viejo")
    escena.procesar()
    assert escena.cola.rechazadas == {} and len(escena.cola.hechas) == 2


def test_rqf54_el_tamano_real_sobre_el_maximo_se_rechaza() -> None:
    escena = Escena()
    escena.canal.archivos["g"] = b"%PDF-1.7 " + bytes(100)
    escena.cola.agregar("grande.pdf", tipo="documento", referencia="g", tamano=1, maximo=50)
    escena.procesar()
    assert list(escena.cola.rechazadas.values()) == ["tamano"]
    assert "pasa del máximo" in escena.aviso()


def test_rqf57_avisa_una_vez_al_80_y_otra_al_95() -> None:
    escena = Escena()  # el espacio tiene 1000 y ya hay 500 guardados
    escena.cola.confirmado = 500
    for tamano in (200, 100, 20, 5):  # 700, 800 (80 %), 820, 825
        escena.cola.agregar(f"f{tamano}.jpg", copias=1, tamano=tamano)
    escena.procesar()
    avisos = [t for _, t in escena.canal.enviados if "Tu espacio va por" in t]
    assert len(avisos) == 1 and avisos[0].startswith("⚠️ Tu espacio va por el 80 %")
    escena.cola.agregar("g.jpg", copias=1, tamano=130)  # 955: cruza el 95 %
    escena.procesar()
    avisos = [t for _, t in escena.canal.enviados if "Tu espacio va por" in t]
    assert [a[len("⚠️ Tu espacio va por el ") :][:4] for a in avisos] == ["80 %", "95 %"]
    escena.cola.agregar("h.jpg", copias=1, tamano=10)  # 965: ya se avisó el 95 %
    escena.procesar()
    assert len([t for _, t in escena.canal.enviados if "Tu espacio va por" in t]) == 2


def test_rqf53_el_aviso_de_la_tanda_dice_el_espacio_cuando_hay_mas_de_uno() -> None:
    escena = Escena()
    escena.cola.etiqueta = "📂 Estudio\n"
    escena.cola.agregar("a.jpg", copias=1)
    escena.procesar()
    assert escena.aviso().startswith("📂 Estudio\n✅ Guardado")


def test_rqf02_una_nota_se_guarda_con_su_texto_sin_pedirselo_al_canal() -> None:
    escena = Escena()
    texto = "GIF8 no es una imagen: es como empieza esta nota"  # nada de adivinar el tipo
    tarea = escena.cola.agregar("n.txt", 1, "nota", texto, len(texto.encode()))
    escena.procesar()
    assert escena.cola.hechas == [tarea.id] and escena.cola.rechazadas == {}
    assert "1 nota" in escena.aviso()
