"""RQF-81, ADR-051: desconectar una nube muda antes sus archivos a otra."""

import asyncio
from pathlib import Path
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.puertos.cuenta import CuentaDeAlmacen
from tests.unit.dobles import CuentaFalsa, RepositorioFalso, RetiroFalso
from tests.unit.test_recepcion import ADMIN, Escena


class Montaje:
    def __init__(self, carpeta: Path, *cuentas: CuentaFalsa, copias: int = 1) -> None:
        self.cuentas: list[CuentaDeAlmacen] = list(cuentas)
        self.repo = RepositorioFalso()
        self.almacen = Almacen(self.cuentas, CifradorAesGcm(bytes(32)), self.repo, copias=copias)
        self.base = RetiroFalso(self.repo)
        self.avisos: list[str] = []

        async def avisar(texto: str) -> None:
            self.avisos.append(texto)

        self.retiro = RetiroDeCuentas(self.cuentas, self.almacen, self.base, self.base, avisar)
        self.carpeta = carpeta
        self.espacio = uuid7()

    def guardar(self, contenido: bytes = b"acta del taller" * 4) -> UUID:
        origen = self.carpeta / "origen"
        origen.write_bytes(contenido)
        return asyncio.run(self.almacen.conservar(self.espacio, origen, "u")).id

    def leer(self, archivo: UUID) -> bytes:
        asyncio.run(self.almacen.recuperar(self.espacio, archivo, self.carpeta / "vuelta"))
        return (self.carpeta / "vuelta").read_bytes()

    def desconectar(self, nombre: str) -> str | None:
        return asyncio.run(self.retiro.pedir(nombre))

    def avanzar(self) -> bool:
        return asyncio.run(self.retiro.avanzar())


def test_rqf81_muda_lo_guardado_y_quita_la_nube(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("rag-mega", "mega", 2000), CuentaFalsa("rag-box", "box", 1000)
    m = Montaje(tmp_path, mega, box)
    archivo = m.guardar()
    mega.objetos["respaldo"] = b"base"
    m.base.instantaneas_de["rag-mega"] = ["respaldo"]
    assert m.desconectar("rag-mega") is None
    assert m.base.salientes == ["rag-mega"]
    assert m.avanzar() is False
    assert m.cuentas == [box] and m.base.retiradas == ["rag-mega"]
    assert not mega.objetos and box.objetos
    assert m.leer(archivo) == b"acta del taller" * 4
    assert "MEGA" in m.avisos[-1] and "rag-mega" not in m.avisos[-1]


def test_rqf81_la_que_sale_no_recibe_archivos_nuevos(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("rag-mega", "mega", 2000), CuentaFalsa("rag-box", "box", 1000)
    m = Montaje(tmp_path, mega, box)
    m.desconectar("rag-mega")
    m.guardar()
    assert box.objetos and not mega.objetos


def test_rqf81_se_niega_si_es_la_unica_o_no_cabe(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("rag-mega", "mega", 2000), CuentaFalsa("rag-box", "box", 10)
    m = Montaje(tmp_path, mega, box)
    m.guardar()
    assert "no cabe" in (m.desconectar("rag-mega") or "")
    assert not mega.saliendo and not m.base.salientes
    assert m.desconectar("rag-box") is None  # vacía: sale sin más
    m.avanzar()
    assert "única" in (m.desconectar("rag-mega") or "")
    assert "no está conectada" in (m.desconectar("rag-nada") or "")


def test_rqf81_con_doble_copia_exige_dos_nubes_distintas_ademas(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("rag-mega", "mega", 2000), CuentaFalsa("rag-box", "box", 1000)
    m = Montaje(tmp_path, mega, box, copias=2)
    m.guardar()
    assert "doble copia" in (m.desconectar("rag-box") or "")


def test_rqf81_lo_que_no_se_puede_mudar_queda_y_se_avisa_una_vez(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("rag-mega", "mega", 2000), CuentaFalsa("rag-box", "box", 1000)
    m = Montaje(tmp_path, mega, box)
    archivo = m.guardar()
    m.desconectar("rag-mega")
    box.caida = True
    assert m.avanzar() is True and m.avanzar() is True
    assert mega in m.cuentas and mega.objetos  # nada se borra sin estar en otra
    assert len(m.avisos) == 1
    box.caida = False
    assert m.avanzar() is False
    assert m.leer(archivo) == b"acta del taller" * 4


def test_rqf81_control_pide_confirmar_antes_de_desconectar() -> None:
    escena = Escena(con_conexion=True)
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:nub")
    assert "ctl:des:rag-mega" in " ".join(escena.canal.botones[ADMIN])
    escena.tocar(ADMIN, "ctl:des:rag-mega")
    assert "ctl:desok:rag-mega" in " ".join(escena.canal.botones[ADMIN])
    assert not escena.cuentas[1].saliendo
    escena.tocar(ADMIN, "ctl:desok:rag-mega")
    assert escena.cuentas[1].saliendo
