"""RQF-80, ADR-050: un canal privado de Telegram guarda segundas copias."""

import asyncio
import json
from pathlib import Path
from uuid import uuid7

import httpx
import pytest

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.cuenta_telegram import CuentaTelegram
from rag.adaptadores.telegram import CanalTelegram, publicacion_de_canal
from rag.aplicacion.almacen import Almacen, SinCopias
from rag.aplicacion.conexion_de_cuentas import VIGENCIA, ConexionDeCuentas
from rag.puertos.canal import ErrorDeCanal
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from tests.unit.dobles import CuentaFalsa, RepositorioFalso
from tests.unit.dobles_canal import RelojFalso
from tests.unit.test_recepcion import ADMIN, Escena


def _respaldo() -> CuentaFalsa:
    cuenta = CuentaFalsa("rag-telegram", "telegram", capacidad=10**12)
    cuenta.solo_respaldo = True
    return cuenta


def _guardar(cuentas: list[CuentaFalsa], copias: int, carpeta: Path) -> None:
    almacen = Almacen(cuentas, CifradorAesGcm(bytes(32)), RepositorioFalso(), copias=copias)
    origen = carpeta / "origen"
    origen.write_bytes(b"acta del taller" * 4)
    asyncio.run(almacen.conservar(uuid7(), origen, "u"))


def test_rqf80_con_una_copia_nunca_va_a_telegram(tmp_path: Path) -> None:
    nube, telegram = CuentaFalsa("mega", "mega"), _respaldo()
    _guardar([nube, telegram], 1, tmp_path)
    assert nube.objetos and not telegram.objetos
    with pytest.raises(SinCopias):
        _guardar([telegram], 1, tmp_path)


