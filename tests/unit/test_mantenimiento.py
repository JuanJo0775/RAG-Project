"""RQF-65, AC-04, AC-15: la depuración borra las nubes primero y las filas después."""

# ruff: noqa: SLF001 - los dobles de prueba se siembran por dentro
import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.mantenimiento import Mantenimiento
from rag.dominio.archivo import Copia
from rag.puertos.depuracion import PorDepurar
from rag.puertos.mantenimiento import Ajuste, Vencido
from tests.unit.dobles import CuentaFalsa
from tests.unit.dobles import RepositorioFalso as ArchivosFalsos
from tests.unit.dobles_canal import RelojFalso

AHORA = datetime(2026, 12, 11, 12, tzinfo=UTC)


class RepositorioFalso:
    def __init__(self) -> None:
        self.por_depurar: list[Vencido] = []
        self.objetos: dict[UUID, tuple[tuple[str, str], ...]] = {}
        self.bitacora: list[str] = []
        self.acepta = True
        self.ajustes: list[Ajuste] = []
        self.cerrados: list[UUID] = []
        self.fallidos: list[tuple[UUID, datetime]] = []
        self.quitadas: list[tuple[UUID, str]] = []
        self.cancelados: set[UUID] = set()
        self.cabe = True

    async def originales_por_depurar(self) -> list[PorDepurar]:
        return []

    async def cerrar_depuracion(self, pedido: PorDepurar) -> bool:
        return False

    async def vencidos(self, ahora: datetime) -> list[Vencido]:
        return [v for v in self.por_depurar if v.cuando <= ahora]

    async def objetos_de(self, espacio_id: UUID) -> tuple[tuple[str, str], ...]:
        return self.objetos.get(espacio_id, ())

    async def borrar_filas(
        self, espacio_id: UUID, entero: bool, objetos: tuple[tuple[str, str], ...]
    ) -> bool:
        self.bitacora.append(f"filas:{espacio_id}")
        if self.acepta:
            self.por_depurar = [v for v in self.por_depurar if v.espacio_id != espacio_id]
        return self.acepta

    async def proxima(self) -> datetime | None:
        return min((v.cuando for v in self.por_depurar), default=None)

    async def ajustes_pendientes(self, ahora: datetime) -> list[Ajuste]:
        return [a for a in self.ajustes if a.id not in self.cerrados]

    async def cerrar_ajuste(self, ajuste_id: UUID) -> None:
        self.cerrados.append(ajuste_id)

    async def fallar_ajuste(self, ajuste_id: UUID, error: str, no_antes_de: datetime) -> None:
        self.fallidos.append((ajuste_id, no_antes_de))

    async def ajuste_vigente(self, ajuste_id: UUID) -> bool:
        return ajuste_id not in self.cancelados

    async def cabe_reponer(self, espacio_id: UUID, archivo_id: UUID) -> bool:
        return self.cabe

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        self.quitadas.append((archivo_id, cuenta))


class CuentaConBitacora(CuentaFalsa):
    def __init__(self, nombre: str, bitacora: list[str]) -> None:
        super().__init__(nombre, nombre)
        self.bitacora = bitacora

    async def borrar(self, objeto: str) -> None:
        self.bitacora.append(f"objeto:{self.nombre}:{objeto}")
        await super().borrar(objeto)


def _armar(
    cuando: datetime = AHORA, archivos: ArchivosFalsos | None = None
) -> tuple[Mantenimiento, RepositorioFalso, UUID, list[CuentaConBitacora]]:
    repositorio = RepositorioFalso()
    cuentas = [
        CuentaConBitacora("a", repositorio.bitacora),
        CuentaConBitacora("b", repositorio.bitacora),
    ]
    espacio = uuid7()
    repositorio.por_depurar = [Vencido(espacio, True, cuando)]
    repositorio.objetos[espacio] = (("a", "o1"), ("b", "o1"), ("a", "o2"))
    reloj = RelojFalso()
    reloj.hora = AHORA
    archivos = archivos or ArchivosFalsos()
    almacen = Almacen(cuentas, CifradorAesGcm(bytes(32)), archivos)
    servicio = Mantenimiento(repositorio, cuentas, reloj, almacen, archivos)
    return servicio, repositorio, espacio, cuentas


