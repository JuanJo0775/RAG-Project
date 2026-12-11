"""RQF-02, RQF-13, RQF-14: "Recibido" solo con las copias hechas, y reintentos sin sondeo."""

import asyncio
from datetime import datetime, timedelta
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen
from rag.dominio.mensaje import Adjunto
from rag.dominio.tarea import Tarea
from rag.trabajadores.conservacion import Trabajador
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import CanalFalso, RelojFalso


class ColaFalsa:
    def __init__(self, reloj: RelojFalso) -> None:
        self.reloj = reloj
        self.pendientes: list[tuple[datetime, Tarea]] = []
        self.hechas: list[UUID] = []
        self.consultas = 0

    def agregar(self, nombre: str = "foto.jpg") -> Tarea:
        adjunto = Adjunto("foto", "ref", nombre, 4, True)
        tarea = Tarea(uuid7(), uuid7(), "100", "usuario:1", adjunto, 0)
        self.pendientes.append((self.reloj.ahora(), tarea))
        return tarea

    async def tomar(self, ahora: datetime) -> Tarea | None:
        self.consultas += 1
        for indice, (cuando, tarea) in enumerate(self.pendientes):
            if cuando <= ahora:
                del self.pendientes[indice]
                return Tarea(**{**tarea.__dict__, "intentos": tarea.intentos + 1})
        return None

    async def terminar(self, tarea: Tarea, archivo_id: UUID) -> None:
        self.hechas.append(tarea.id)

    async def reintentar(self, tarea: Tarea, cuando: datetime, error: str) -> None:
        self.pendientes.append((cuando, tarea))

    async def proxima(self) -> datetime | None:
        return min((cuando for cuando, _ in self.pendientes), default=None)


class Escena:
    def __init__(self) -> None:
        self.reloj = RelojFalso()
        self.canal = CanalFalso()
        self.canal.archivos["ref"] = b"hola"
        self.cuentas = [CuentaFalsa("a", "uno"), CuentaFalsa("b", "dos")]
        almacen = Almacen(self.cuentas, CifradorAesGcm(bytes(32)), RepositorioFalso(), copias=2)
        self.cola = ColaFalsa(self.reloj)
        self.trabajador = Trabajador(self.cola, almacen, self.canal, self.reloj)

    def procesar(self) -> None:
        asyncio.run(self.trabajador.procesar_pendientes())


def test_rqf02_confirma_recibido_con_las_dos_copias_hechas() -> None:
    escena = Escena()
    tarea = escena.cola.agregar()
    escena.procesar()
    assert [len(cuenta.objetos) for cuenta in escena.cuentas] == [1, 1]
    assert escena.cola.hechas == [tarea.id]
    assert escena.canal.textos("100") == ["Recibido: foto.jpg"]


def test_rqf13_sin_dos_copias_no_dice_recibido_y_reintenta_con_espera_creciente() -> None:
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
    avisos = escena.canal.textos("100")
    assert len(avisos) == 1 and "reintentar" in avisos[0]  # RQF-14: se avisa una vez
    escena.cuentas[1].caida = False
    escena.procesar()
    assert escena.canal.textos("100")[-1] == "Recibido: foto.jpg"


def test_si_no_se_puede_confirmar_la_tarea_queda_para_despues() -> None:
    escena = Escena()
    escena.cola.agregar()
    enviar = escena.canal.enviar

    async def sin_envio(conversacion: str, texto: str) -> None:
        escena.canal.caido = True
        await enviar(conversacion, texto)

    escena.canal.enviar = sin_envio  # type: ignore[method-assign]
    escena.procesar()
    assert escena.cola.hechas == []
    assert len(escena.cola.pendientes) == 1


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