def test_rqf80_la_segunda_copia_va_a_telegram(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("mega", "mega", 2000), CuentaFalsa("box", "box", 1000)
    telegram = _respaldo()
    _guardar([mega, box, telegram], 2, tmp_path)
    assert mega.objetos and telegram.objetos and not box.objetos


def test_rqf80_si_telegram_falla_la_segunda_va_a_otra_nube(tmp_path: Path) -> None:
    mega, box = CuentaFalsa("mega", "mega", 2000), CuentaFalsa("box", "box", 1000)
    telegram = _respaldo()
    telegram.caida = True
    _guardar([mega, box, telegram], 2, tmp_path)
    assert mega.objetos and box.objetos and not telegram.objetos


class CanalFalso:
    def __init__(self) -> None:
        self.mensajes: dict[str, bytes] = {}
        self.sin_borrar = False

    async def guardar_documento(self, chat: str, ruta: Path, nombre: str) -> tuple[str, str]:
        numero = str(len(self.mensajes) + 1)
        self.mensajes[numero] = ruta.read_bytes()
        return numero, f"ficha-{numero}"

    async def descargar_referencia(self, referencia: str, destino: Path) -> None:
        destino.write_bytes(self.mensajes[referencia.removeprefix("ficha-")])

    async def retirar_documento(self, chat: str, mensaje: str) -> None:
        if self.sin_borrar:
            raise ErrorDeCanal("deleteMessage")
        self.mensajes.pop(mensaje, None)


class ObjetosFalsos:
    def __init__(self) -> None:
        self.filas: dict[str, tuple[str, str, str]] = {}

    async def anotar(self, objeto: str, chat: str, mensaje: str, referencia: str) -> None:
        self.filas[objeto] = (chat, mensaje, referencia)

    async def buscar(self, objeto: str) -> tuple[str, str, str] | None:
        return self.filas.get(objeto)

    async def olvidar(self, objeto: str) -> None:
        self.filas.pop(objeto, None)


def test_rqf80_la_cuenta_sube_baja_y_borra_en_el_canal(tmp_path: Path) -> None:
    canal, objetos = CanalFalso(), ObjetosFalsos()
    cuenta = CuentaTelegram("rag-telegram", "-100", canal, objetos)
    origen = tmp_path / "origen"
    origen.write_bytes(b"cifrado")

    async def caso() -> None:
        await cuenta.subir(origen, "objeto")
        await cuenta.bajar("objeto", tmp_path / "vuelta")
        assert (tmp_path / "vuelta").read_bytes() == b"cifrado"
        canal.sin_borrar = True
        with pytest.raises(ErrorDeCuenta):
            await cuenta.borrar("objeto")
        assert "objeto" in objetos.filas  # se reintenta: no se olvida lo que sigue allá
        canal.sin_borrar = False
        await cuenta.borrar("objeto")
        await cuenta.borrar("objeto")  # ya no está: no es un fallo
        assert not canal.mensajes and not objetos.filas
        with pytest.raises(ErrorDeCuenta):
            await cuenta.bajar("objeto", tmp_path / "vuelta")

    asyncio.run(caso())
    assert cuenta.solo_respaldo and cuenta.maximo_objeto <= 20 * 1024 * 1024


def test_rqf80_retirar_borra_y_si_no_puede_vacia_el_mensaje() -> None:
    pedidos: list[str] = []
    respuestas = {"deleteMessage": (400, "message can't be deleted")}

    def responder(pedido: httpx.Request) -> httpx.Response:
        metodo = pedido.url.path.rsplit("/", 1)[1]
        pedidos.append(metodo)
        codigo, texto = respuestas.get(metodo, (200, ""))
        cuerpo = {"ok": codigo == 200, "result": {}, "description": texto}
        return httpx.Response(codigo, json=cuerpo)

    canal = CanalTelegram("t", httpx.AsyncClient(transport=httpx.MockTransport(responder)))
    asyncio.run(canal.retirar_documento("-100", "7"))
    assert pedidos == ["deleteMessage", "editMessageMedia"]

    pedidos.clear()
    respuestas["deleteMessage"] = (400, "Bad Request: message to delete not found")
    asyncio.run(canal.retirar_documento("-100", "7"))
    assert pedidos == ["deleteMessage"]


def test_rqf80_solo_cuentan_las_publicaciones_de_canales_privados() -> None:
    chat = {"id": -100, "type": "channel"}
    nota = {"channel_post": {"message_id": 3, "chat": chat, "text": "RAG-AB"}}
    assert publicacion_de_canal(nota) == ("-100", "3", "RAG-AB", False)
    publico = json.loads(json.dumps(nota))
    publico["channel_post"]["chat"]["username"] = "abierto"
    assert publicacion_de_canal(publico) == ("-100", "3", "RAG-AB", True)
    assert publicacion_de_canal({"message": {}}) is None
    assert publicacion_de_canal("basura") is None


class ConectorFalso:
    def __init__(self, cuentas: list[CuentaDeAlmacen]) -> None:
        self.cuentas, self.falla = cuentas, False
        self.pedidos: list[tuple[str, str]] = []

    async def renovar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        return await self.conectar(proveedor, usuario, clave)

    async def conectar(self, proveedor: str, usuario: str, clave: str) -> CuentaDeAlmacen:
        self.pedidos.append((proveedor, usuario))
        if self.falla:
            raise ErrorDeCuenta("no")
        nueva = _respaldo()
        self.cuentas.append(nueva)
        return nueva


def test_rqf80_el_codigo_publicado_en_el_canal_lo_conecta_una_vez() -> None:
    cuentas: list[CuentaDeAlmacen] = []
    conector, reloj, avisos = ConectorFalso(cuentas), RelojFalso(), []

    async def avisar(texto: str) -> None:
        avisos.append(texto)

    conexion = ConexionDeCuentas(conector, cuentas, reloj, "https://rag.test", avisar)
    assert ("telegram", "Telegram") in conexion.disponibles()
    assert conexion.enlace("telegram") is None  # no hay página: es con código

    codigo = conexion.codigo()
    assert codigo is not None
    reloj.avanzar(seconds=VIGENCIA.total_seconds() + 1)
    assert not asyncio.run(conexion.canal_recibido("-100", codigo))

    codigo = conexion.codigo()
    assert codigo is not None
    assert not asyncio.run(conexion.canal_recibido("-100", "hola"))
    conector.falla = True
    assert asyncio.run(conexion.canal_recibido("-100", f" {codigo} "))
    assert "administrador" in avisos[-1]
    conector.falla = False
    codigo = conexion.codigo()
    assert codigo is not None
    assert asyncio.run(conexion.canal_recibido("-100", codigo))
    assert not asyncio.run(conexion.canal_recibido("-100", codigo))
    assert conector.pedidos == [("telegram", "-100"), ("telegram", "-100")]
    assert conexion.codigo() is None  # un solo canal


def test_rqf80_control_da_el_codigo_y_no_cuenta_telegram_como_nube() -> None:
    escena = Escena(con_conexion=True)
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:cta:telegram")
    texto = escena.ultimo(ADMIN)
    assert "RAG-" in texto and "administrador" in texto
