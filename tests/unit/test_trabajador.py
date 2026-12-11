"""RQF-02, RQF-13, RQF-14: "Recibido" solo con las copias hechas, y reintentos sin sondeo."""

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen
from rag.dominio.mensaje import Adjunto, Filas
from rag.dominio.tarea import Tanda, Tarea
from rag.puertos.canal import ErrorDeCanal
from rag.trabajadores.conservacion import Trabajador
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import CanalFalso, RelojFalso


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

    def agregar(self, nombre: str = "foto.jpg", copias: int | None = 2) -> Tarea:
        adjunto = Adjunto("foto", "ref", nombre, 4, True)
        tarea = Tarea(
            uuid7(), self.espacio_id, "100", "usuario:1", adjunto, 0, self.tanda_id, copias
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

    async def terminar(self, tarea: Tarea, archivo_id: UUID) -> None:
        self.hechas.append(tarea.id)
        self.fallidas.discard(tarea.id)

    async def reintentar(self, tarea: Tarea, cuando: datetime, error: str) -> None:
        self.fallidas.add(tarea.id)
        self.pendientes.append((cuando, tarea))

    async def tanda(self, tarea: Tarea, hecha: bool) -> Tanda:
        listas = set(self.hechas) | ({tarea.id} if hecha else set())
        fallan = self.fallidas - listas
        return Tanda(
            self.aviso,
            tuple((self.todas[i].adjunto.tipo, self.todas[i].adjunto.nombre) for i in listas),
            len(self.todas) - len(listas) - len(fallan),
            tuple(self.todas[i].adjunto.nombre for i in fallan),
        )

    async def anotar_aviso(self, tarea: Tarea, mensaje_id: str) -> None:
        self.aviso = mensaje_id

    async def proxima(self) -> datetime | None:
        return min((cuando for cuando, _ in self.pendientes), default=None)


class Escena:
    def __init__(self) -> None:
        self.reloj = RelojFalso()
        self.canal = CanalFalso()
        self.canal.archivos["ref"] = b"hola"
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
