"""RQF-81, RQF-83: renovar claves, cancelar una salida y despertar lo pendiente, con la base."""

from pathlib import Path

import pytest

from rag.adaptadores.postgres.retiro import RetiroPostgres
from rag.adaptadores.postgres.sistema import al_conectar_nube
from rag.puertos.cuenta import ErrorDeCuenta
from tests.integracion.conftest import ejecutar
from tests.integracion.test_cuentas_conectadas import RcloneFalso, _montar
from tests.unit.dobles import CuentaFalsa


def test_rqf81_renovar_cancelar_y_retirar(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        rclone = RcloneFalso()
        configuracion, conectadas, cuentas = _montar(
            base, tmp_path, b"[uno]\ntype = local\n", rclone
        )
        await configuracion.preparar()
        await conectadas.cargar()
        with pytest.raises(ErrorDeCuenta):
            await conectadas.renovar("koofr", "yo@correo.test", "secreta")
        await conectadas.conectar("koofr", "yo@correo.test", "secreta")
        await conectadas.renovar("koofr", "otro@correo.test", "secreta")
        texto = configuracion.ruta.read_text(encoding="utf-8")
        assert "user = otro@correo.test" in texto and texto.count("[rag-koofr]") == 1
        assert [c.nombre for c in cuentas] == ["rag-koofr"]

        await conectadas.marcar_saliente("rag-koofr")
        await conectadas.cancelar("rag-koofr")
        await conectadas.cargar()
        assert not cuentas[0].saliendo

        await conectadas.retirar("rag-koofr")
        assert "[rag-koofr]" not in configuracion.ruta.read_text(encoding="utf-8")

        repositorio = RetiroPostgres(base)
        assert await repositorio.mayor("rag-koofr") == 0
        assert await repositorio.muestra("rag-koofr") is None
        await al_conectar_nube(base, 2)

    ejecutar(caso())


def test_rqf81_volver_a_entrar_no_acepta_otra_cuenta(base: str, tmp_path: Path) -> None:
    """Con otra cuenta del mismo proveedor, lo ya guardado dejaría de encontrarse."""

    async def caso() -> None:
        configuracion, conectadas, _ = _montar(
            base, tmp_path, b"[uno]\ntype = local\n", RcloneFalso()
        )
        await configuracion.preparar()
        await conectadas.cargar()
        await conectadas.conectar("koofr", "yo@correo.test", "secreta")

        async def muestra(nombre: str) -> str:
            return "objeto-que-solo-esta-en-la-primera"

        conectadas._muestra = muestra
        otra = CuentaFalsa("rag-koofr", "koofr")
        conectadas._cuenta_de_prueba = lambda datos, config: otra  # type: ignore[method-assign]
        with pytest.raises(ErrorDeCuenta):
            await conectadas.renovar("koofr", "otro@correo.test", "secreta")
        assert "user = yo@correo.test" in configuracion.ruta.read_text(encoding="utf-8")

    ejecutar(caso())
