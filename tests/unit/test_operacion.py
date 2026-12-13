"""RNF-23, RNF-26: instantáneas cifradas en las nubes y comprobación de las copias."""

import asyncio
import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.operacion import Instantaneas, Integridad
from rag.dominio.archivo import Copia
from rag.dominio.instantanea import sobrantes
from rag.puertos.operacion import CopiaPorVerificar
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import RelojFalso

AHORA = datetime(2026, 12, 13, 12, tzinfo=UTC)


def _nombre(cuando: datetime) -> str:
    return f"instantanea-{cuando:%Y%m%d-%H%M}.cifrado"


def test_rnf23_se_conservan_las_de_hoy_una_por_dia_y_una_por_mes() -> None:
    hoy = [_nombre(AHORA - timedelta(hours=h)) for h in range(3)]
    ayer = [_nombre(AHORA - timedelta(days=1, hours=h)) for h in range(3)]
    meses = [_nombre(AHORA - timedelta(days=d)) for d in (45, 46, 400)]
    fuera = sobrantes([*hoy, *ayer, *meses], AHORA)
    assert set(fuera) == {*ayer[1:], meses[1], meses[2]}


class Registro:
    def __init__(self) -> None:
        self.filas: list[tuple[str, str]] = []
        self.ultima_marca = ""

    async def marca_de_la_ultima(self) -> str:
        return self.ultima_marca

    async def anotar(self, nombre: str, cuenta: str, marca: str) -> None:
        self.filas.append((nombre, cuenta))
        self.ultima_marca = marca

    async def todas(self) -> list[tuple[str, str]]:
        return list(self.filas)

    async def olvidar(self, nombre: str, cuenta: str) -> None:
        self.filas.remove((nombre, cuenta))


def test_rnf23_solo_si_algo_cambio_y_en_dos_proveedores() -> None:
    cuentas = [CuentaFalsa("a", "x"), CuentaFalsa("b", "y"), CuentaFalsa("c", "y")]
    registro, contenido = Registro(), [b"uno"]
    servicio = Instantaneas(
        registro,
        cuentas,
        lambda: (contenido[0], hashlib.sha256(contenido[0]).hexdigest()),
        lambda datos: b"sellado:" + datos,
        RelojFalso(),
    )
    assert asyncio.run(servicio.hacer())
    assert [c for _, c in registro.filas] == ["a", "b"]
    [objeto] = cuentas[0].objetos
    assert cuentas[0].objetos[objeto] == b"sellado:uno"
    assert not asyncio.run(servicio.hacer()) and len(registro.filas) == 2
    contenido[0] = b"dos"
    assert asyncio.run(servicio.hacer()) and len(registro.filas) == 4


def test_rnf23_con_una_nube_caida_se_guarda_en_la_otra() -> None:
    mala, buena = CuentaFalsa("a", "x"), CuentaFalsa("b", "y")
    mala.caida = True
    registro = Registro()
    servicio = Instantaneas(registro, [mala, buena], lambda: (b"d", "m"), lambda d: d, RelojFalso())
    assert asyncio.run(servicio.hacer()) and [c for _, c in registro.filas] == ["b"]


class Verificaciones:
    def __init__(self, archivos: RepositorioFalso, *pendientes: CopiaPorVerificar) -> None:
        self.archivos = archivos
        self.pendientes = list(pendientes)
        self.quitada = ""
        self.marcadas: list[tuple[UUID, str]] = []

    async def por_verificar(self, ahora: datetime) -> Sequence[CopiaPorVerificar]:
        return self.pendientes

    async def marcar_verificada(self, archivo_id: UUID, cuenta: str, cuando: datetime) -> None:
        self.marcadas.append((archivo_id, cuenta))

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        self.quitada = cuenta
        quedan = [c for c in self.archivos._copias[archivo_id] if c.cuenta != cuenta]
        self.archivos._copias[archivo_id] = quedan


Montaje = tuple[Integridad, list[str], CuentaFalsa, CuentaFalsa, "Verificaciones"]


def _montar(dañada: bytes, otra: bytes | None = b"bien") -> Montaje:
    huella = hashlib.sha256(b"bien").hexdigest()
    a, b = CuentaFalsa("a", "x"), CuentaFalsa("b", "y")
    a.objetos["o"] = dañada
    archivos = RepositorioFalso()
    espacio, archivo = uuid7(), uuid7()
    copias = [Copia("a", "o", huella, 4)]
    if otra is not None:
        b.objetos["o"] = otra
        copias.append(Copia("b", "o", huella, 4))
    archivos._copias[archivo] = copias
    avisos: list[str] = []

    async def avisar(texto: str) -> None:
        avisos.append(texto)

    repo = Verificaciones(archivos, CopiaPorVerificar(espacio, archivo, copias[0]))
    almacen = Almacen([a, b], CifradorAesGcm(b"0" * 32), archivos)
    return Integridad(repo, almacen, archivos, [a, b], RelojFalso(), avisar), avisos, a, b, repo


def test_rnf26_una_copia_sana_queda_anotada_sin_avisar() -> None:
    servicio, avisos, a, _, repo = _montar(b"bien")
    asyncio.run(servicio.revisar())
    assert len(repo.marcadas) == 1 and avisos == [] and a.objetos["o"] == b"bien"


def test_rnf26_la_dañada_se_quita_si_la_otra_esta_bien() -> None:
    servicio, avisos, a, b, repo = _montar(b"mal!")
    asyncio.run(servicio.revisar())
    assert repo.quitada == "a" and a.objetos["o"] == b"bien"
    assert b.objetos["o"] == b"bien" and "repuse" in avisos[0]


def test_rnf22_sin_otra_copia_sana_no_se_borra_nada_y_se_avisa() -> None:
    servicio, avisos, a, _, repo = _montar(b"mal!", otra=None)
    asyncio.run(servicio.revisar())
    assert a.objetos["o"] == b"mal!" and not repo.quitada
    assert "dañad" in avisos[0]


def test_rnf26_una_nube_que_no_responde_no_cuenta_como_daño() -> None:
    servicio, avisos, a, _, repo = _montar(b"bien")
    a.caida = True
    asyncio.run(servicio.revisar())
    assert not repo.quitada and "no pude comprobar" in avisos[0].lower()
