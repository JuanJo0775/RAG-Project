"""RQF-83, ADR-054: Box y Google se conectan desde el celular pegando la dirección de vuelta."""

import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from starlette.applications import Starlette

from rag.adaptadores.pagina_de_cuentas import PaginaDeCuentas
from rag.adaptadores.permiso_rclone import PermisoDeRclone
from rag.aplicacion.conexion_de_cuentas import VIGENCIA, ConexionDeCuentas
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from tests.unit.dobles_canal import RelojFalso
from tests.unit.test_cuentas_con_permiso import AutorizadorFalso, Conector

FALSO = Path(__file__).with_name("rclone_authorize_falso.py")
PERMISO = '{"access_token":"a","refresh_token":"r","token_type":"bearer"}'
LOCAL = "http://127.0.0.1:53682/"


def _rclone(*orden: str) -> PermisoDeRclone:
    return PermisoDeRclone(list(orden) or [sys.executable, "-u", str(FALSO)])


class Autorizador(AutorizadorFalso):
    def __init__(self) -> None:
        self.vueltas: list[str] = []

    def direccion(self, proveedor: str, cliente: str, vuelta: str, estado: str) -> str:
        self.vueltas.append(vuelta)
        return super().direccion(proveedor, cliente, vuelta, estado)


def _montar(
    rclone: PermisoDeRclone,
) -> tuple[ConexionDeCuentas, Conector, RelojFalso, Autorizador]:
    cuentas: list[CuentaDeAlmacen] = []
    conector, reloj, autorizador = Conector(cuentas), RelojFalso(), Autorizador()

    async def avisar(_: str) -> None:
        return

    conexion = ConexionDeCuentas(
        conector, cuentas, reloj, "https://rag.test", avisar, autorizador, rclone
    )
    return conexion, conector, reloj, autorizador


def _ficha(conexion: ConexionDeCuentas, proveedor: str) -> str:
    enlace = conexion.enlace(proveedor)
    assert enlace is not None
    return enlace.rsplit("/", 1)[1]


def test_rqf83_rclone_da_la_direccion_de_box_y_entrega_el_permiso() -> None:
    rclone = _rclone()

    async def caso() -> str:
        direccion = await rclone.pedir()
        assert urlsplit(direccion).netloc == "app.box.com"
        return await rclone.entregar("bueno", "S1")

    assert PERMISO in asyncio.run(caso())


def test_rqf83_con_un_codigo_malo_rclone_no_entrega_nada() -> None:
    rclone = _rclone()

    async def caso() -> None:
        await rclone.pedir()
        with pytest.raises(ErrorDeCuenta):
            await rclone.entregar("malo", "S1")
        with pytest.raises(ErrorDeCuenta):  # ya no hay proceso: hay que volver a empezar
            await rclone.entregar("bueno", "S1")

    asyncio.run(caso())


@pytest.mark.parametrize("orden", [("-c", "print('nada')"), ("-c", "import sys; sys.exit(2)")])
def test_rqf83_si_rclone_no_da_enlace_se_dice(orden: tuple[str, str]) -> None:
    with pytest.raises(ErrorDeCuenta):
        asyncio.run(_rclone(sys.executable, *orden).pedir())


def test_rqf83_box_se_conecta_desde_el_celular() -> None:
    conexion, conector, _, _ = _montar(_rclone())
    ficha = _ficha(conexion, "box")
    app = Starlette(routes=PaginaDeCuentas(conexion).rutas())

    async def caso() -> None:
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="https://rag.test") as web:
            inicio = await web.get(f"/cuenta/{ficha}")
            assert 'value="empezar"' in inicio.text and "rclone authorize" not in inicio.text
            paso = await web.post(f"/cuenta/{ficha}", data={"paso": "empezar"})
            assert "https://app.box.com/" in paso.text and 'name="direccion"' in paso.text
            assert "30 segundos" in paso.text  # lo que dura el código de Box
            sin = await web.post(f"/cuenta/{ficha}", data={"direccion": "s3cr3t"})
            assert "No encontré" in sin.text and "s3cr3t" not in sin.text
            fin = await web.post(
                f"/cuenta/{ficha}", data={"direccion": f"{LOCAL}?state=S1&code=bueno"}
            )
            assert "conectada" in fin.text

    asyncio.run(caso())
    ((proveedor, usuario, clave),) = conector.pedidos
    assert (proveedor, usuario) == ("box", "")
    assert json.loads(json.loads(clave)["token"]) == json.loads(PERMISO)


def test_rqf83_google_con_credencial_de_escritorio_desde_el_celular() -> None:
    conexion, conector, _, autorizador = _montar(_rclone())
    ficha = _ficha(conexion, "google")
    direccion = conexion.autorizar(ficha, "id", "secreto", pegando=True)
    assert direccion is not None and autorizador.vueltas == [LOCAL]
    estado = parse_qs(urlsplit(direccion).query)["state"][0]

    async def caso() -> None:
        ajena = f"{LOCAL}?state=otro&code=bueno"
        assert await conexion.pegar_direccion(ficha, ajena) == "no"
        buena = f"{LOCAL}?state={estado}&code=bueno&scope=x"
        assert await conexion.pegar_direccion(ficha, buena) == "lista"

    asyncio.run(caso())
    clave = json.dumps({"secreto": "secreto", "token": '{"refresh_token":"r"}'})
    assert conector.pedidos == [("google", "id", clave)]


def test_rqf83_el_enlace_vencido_no_conecta_ni_arranca_nada() -> None:
    conexion, conector, reloj, _ = _montar(_rclone())
    ficha = _ficha(conexion, "box")
    reloj.avanzar(seconds=VIGENCIA.total_seconds() + 1)

    async def caso() -> None:
        assert await conexion.pedir_sin_aplicacion(ficha) is None
        assert await conexion.pegar_direccion(ficha, f"{LOCAL}?state=S1&code=bueno") == "vencido"

    asyncio.run(caso())
    assert not conector.pedidos