def test_rqf65_depurar_borra_objetos_y_luego_filas() -> None:
    servicio, repositorio, espacio, _ = _armar()
    assert asyncio.run(servicio.depurar()) == 1
    assert repositorio.bitacora == [
        "objeto:a:o1",
        "objeto:b:o1",
        "objeto:a:o2",
        f"filas:{espacio}",
    ]


def test_rqf65_si_una_nube_falla_no_se_borran_las_filas_y_se_reintenta() -> None:
    servicio, repositorio, _, cuentas = _armar()
    cuentas[1].caida = True
    assert asyncio.run(servicio.depurar()) == 0
    assert not any(linea.startswith("filas:") for linea in repositorio.bitacora)
    assert len(repositorio.por_depurar) == 1  # sigue pendiente
    cuentas[1].caida = False
    assert asyncio.run(servicio.depurar()) == 1
    assert repositorio.por_depurar == []


def test_rqf65_una_cuenta_desconocida_no_permite_borrar_las_filas() -> None:
    servicio, repositorio, espacio, _ = _armar()
    repositorio.objetos[espacio] = (("zzz", "o9"),)
    assert asyncio.run(servicio.depurar()) == 0
    assert not any(linea.startswith("filas:") for linea in repositorio.bitacora)


def test_rqf65_no_depura_lo_que_aun_no_vence() -> None:
    servicio, repositorio, _, _ = _armar(cuando=AHORA + timedelta(days=1))
    assert asyncio.run(servicio.depurar()) == 0
    assert repositorio.bitacora == []
    assert asyncio.run(servicio.proxima()) == AHORA + timedelta(days=1)


def test_rqf65_si_las_filas_cambiaron_entre_tanto_no_cuenta_como_hecho() -> None:
    servicio, repositorio, _, _ = _armar()
    repositorio.acepta = False  # apareció una copia nueva: se vuelve a intentar luego
    assert asyncio.run(servicio.depurar()) == 0
    assert len(repositorio.por_depurar) == 1


def await_anotar(archivos: ArchivosFalsos, archivo: UUID, copia: Copia) -> None:
    asyncio.run(archivos.anotar_copia(uuid7(), archivo, copia))


def _con_un_archivo(
    copias: int,
) -> tuple[Mantenimiento, RepositorioFalso, ArchivosFalsos, UUID, UUID, list[CuentaConBitacora]]:
    archivos = ArchivosFalsos()
    servicio, repositorio, espacio, cuentas = _armar(archivos=archivos)
    repositorio.por_depurar = []
    archivo = uuid7()
    objeto = b"cifrado"
    huella = hashlib.sha256(objeto).hexdigest()
    for cuenta in cuentas[:copias]:
        cuenta.objetos["obj"] = objeto
        await_anotar(archivos, archivo, Copia(cuenta.nombre, "obj", huella, 7))
    return servicio, repositorio, archivos, espacio, archivo, cuentas


def test_rqf61_reponer_crea_la_segunda_copia_verificada_en_otro_proveedor() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(1)
    ajuste = Ajuste(uuid7(), espacio, archivo, "reponer", 0)
    repositorio.ajustes = [ajuste]
    assert asyncio.run(servicio.ajustar_copias()) == 1
    copias = archivos._copias[archivo]
    assert [c.cuenta for c in copias] == ["a", "b"] and cuentas[1].objetos["obj"] == b"cifrado"
    assert repositorio.cerrados == [ajuste.id]


def test_rqf61_reponer_no_cuenta_una_copia_que_no_coincide() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(1)
    cuentas[1].corrompe = True  # lo que baja no es lo que subió
    ajuste = Ajuste(uuid7(), espacio, archivo, "reponer", 0)
    repositorio.ajustes = [ajuste]
    assert asyncio.run(servicio.ajustar_copias()) == 0
    assert len(archivos._copias[archivo]) == 1 and repositorio.cerrados == []
    assert [a for a, _ in repositorio.fallidos] == [ajuste.id]
    assert repositorio.fallidos[0][1] > AHORA  # se reintenta más tarde


