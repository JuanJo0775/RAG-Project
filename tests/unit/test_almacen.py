"""RQF-02, RQF-03, RNF-22, RNF-25, ADR-022: copias verificadas en proveedores distintos."""

import asyncio
import hashlib
from pathlib import Path
from uuid import UUID, uuid7

import pytest

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen, NoRecuperable, SinCopias
from tests.unit.dobles import CuentaFalsa, RepositorioFalso

ESPACIO = uuid7()
CONTENIDO = b"acta del taller" * 4


def montar(*cuentas: CuentaFalsa) -> tuple[Almacen, RepositorioFalso]:
    repositorio = RepositorioFalso()
    return Almacen(cuentas, CifradorAesGcm(bytes(32)), repositorio, copias=2), repositorio


def guardar(almacen: Almacen, tmp: Path, espacio: UUID = ESPACIO) -> UUID:
    origen = tmp / "origen"
    origen.write_bytes(CONTENIDO)
    return asyncio.run(almacen.conservar(espacio, origen, "usuario-1")).id


def tres() -> tuple[CuentaFalsa, CuentaFalsa, CuentaFalsa]:
    return (
        CuentaFalsa("gmail", "google", capacidad=500),
        CuentaFalsa("mega", "mega", capacidad=2000),
        CuentaFalsa("box", "box", capacidad=1000),
    )


def con_objetos(*cuentas: CuentaFalsa) -> list[str]:
    return [c.nombre for c in cuentas if c.objetos]


def test_rqf02_dos_proveedores_con_mas_espacio_y_cifrado(tmp_path: Path) -> None:
    cuentas = tres()
    almacen, repositorio = montar(*cuentas)
    guardar(almacen, tmp_path)
    assert con_objetos(*cuentas) == ["mega", "box"]
    assert all(CONTENIDO[:15] not in datos for c in cuentas for datos in c.objetos.values())
    assert [actor for _, actor in repositorio.conservados] == ["usuario-1"]


def test_rqf02_nunca_dos_copias_en_el_mismo_proveedor(tmp_path: Path) -> None:
    uno, dos = CuentaFalsa("mega-1", "mega"), CuentaFalsa("mega-2", "mega")
    almacen, repositorio = montar(uno, dos)
    with pytest.raises(SinCopias):
        guardar(almacen, tmp_path)
    assert repositorio.conservados == []


@pytest.mark.parametrize("limite", ["capacidad", "maximo"])
def test_salta_la_cuenta_sin_sitio(tmp_path: Path, limite: str) -> None:
    gmail, mega, box = tres()
    if limite == "capacidad":
        mega.capacidad = 10
    else:
        mega.maximo_objeto = 10
    almacen, _ = montar(gmail, mega, box)
    guardar(almacen, tmp_path)
    assert con_objetos(gmail, mega, box) == ["gmail", "box"]


@pytest.mark.parametrize("fallo", ["caida", "corrompe"])
def test_rnf22_una_copia_que_falla_o_vuelve_distinta_no_cuenta(tmp_path: Path, fallo: str) -> None:
    gmail, mega, box = tres()
    setattr(mega, fallo, True)
    almacen, _ = montar(gmail, mega, box)
    guardar(almacen, tmp_path)
    assert con_objetos(gmail, mega, box) == ["gmail", "box"]


def test_sin_dos_proveedores_queda_pendiente_y_se_completa_al_repetir(tmp_path: Path) -> None:
    gmail, mega, box = tres()
    gmail.caida = box.caida = True
    almacen, repositorio = montar(gmail, mega, box)
    with pytest.raises(SinCopias):
        guardar(almacen, tmp_path)
    assert repositorio.conservados == []
    box.caida = False
    guardar(almacen, tmp_path)
    assert (mega.subidas, box.subidas) == (1, 1)
    assert len(repositorio.conservados) == 1


def test_rqf03_repetir_no_vuelve_a_subir(tmp_path: Path) -> None:
    cuentas = tres()
    almacen, _ = montar(*cuentas)
    primero = guardar(almacen, tmp_path)
    repetido = guardar(almacen, tmp_path)
    assert repetido == primero
    assert sum(c.subidas for c in cuentas) == 2


def test_adr019_la_misma_huella_en_otro_espacio_es_otro_objeto(tmp_path: Path) -> None:
    cuentas = tres()
    almacen, _ = montar(*cuentas)
    assert guardar(almacen, tmp_path) != guardar(almacen, tmp_path, uuid7())
    assert len({nombre for c in cuentas for nombre in c.objetos}) == 2


