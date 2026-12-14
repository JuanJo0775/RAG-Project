"""RQF-45, RQF-46, AC-15: depurar solo a pedido, con lista, elección, descarga y confirmación."""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid7

import pytest

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.aplicacion.almacen import Almacen, SinCopias
from rag.aplicacion.mantenimiento import Mantenimiento
from rag.aplicacion.pantallas_depuracion import PantallasDeDepuracion
from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.dominio.archivo import Archivo, Guardado
from rag.dominio.depuracion import peso_legible
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.puertos.depuracion import PorDepurar
from rag.puertos.papelera import Vencido
from tests.unit.dobles import CuentaFalsa
from tests.unit.dobles import RepositorioFalso as RepositorioDeArchivosFalso
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

ADMIN = Persona(uuid7(), uuid7(), "administrador")
INVITADO = Persona(uuid7(), ADMIN.espacio_id, "miembro")


def _guardado(nombre: str, mes: int, tamano: int, depurado: bool = False) -> Guardado:
    llego = datetime(2026, mes, 5, 12, tzinfo=UTC)
    return Guardado(uuid7(), nombre, "documento", llego, "Ana", depurado=depurado, tamano=tamano)


class Depuraciones:
    def __init__(self, citado: UUID | None = None) -> None:
        self.pedidas: list[UUID] = []
        self.citado = citado

    async def pedir(self, persona: Persona, archivos: Sequence[UUID]) -> int:
        self.pedidas += archivos
        return len(archivos)

    async def citados(self, persona: Persona) -> set[UUID]:
        return {self.citado} if self.citado else set()


class Montaje:
    def __init__(self) -> None:
        self.julio = _guardado("acta.pdf", 7, 2_000_000)
        self.otro = _guardado("foto.pdf", 7, 500_000)
        self.agosto = _guardado("plan.pdf", 8, 1_000_000)
        self.ya = _guardado("vieja.pdf", 7, 1_000_000, depurado=True)
        self.catalogo, self.canal = CatalogoFalso(), CanalFalso()
        self.catalogo.guardados[ADMIN.espacio_id] = [self.agosto, self.julio, self.otro, self.ya]
        self.repo = Depuraciones(citado=self.julio.archivo_id)
        self.despertado = 0
        paquete = PantallasDePaquete(self.catalogo, None, self.canal)  # type: ignore[arg-type]
        self.pantallas = PantallasDeDepuracion(
            self.repo, self.catalogo, self.canal, paquete, self._despertar
        )

    def _despertar(self) -> None:
        self.despertado += 1

    def tocar(self, dato: str, persona: Persona = ADMIN) -> str:
        mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", datetime.now(UTC))
        accion, _, resto = dato.partition(":")
        asyncio.run(self.pantallas.toque(persona, mensaje, accion, resto))
        return self.canal.pantalla("100")[-1]

    def botones(self) -> list[str]:
        return self.canal.botones["100"]


def test_rqf45_se_elige_periodo_y_archivo_antes_de_borrar_nada() -> None:
    m = Montaje()
    m.tocar("dep:ini")
    assert {"dep:p:2026-07", "dep:p:2026-08", "dep:p:2026"} <= set(m.botones())
    texto = m.tocar("dep:p:2026-07")
    assert "0 marcados" in texto and "📎" in texto  # la citada se señala
    assert f"dep:m:{m.julio.archivo_id.hex}" in m.botones()
    assert f"dep:m:{m.ya.archivo_id.hex}" not in m.botones()  # lo ya depurado no se ofrece
    assert m.repo.pedidas == []


def test_rqf45_confirmar_dice_cuantos_y_cuanto_y_solo_entonces_se_pide() -> None:
    m = Montaje()
    m.tocar("dep:p:2026-07")
    assert "1 marcados" in m.tocar(f"dep:m:{m.julio.archivo_id.hex}")
    assert "2 marcados" in m.tocar("dep:todo")
    aviso = m.tocar("dep:borrar")
    assert "2 originales" in aviso and "2,5 MB" in aviso and "no se podrán recuperar" in aviso
    assert m.repo.pedidas == []
    [si] = [b for b in m.botones() if b.startswith("dep:si:")]
    assert "Borrando 2" in m.tocar(si)
    assert set(m.repo.pedidas) == {m.julio.archivo_id, m.otro.archivo_id} and m.despertado == 1
    m.tocar(si)  # un segundo toque no repite
    assert len(m.repo.pedidas) == 2


