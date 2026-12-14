"""RQF-83, ADR-052: Google Drive y Box se conectan autorizando desde el navegador."""

import asyncio
import base64
import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from starlette.applications import Starlette

from rag.adaptadores.autorizacion import AutorizadorWeb
from rag.adaptadores.pagina_de_cuentas import PaginaDeCuentas
from rag.aplicacion.conexion_de_cuentas import VIGENCIA, ConexionDeCuentas
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from tests.unit.dobles import CuentaFalsa
from tests.unit.dobles_canal import RelojFalso

VUELTA = "https://rag.test/cuenta/autorizado"


def _servidor(respuesta: dict[str, object], codigo: int = 200) -> httpx.AsyncClient:
    def responder(pedido: httpx.Request) -> httpx.Response:
        datos = parse_qs(pedido.content.decode())
        assert datos["grant_type"] == ["authorization_code"] and datos["redirect_uri"] == [VUELTA]
        return httpx.Response(codigo, json=respuesta)

    return httpx.AsyncClient(transport=httpx.MockTransport(responder))


@pytest.mark.parametrize(
    ("proveedor", "sitio"), [("google", "accounts.google.com"), ("box", "account.box.com")]
)
def test_rqf83_la_direccion_de_permiso_lleva_la_vuelta_y_el_estado(
    proveedor: str, sitio: str
) -> None:
    direccion = urlsplit(AutorizadorWeb().direccion(proveedor, "cliente", VUELTA, "estado"))
    datos = parse_qs(direccion.query)
    assert direccion.scheme == "https" and direccion.netloc == sitio
    assert datos["redirect_uri"] == [VUELTA] and datos["state"] == ["estado"]
    assert datos["client_id"] == ["cliente"] and datos["response_type"] == ["code"]
    if proveedor == "google":  # sin esto no llega un permiso renovable
        assert datos["access_type"] == ["offline"] and "drive.file" in datos["scope"][0]


def test_rqf83_el_codigo_se_canjea_por_un_permiso_como_el_de_rclone() -> None:
    cliente = _servidor({"access_token": "a", "refresh_token": "r", "expires_in": 3600})
    token = asyncio.run(AutorizadorWeb(cliente).canjear("box", "id", "secreto", "codigo", VUELTA))
    datos = json.loads(token)
    assert (datos["access_token"], datos["refresh_token"]) == ("a", "r")
    assert datos["token_type"] == "bearer"  # noqa: S105 - no es una clave
    assert datos["expiry"].endswith("Z")


@pytest.mark.parametrize(("respuesta", "codigo"), [({"access_token": "a"}, 200), ({}, 400)])
def test_rqf83_sin_permiso_renovable_no_se_conecta(
    respuesta: dict[str, object], codigo: int
) -> None:
    autorizador = AutorizadorWeb(_servidor(respuesta, codigo))
    with pytest.raises(ErrorDeCuenta):
        asyncio.run(autorizador.canjear("google", "id", "secreto", "codigo", VUELTA))


class AutorizadorFalso:
    def direccion(self, proveedor: str, cliente: str, vuelta: str, estado: str) -> str:
        return f"https://proveedor.test/permiso?client_id={cliente}&state={estado}"

    async def canjear(
        self, proveedor: str, cliente: str, secreto: str, codigo: str, vuelta: str
    ) -> str:
        if codigo != "bueno":
            raise ErrorDeCuenta("no")
        return '{"refresh_token":"r"}'


class Conector:
    def __init__(self, cuentas: list[CuentaDeAlmacen]) -> None:
        self.cuentas = cuentas
        self.pedidos: list[tuple[str, str, str]] = []

    async def renovar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        return await self.conectar(proveedor, usuario, clave)

    async def conectar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        self.pedidos.append((proveedor, usuario, clave))
        nueva = CuentaFalsa(f"rag-{proveedor}", proveedor, capacidad=10**9)
        self.cuentas.append(nueva)
        return nueva


def _montar() -> tuple[ConexionDeCuentas, Conector, RelojFalso]:
    cuentas: list[CuentaDeAlmacen] = []
    conector, reloj = Conector(cuentas), RelojFalso()

    async def avisar(_: str) -> None:
        return

    conexion = ConexionDeCuentas(
        conector, cuentas, reloj, "https://rag.test", avisar, AutorizadorFalso()
    )
    return conexion, conector, reloj


def _ficha(conexion: ConexionDeCuentas, proveedor: str) -> str:
    enlace = conexion.enlace(proveedor)
    assert enlace is not None
    return enlace.rsplit("/", 1)[1]


def test_rqf83_sin_ninguna_nube_se_ofrecen_todas() -> None:
    conexion, _, _ = _montar()
    assert [p for p, _ in conexion.disponibles()] == ["google", "mega", "box", "koofr", "telegram"]


