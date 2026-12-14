"""RQF-81, ADR-051: la mudanza de una nube que sale, sobre la base real."""

from pathlib import Path

from rag.adaptadores.postgres.retiro import RetiroPostgres
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.puertos.cuenta import CuentaDeAlmacen
from tests.integracion.conftest import ejecutar
from tests.integracion.test_copias_pg import Mundo
from tests.unit.dobles import RetiroFalso


def test_rqf81_muda_entre_espacios_y_cuadra_lo_usado(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        archivo = await mundo.guardar(ana, "uno", 1)
        saliente = (await mundo.copias(archivo))[0]
        repositorio = RetiroPostgres(base)
        assert await repositorio.pendientes(saliente) == [(ana.espacio_id, archivo)]
        assert await repositorio.copias_por_archivo() == 1

        avisos: list[str] = []

        async def avisar(texto: str) -> None:
            avisos.append(texto)

        estado = RetiroFalso(None)  # type: ignore[arg-type]  # solo anota lo que sale
        cuentas: list[CuentaDeAlmacen] = mundo.cuentas  # type: ignore[assignment]
        retiro = RetiroDeCuentas(cuentas, mundo.almacen, repositorio, estado, avisar)
        assert await retiro.pedir(saliente) is None
        assert await retiro.avanzar() is False

        queda = [c.nombre for c in mundo.cuentas]
        assert len(queda) == 1 and saliente not in queda
        assert await mundo.copias(archivo) == queda
        usado = await repositorio.usado()
        assert usado[saliente] == 0 and usado[queda[0]] > 0
        destino = tmp_path / "vuelta"
        await mundo.almacen.recuperar(ana.espacio_id, archivo, destino)
        assert destino.read_bytes() == b"uno" * 50

    ejecutar(caso())