@pytest.mark.parametrize("dano", ["ninguno", "alterado", "borrado", "caida"])
def test_rnf25_recupera_el_original_desde_la_copia_sana(tmp_path: Path, dano: str) -> None:
    gmail, mega, box = tres()
    almacen, _ = montar(gmail, mega, box)
    archivo = guardar(almacen, tmp_path)
    if dano == "alterado":
        mega.objetos = {n: d[:-1] + bytes([d[-1] ^ 1]) for n, d in mega.objetos.items()}
    elif dano == "borrado":
        mega.objetos.clear()
    elif dano == "caida":
        mega.caida = True
    asyncio.run(almacen.recuperar(ESPACIO, archivo, tmp_path / "vuelta"))
    assert (tmp_path / "vuelta").read_bytes() == CONTENIDO


def test_sin_copias_sanas_o_desde_otro_espacio_no_se_recupera(tmp_path: Path) -> None:
    cuentas = tres()
    almacen, _ = montar(*cuentas)
    archivo = guardar(almacen, tmp_path)
    with pytest.raises(NoRecuperable):
        asyncio.run(almacen.recuperar(uuid7(), archivo, tmp_path / "ajeno"))
    for cuenta in cuentas:
        cuenta.caida = True
    with pytest.raises(NoRecuperable):
        asyncio.run(almacen.recuperar(ESPACIO, archivo, tmp_path / "vuelta"))
    assert not (tmp_path / "vuelta").exists()


def test_rnf22_dos_envios_a_la_vez_no_se_borran_las_copias(tmp_path: Path) -> None:
    cuentas = tres()
    almacen, repositorio = montar(*cuentas)
    (tmp_path / "origen").write_bytes(CONTENIDO)

    async def a_la_vez() -> UUID:
        envios = [almacen.conservar(ESPACIO, tmp_path / "origen", "u") for _ in range(2)]
        return (await asyncio.gather(*envios, return_exceptions=False))[0].id

    archivo = asyncio.run(a_la_vez())
    por_nombre = {c.nombre: c for c in cuentas}
    copias = asyncio.run(repositorio.copias(ESPACIO, archivo))
    assert len({por_nombre[c.cuenta].proveedor for c in copias}) >= 2
    for copia in copias:
        datos = por_nombre[copia.cuenta].objetos[copia.objeto]
        assert hashlib.sha256(datos).hexdigest() == copia.huella_cifrada


def test_adr022_por_defecto_una_sola_copia_en_la_cuenta_con_mas_espacio(tmp_path: Path) -> None:
    cuentas = [CuentaFalsa("a", "uno", 1000), CuentaFalsa("b", "dos", 3000)]
    repositorio = RepositorioFalso()
    almacen = Almacen(cuentas, CifradorAesGcm(bytes(32)), repositorio)
    origen = tmp_path / "original"
    origen.write_bytes(b"contenido")
    archivo = asyncio.run(almacen.conservar(uuid7(), origen, "prueba"))
    assert archivo.conservado
    assert [len(cuenta.objetos) for cuenta in cuentas] == [0, 1]


def test_adr022_si_la_primera_cuenta_falla_la_copia_va_a_otra(tmp_path: Path) -> None:
    cuentas = [CuentaFalsa("a", "uno", 1000), CuentaFalsa("b", "dos", 3000)]
    cuentas[1].caida = True
    almacen = Almacen(cuentas, CifradorAesGcm(bytes(32)), RepositorioFalso())
    origen = tmp_path / "original"
    origen.write_bytes(b"contenido")
    asyncio.run(almacen.conservar(uuid7(), origen, "prueba"))
    assert [len(cuenta.objetos) for cuenta in cuentas] == [1, 0]


def test_si_el_espacio_pide_doble_reenviar_anade_la_segunda_copia(tmp_path: Path) -> None:
    cuentas = tres()
    almacen = Almacen(cuentas, CifradorAesGcm(bytes(32)), RepositorioFalso())
    origen = tmp_path / "origen"
    origen.write_bytes(CONTENIDO)
    asyncio.run(almacen.conservar(ESPACIO, origen, "u"))
    assert len(con_objetos(*cuentas)) == 1
    asyncio.run(almacen.conservar(ESPACIO, origen, "u", copias=2))
    assert len(con_objetos(*cuentas)) == 2
    asyncio.run(almacen.conservar(ESPACIO, origen, "u", copias=1))
    assert len(con_objetos(*cuentas)) == 2  # pasar a simple no borra
