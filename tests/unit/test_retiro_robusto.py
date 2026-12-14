"""RQF-81: desconectar una nube no deja archivos atrapados ni callejones sin salida."""

import asyncio
from pathlib import Path
from uuid import UUID

from rag.dominio.archivo import Copia
from tests.unit.dobles import CuentaFalsa
from tests.unit.test_retiro_de_cuentas import Montaje


def _nubes() -> tuple[CuentaFalsa, CuentaFalsa]:
    return CuentaFalsa("rag-mega", "mega", 2000), CuentaFalsa("rag-box", "box", 1000)


def test_rqf81_no_se_quita_mientras_una_subida_se_esta_anotando(tmp_path: Path) -> None:
    mega, box = _nubes()
    m = Montaje(tmp_path, mega, box)
    anotar = m.repo.anotar_copia

    async def carrera() -> None:
        seguir = asyncio.Event()

        async def lenta(espacio_id: UUID, archivo_id: UUID, copia: Copia) -> None:
            await seguir.wait()
            await anotar(espacio_id, archivo_id, copia)

        m.repo.anotar_copia = lenta  # type: ignore[method-assign]
        origen = tmp_path / "origen"
        origen.write_bytes(b"acta del taller" * 4)
        subida = asyncio.create_task(m.almacen.conservar(m.espacio, origen, "u"))
        while not mega.objetos:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.05)  # ya verificada, sin anotar
        assert await m.retiro.pedir("rag-mega") is None
        assert await m.retiro.avanzar() is True
        assert mega in m.cuentas and not m.base.retiradas
        seguir.set()
        archivo = await subida
        assert await m.retiro.avanzar() is False
        await m.almacen.recuperar(m.espacio, archivo.id, tmp_path / "vuelta")

    asyncio.run(carrera())
    assert (tmp_path / "vuelta").read_bytes() == b"acta del taller" * 4
    assert m.cuentas == [box]


def test_rqf81_se_puede_cancelar_y_la_nube_vuelve_a_recibir(tmp_path: Path) -> None:
    mega, box = _nubes()
    m = Montaje(tmp_path, mega, box)
    m.guardar()
    m.desconectar("rag-mega")
    box.caida = True
    m.avanzar()
    assert asyncio.run(m.retiro.cancelar("rag-mega")) is True
    assert not mega.saliendo and not m.base.salientes and m.avanzar() is False
    assert mega in m.cuentas and mega.objetos


def test_rqf81_pedir_otra_no_espera_a_que_termine_la_mudanza(tmp_path: Path) -> None:
    mega, box = _nubes()
    koofr = CuentaFalsa("rag-koofr", "koofr", 1000)
    m = Montaje(tmp_path, mega, box, koofr)
    m.guardar()
    m.desconectar("rag-mega")

    async def durante() -> str | None:
        seguir = asyncio.Event()

        async def parada(*_: object) -> None:
            await seguir.wait()
            raise AssertionError("no hace falta seguir")

        m.almacen.mudar = parada  # type: ignore[method-assign,assignment]
        mudanza = asyncio.create_task(m.retiro.avanzar())
        await asyncio.sleep(0.01)
        respuesta = await asyncio.wait_for(m.retiro.pedir("rag-box"), 1)
        mudanza.cancel()
        return respuesta

    assert asyncio.run(durante()) is None and box.saliendo


def test_rqf81_la_de_solo_respaldo_se_quita_aunque_haya_doble_copia(tmp_path: Path) -> None:
    mega = CuentaFalsa("rag-mega", "mega", 2000)
    canal = CuentaFalsa("rag-telegram", "telegram", 10**12)
    canal.solo_respaldo = True
    m = Montaje(tmp_path, mega, canal, copias=2)
    archivo = m.guardar()
    assert canal.objetos
    assert m.desconectar("rag-telegram") is None
    assert m.avanzar() is False
    assert m.cuentas == [mega] and not canal.objetos
    assert m.leer(archivo) == b"acta del taller" * 4


def test_rqf81_la_de_respaldo_no_borra_si_la_otra_copia_no_sirve(tmp_path: Path) -> None:
    mega = CuentaFalsa("rag-mega", "mega", 2000)
    canal = CuentaFalsa("rag-telegram", "telegram", 10**12)
    canal.solo_respaldo = True
    m = Montaje(tmp_path, mega, canal, copias=2)
    m.guardar()
    mega.caida = True
    m.desconectar("rag-telegram")
    assert m.avanzar() is True
    assert canal in m.cuentas and canal.objetos


def test_rqf81_no_acepta_lo_que_no_podra_terminar(tmp_path: Path) -> None:
    mega, box = _nubes()
    canal = CuentaFalsa("rag-telegram", "telegram", 10**12)
    canal.solo_respaldo = True
    koofr = CuentaFalsa("rag-koofr", "koofr", 1000)
    m = Montaje(tmp_path, mega, box, canal, koofr, copias=2)
    m.guardar()
    box.maximo_objeto = koofr.maximo_objeto = canal.maximo_objeto = 10
    assert m.desconectar("rag-mega")
    assert not mega.saliendo
