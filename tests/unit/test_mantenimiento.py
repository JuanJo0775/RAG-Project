"""RQF-65, AC-04, AC-15: la depuración borra las nubes primero y las filas después."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

from rag.aplicacion.mantenimiento import Mantenimiento
from rag.puertos.mantenimiento import Vencido
from tests.unit.dobles import CuentaFalsa
from tests.unit.dobles_canal import RelojFalso

AHORA = datetime(2026, 12, 11, 12, tzinfo=UTC)


class RepositorioFalso:
    def __init__(self) -> None:
        self.por_depurar: list[Vencido] = []
        self.objetos: dict[UUID, tuple[tuple[str, str], ...]] = {}
        self.bitacora: list[str] = []
        self.acepta = True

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


class CuentaConBitacora(CuentaFalsa):
    def __init__(self, nombre: str, bitacora: list[str]) -> None:
        super().__init__(nombre, nombre)
        self.bitacora = bitacora

    async def borrar(self, objeto: str) -> None:
        self.bitacora.append(f"objeto:{self.nombre}:{objeto}")
        await super().borrar(objeto)


def _armar(
    cuando: datetime = AHORA,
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
    return Mantenimiento(repositorio, cuentas, reloj), repositorio, espacio, cuentas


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