def test_rqf83_de_la_pagina_al_permiso_y_de_vuelta() -> None:
    conexion, conector, _ = _montar()
    ficha = _ficha(conexion, "box")
    app = Starlette(routes=PaginaDeCuentas(conexion).rutas())

    async def caso() -> None:
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="https://rag.test") as web:
            pagina = await web.get(f"/cuenta/{ficha}")
            assert VUELTA in pagina.text and 'name="secreto" ' in pagina.text
            ida = await web.post(f"/cuenta/{ficha}", data={"cliente": "id", "secreto": "s3cr3t"})
            assert ida.status_code == 303 and "s3cr3t" not in ida.headers["location"]
            estado = parse_qs(urlsplit(ida.headers["location"]).query)["state"][0]
            assert estado != ficha  # el proveedor no ve el enlace de la administración
            negado = await web.get("/cuenta/autorizado", params={"state": estado, "error": "x"})
            assert "No se autorizó" in negado.text
            malo = await web.get("/cuenta/autorizado", params={"state": estado, "code": "malo"})
            assert "No pude" in malo.text
            bien = await web.get("/cuenta/autorizado", params={"state": estado, "code": "bueno"})
            assert "conectada" in bien.text
            otra = await web.get("/cuenta/autorizado", params={"state": estado, "code": "bueno"})
            assert otra.status_code == 404

    asyncio.run(caso())
    clave = json.dumps({"secreto": "s3cr3t", "token": '{"refresh_token":"r"}'})
    assert conector.pedidos == [("box", "id", clave)]


def test_rqf83_la_vuelta_vence_y_no_vale_un_estado_inventado() -> None:
    conexion, conector, reloj = _montar()
    ficha = _ficha(conexion, "google")
    assert asyncio.run(conexion.volver("inventado", "bueno")) == "vencido"
    direccion = conexion.autorizar(ficha, "id", "secreto")
    assert direccion is not None
    estado = parse_qs(urlsplit(direccion).query)["state"][0]
    reloj.avanzar(seconds=VIGENCIA.total_seconds() + 1)
    assert asyncio.run(conexion.volver(estado, "bueno")) == "vencido"
    assert not conector.pedidos


PERMISO = '{"access_token":"a","refresh_token":"r","token_type":"bearer"}'
LARGO_DE_BOX = json.dumps({"access_token": "a" * 300, "refresh_token": "r" * 300})


def _como_rclone(token: str) -> str:
    """Lo que imprime «rclone authorize box» en sus versiones nuevas."""
    sobre = base64.urlsafe_b64encode(json.dumps({"token": token}).encode()).decode().rstrip("=")
    return f"Paste the following into your remote machine --->\n{sobre}\n<---End paste"


@pytest.mark.parametrize(
    "pegado",
    [PERMISO, f"  {PERMISO}\n", f"--->\n{PERMISO}\n<---End paste", _como_rclone(PERMISO)],
)
def test_rqf83_box_se_conecta_pegando_el_permiso_de_rclone_sin_aplicacion(pegado: str) -> None:
    conexion, conector, _ = _montar()
    ficha = _ficha(conexion, "box")
    assert asyncio.run(conexion.pegar(ficha, pegado)) == "lista"
    ((proveedor, usuario, clave),) = conector.pedidos
    assert (proveedor, usuario) == ("box", "")
    assert json.loads(json.loads(clave)["token"]) == json.loads(PERMISO)


@pytest.mark.parametrize(
    "pegado",
    ["", "hola", '{"access_token":"a"}', "bm8ganNvbg", '["r"]', "x" * 30_000],
)
def test_rqf83_un_permiso_que_no_se_puede_renovar_no_se_acepta(pegado: str) -> None:
    conexion, conector, _ = _montar()
    ficha = _ficha(conexion, "box")
    assert asyncio.run(conexion.pegar(ficha, pegado)) == "no"
    assert not conector.pedidos


def test_rqf83_solo_box_admite_pegar_el_permiso() -> None:
    conexion, conector, _ = _montar()
    assert asyncio.run(conexion.pegar(_ficha(conexion, "google"), PERMISO)) == "no"
    assert asyncio.run(conexion.pegar("inventada", PERMISO)) == "vencido"
    assert not conector.pedidos


def test_rqf83_la_pagina_de_box_recibe_el_permiso_pegado_y_no_lo_repite() -> None:
    conexion, conector, _ = _montar()
    ficha = _ficha(conexion, "box")
    app = Starlette(routes=PaginaDeCuentas(conexion).rutas())

    async def caso() -> None:
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="https://rag.test") as web:
            pagina = await web.get(f"/cuenta/{ficha}")
            assert 'name="permiso"' in pagina.text and "rclone authorize" in pagina.text
            malo = await web.post(f"/cuenta/{ficha}", data={"permiso": "s3cr3t"})
            assert "No pude" in malo.text and "s3cr3t" not in malo.text
            bien = await web.post(f"/cuenta/{ficha}", data={"permiso": LARGO_DE_BOX})
            assert "conectada" in bien.text

    asyncio.run(caso())
    assert [p for p, _, _ in conector.pedidos] == ["box"]
