"""RQF-78, ADR-049: la administración conecta otra nube desde el bot, sin escribir claves en él."""

import asyncio
from pathlib import Path
from uuid import uuid7

import httpx
import pytest
from starlette.applications import Starlette

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.pagina_de_cuentas import PaginaDeCuentas
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.conexion_de_cuentas import INTENTOS, VIGENCIA, ConexionDeCuentas
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import RelojFalso
from tests.unit.test_recepcion import ADMIN, Escena


class ConectorFalso:
    def __init__(self, cuentas: list[CuentaDeAlmacen]) -> None:
        self.cuentas = cuentas
        self.pedidos: list[tuple[str, str, str]] = []

    async def renovar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        return await self.conectar(proveedor, usuario, clave)

    async def conectar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        self.pedidos.append((proveedor, usuario, clave))
        if clave != "buena":
            raise ErrorDeCuenta("no")
        nueva = CuentaFalsa(f"rag-{proveedor}", proveedor, capacidad=5000)
        self.cuentas.append(nueva)
        return nueva


def _montar(
    cuentas: list[CuentaDeAlmacen] | None = None,
) -> tuple[ConexionDeCuentas, ConectorFalso, RelojFalso, list[str]]:
    cuentas = [] if cuentas is None else cuentas
    conector, reloj, avisos = ConectorFalso(cuentas), RelojFalso(), []

    async def avisar(texto: str) -> None:
        avisos.append(texto)

    conexion = ConexionDeCuentas(conector, cuentas, reloj, "https://rag.test", avisar)
    return conexion, conector, reloj, avisos


def _ficha(enlace: str | None) -> str:
    assert enlace is not None and enlace.startswith("https://rag.test/cuenta/")
    return enlace.rsplit("/", 1)[1]


def test_rqf78_el_enlace_conecta_una_vez_y_avisa() -> None:
    conexion, conector, _, avisos = _montar()
    ficha = _ficha(conexion.enlace("koofr"))
    assert conexion.pendiente(ficha) == "koofr"
    assert asyncio.run(conexion.conectar(ficha, " yo@correo.test ", "buena")) == "lista"
    assert conector.pedidos == [("koofr", "yo@correo.test", "buena")]
    assert conexion.pendiente(ficha) is None
    assert asyncio.run(conexion.conectar(ficha, "yo@correo.test", "buena")) == "vencido"
    assert len(avisos) == 1 and "buena" not in avisos[0]
    assert conexion.enlace("koofr") is None  # una cuenta por proveedor


def test_rqf78_el_enlace_vence_y_se_agota_al_fallar() -> None:
    conexion, conector, reloj, _ = _montar()
    ficha = _ficha(conexion.enlace("koofr"))
    reloj.avanzar(seconds=VIGENCIA.total_seconds() + 1)
    assert conexion.pendiente(ficha) is None
    ficha = _ficha(conexion.enlace("koofr"))
    for _ in range(INTENTOS):
        assert asyncio.run(conexion.conectar(ficha, "yo@correo.test", "mala")) == "no"
    assert asyncio.run(conexion.conectar(ficha, "yo@correo.test", "buena")) == "vencido"
    assert len(conector.pedidos) == INTENTOS


@pytest.mark.parametrize("usuario", ["", "a\nb = c", "x" * 300])
def test_rqf78_lo_que_romperia_la_configuracion_no_llega(usuario: str) -> None:
    conexion, conector, _, _ = _montar()
    ficha = _ficha(conexion.enlace("koofr"))
    assert asyncio.run(conexion.conectar(ficha, usuario, "buena")) == "no"
    assert conector.pedidos == []


def test_rqf78_un_proveedor_desconocido_no_tiene_enlace() -> None:
    assert _montar()[0].enlace("dropbox") is None


def test_rqf78_la_pagina_recibe_las_claves_y_no_las_repite() -> None:
    conexion, _, _, _ = _montar()
    ficha = _ficha(conexion.enlace("koofr"))
    app = Starlette(routes=PaginaDeCuentas(conexion).rutas())

    async def caso() -> None:
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="https://rag.test") as web:
            pagina = await web.get(f"/cuenta/{ficha}")
            assert pagina.status_code == 200 and 'type="password"' in pagina.text
            assert pagina.headers["Cache-Control"] == "no-store"
            mala = await web.post(
                f"/cuenta/{ficha}", data={"usuario": "yo@correo.test", "clave": "secreta-mala"}
            )
            assert "No pude entrar" in mala.text and "secreta-mala" not in mala.text
            buena = await web.post(
                f"/cuenta/{ficha}", data={"usuario": "yo@correo.test", "clave": "buena"}
            )
            assert "conectada" in buena.text
            assert (await web.get(f"/cuenta/{ficha}")).status_code == 404

    asyncio.run(caso())


def test_rqf78_el_almacen_usa_la_cuenta_conectada_sin_reiniciar(tmp_path: Path) -> None:
    cuentas: list[CuentaDeAlmacen] = [CuentaFalsa("gmail", "google", capacidad=10)]
    repositorio = RepositorioFalso()
    almacen = Almacen(cuentas, CifradorAesGcm(bytes(32)), repositorio)
    nueva = CuentaFalsa("rag-koofr", "koofr", capacidad=5000)
    cuentas.append(nueva)
    origen = tmp_path / "origen"
    origen.write_bytes(b"acta del taller" * 4)
    espacio = uuid7()
    archivo = asyncio.run(almacen.conservar(espacio, origen, "u"))
    assert nueva.objetos and not cuentas[0].objetos  # type: ignore[attr-defined]
    asyncio.run(almacen.recuperar(espacio, archivo.id, tmp_path / "vuelta"))
    assert (tmp_path / "vuelta").read_bytes() == origen.read_bytes()


def test_rqf78_control_muestra_las_cuentas_y_ofrece_conectar() -> None:
    escena = Escena(con_conexion=True)
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:nub")
    assert "Google Drive" in escena.ultimo(ADMIN) and "de 15 GB" in escena.ultimo(ADMIN)
    assert "ctl:cta:koofr" in " ".join(escena.canal.botones[ADMIN])
    escena.tocar(ADMIN, "ctl:cta:koofr")
    assert "/cuenta/" in escena.ultimo(ADMIN) and "No la escribas aquí" in escena.ultimo(ADMIN)


def test_rqf82_mega_se_conecta_con_su_pagina() -> None:
    conexion, conector, _, _ = _montar()
    assert ("mega", "MEGA") in conexion.disponibles()
    ficha = _ficha(conexion.enlace("mega"))
    app = Starlette(routes=PaginaDeCuentas(conexion).rutas())

    async def caso() -> None:
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="https://rag.test") as web:
            pagina = await web.get(f"/cuenta/{ficha}")
            assert "MEGA" in pagina.text and "dos pasos" in pagina.text
            assert "contraseña de aplicación" not in pagina.text.lower()
            datos = {"usuario": "yo@correo.test", "clave": "buena"}
            assert "conectada" in (await web.post(f"/cuenta/{ficha}", data=datos)).text

    asyncio.run(caso())
    assert conector.pedidos == [("mega", "yo@correo.test", "buena")]