def test_rqf61_reponer_con_la_cuenta_caida_se_reintenta() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(1)
    cuentas[1].caida = True
    repositorio.ajustes = [Ajuste(uuid7(), espacio, archivo, "reponer", 1)]
    assert asyncio.run(servicio.ajustar_copias()) == 0 and len(repositorio.fallidos) == 1
    cuentas[1].caida = False
    assert asyncio.run(servicio.ajustar_copias()) == 1


def test_rqf61_retirar_borra_el_objeto_sobrante_y_su_fila_y_conserva_una() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(2)
    ajuste = Ajuste(uuid7(), espacio, archivo, "retirar", 0)
    repositorio.ajustes = [ajuste]
    assert asyncio.run(servicio.ajustar_copias()) == 1
    assert repositorio.quitadas == [(archivo, "b")]  # la primera se queda
    assert "obj" in cuentas[0].objetos and "obj" not in cuentas[1].objetos
    assert repositorio.cerrados == [ajuste.id]


def test_rqf61_un_ajuste_ya_cumplido_se_cierra_sin_tocar_nada() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(2)
    ajuste = Ajuste(uuid7(), espacio, archivo, "reponer", 0)  # ya tiene dos copias
    repositorio.ajustes = [ajuste]
    assert asyncio.run(servicio.ajustar_copias()) == 1
    assert cuentas[0].subidas == cuentas[1].subidas == 0 and repositorio.cerrados == [ajuste.id]


def test_rqf61_reponer_no_copia_lo_que_ya_esta_danado_en_la_nube_de_origen() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(1)
    cuentas[0].corrompe = True  # la única copia buena ya no lo es
    repositorio.ajustes = [Ajuste(uuid7(), espacio, archivo, "reponer", 0)]
    assert asyncio.run(servicio.ajustar_copias()) == 0
    assert cuentas[1].subidas == 0 and len(archivos._copias[archivo]) == 1


def test_rqf61_retirar_conserva_la_copia_que_si_esta_sana() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(2)
    cuentas[0].corrompe = True  # la primera, la «más antigua», ya no sirve
    repositorio.ajustes = [Ajuste(uuid7(), espacio, archivo, "retirar", 0)]
    assert asyncio.run(servicio.ajustar_copias()) == 1
    assert repositorio.quitadas == [(archivo, "a")]  # se borra la dañada, no la sana
    assert "obj" in cuentas[1].objetos


def test_rqf61_retirar_no_borra_nada_si_ninguna_copia_esta_sana() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(2)
    cuentas[0].corrompe = cuentas[1].corrompe = True
    repositorio.ajustes = [Ajuste(uuid7(), espacio, archivo, "retirar", 0)]
    assert asyncio.run(servicio.ajustar_copias()) == 0
    assert repositorio.quitadas == [] and len(repositorio.fallidos) == 1
    assert "obj" in cuentas[0].objetos and "obj" in cuentas[1].objetos


def test_rqf61_un_ajuste_cancelado_a_ultima_hora_no_borra_nada() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(2)
    ajuste = Ajuste(uuid7(), espacio, archivo, "retirar", 0)
    repositorio.ajustes = [ajuste]
    repositorio.cancelados = {ajuste.id}  # la persona volvió a doble copia
    assert asyncio.run(servicio.ajustar_copias()) == 0
    assert repositorio.quitadas == [] and "obj" in cuentas[1].objetos


def test_rqf61_reponer_se_pospone_si_ya_no_cabe_en_el_espacio() -> None:
    servicio, repositorio, archivos, espacio, archivo, cuentas = _con_un_archivo(1)
    repositorio.cabe = False  # entre tanto el espacio se llenó con otros envíos
    repositorio.ajustes = [Ajuste(uuid7(), espacio, archivo, "reponer", 0)]
    assert asyncio.run(servicio.ajustar_copias()) == 0
    assert cuentas[1].subidas == 0 and len(repositorio.fallidos) == 1