def test_rqf45_cambiar_lo_marcado_anula_la_confirmacion_anterior() -> None:
    m = Montaje()
    m.tocar("dep:p:2026-07")
    m.tocar("dep:todo")
    m.tocar("dep:borrar")
    [si] = [b for b in m.botones() if b.startswith("dep:si:")]
    m.tocar(f"dep:m:{m.julio.archivo_id.hex}")
    m.tocar(si)
    assert m.repo.pedidas == []


def test_rqf45_solo_la_administracion_del_espacio_depura() -> None:
    m = Montaje()
    assert "administración" in m.tocar("dep:ini", INVITADO)
    assert "administración" in m.tocar("dep:si:x", INVITADO)
    assert m.repo.pedidas == []


def test_el_peso_se_lee_como_lo_diria_una_persona() -> None:
    assert [peso_legible(n) for n in (900, 2_500_000, 3_200_000_000)] == [
        "1 KB",
        "2,5 MB",
        "3,2 GB",
    ]


class Repositorio:
    def __init__(self, *pedidos: PorDepurar) -> None:
        self.pedidos = list(pedidos)
        self.cerrados: list[UUID] = []

    async def originales_por_depurar(self) -> list[PorDepurar]:
        return self.pedidos

    async def cerrar_depuracion(self, pedido: PorDepurar) -> bool:
        self.cerrados.append(pedido.archivo_id)
        return True


def test_rqf45_primero_las_nubes_y_si_una_falla_no_se_da_por_depurado() -> None:
    buena, caida = CuentaFalsa("a", "x"), CuentaFalsa("b", "y")
    buena.objetos.update({"uno": b"x", "dos": b"x"})
    caida.caida = True
    uno = PorDepurar(uuid7(), uuid7(), (("a", "uno"),))
    dos = PorDepurar(uuid7(), uuid7(), (("a", "dos"), ("b", "dos")))
    repo = Repositorio(uno, dos)
    servicio = Mantenimiento(repo, [buena, caida], RelojFalso(), None, None)  # type: ignore[arg-type]
    assert asyncio.run(servicio.depurar_archivos()) == 1
    assert repo.cerrados == [uno.archivo_id] and buena.objetos == {}


def test_rqf45_no_se_sube_nada_mientras_se_esta_borrando(tmp_path: Path) -> None:
    class Ocupado(RepositorioDeArchivosFalso):
        async def registrar(
            self, espacio_id: UUID, huella: str, tamano: int, clave: bytes
        ) -> Archivo:
            return Archivo(uuid7(), huella, tamano, clave, True, depurandose=True)

    origen = tmp_path / "a"
    origen.write_bytes(b"x")
    cuenta = CuentaFalsa("a", "x")
    almacen = Almacen([cuenta], CifradorAesGcm(b"0" * 32), Ocupado())
    with pytest.raises(SinCopias):
        asyncio.run(almacen.conservar(uuid7(), origen, "ana"))
    assert cuenta.subidas == 0


def test_rqf70_lo_vencido_se_purga_y_si_una_nube_falla_se_queda() -> None:
    buena, caida = CuentaFalsa("a", "x"), CuentaFalsa("b", "y")
    buena.objetos.update({"uno": b"x", "dos": b"x"})
    caida.caida = True
    uno = Vencido(uuid7(), uuid7(), (("a", "uno"),))
    dos = Vencido(uuid7(), uuid7(), (("a", "dos"), ("b", "dos")))

    class Papelera:
        purgados: list[UUID] = []

        async def vencidos(self, ahora: datetime) -> list[Vencido]:
            return [uno, dos]

        async def purgar(self, vencido: Vencido) -> None:
            self.purgados.append(vencido.archivo_id)

    papelera = Papelera()
    servicio = Mantenimiento(None, [buena, caida], RelojFalso(), None, None, papelera)  # type: ignore[arg-type]
    assert asyncio.run(servicio.purgar_borrados()) == 1
    assert papelera.purgados == [uno.archivo_id] and buena.objetos == {}
