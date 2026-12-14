"""RQF-78, ADR-049: la cuenta conectada queda cifrada en la base y vuelve tras reiniciar."""

import json
from pathlib import Path

import psycopg
import pytest

from rag.adaptadores.cifrado import Boveda
from rag.adaptadores.cuentas_conectadas import CuentasConectadas
from rag.adaptadores.postgres.credenciales import ConfiguracionDeCuentas
from rag.adaptadores.postgres.objetos_telegram import ObjetosTelegramPostgres
from rag.adaptadores.postgres.operacion import InstantaneasPostgres
from rag.adaptadores.postgres.retiro import RetiroPostgres
from rag.adaptadores.rclone import CuentaRclone
from rag.puertos.cuenta import CuentaDeAlmacen, ErrorDeCuenta
from tests.integracion.conftest import ejecutar

CLAVE = bytes(range(32))


class RcloneFalso:
    def __init__(self) -> None:
        self.ordenes: list[list[str]] = []
        self.falla = False

    async def __call__(self, orden: list[str], entrada: str = "") -> str:
        self.ordenes.append(orden)
        assert "secreta" not in " ".join(orden)  # la clave no va en la línea de órdenes
        if "obscure" in orden:
            return "OCULTA\n"
        if self.falla:
            raise ErrorDeCuenta("no entró")
        return json.dumps({"total": 10_737_418_240})


def _montar(
    base: str, carpeta: Path, semilla: bytes, rclone: RcloneFalso
) -> tuple[ConfiguracionDeCuentas, CuentasConectadas, list[CuentaDeAlmacen]]:
    (carpeta / "semilla.conf").write_bytes(semilla)
    boveda = Boveda(CLAVE)
    configuracion = ConfiguracionDeCuentas(
        base, boveda, carpeta / "semilla.conf", carpeta / "rclone.conf"
    )
    cuentas: list[CuentaDeAlmacen] = []
    conectadas = CuentasConectadas(
        base,
        boveda,
        Path("rclone"),
        configuracion.ruta,
        cuentas,
        configuracion.guardar_si_cambio,
        rclone,
    )
    return configuracion, conectadas, cuentas


def test_rqf78_la_cuenta_sobrevive_a_un_reinicio_y_a_una_semilla_nueva(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        rclone = RcloneFalso()
        configuracion, conectadas, cuentas = _montar(
            base, tmp_path, b"[uno]\ntype = local\n", rclone
        )
        await configuracion.preparar()
        await conectadas.cargar()
        assert cuentas == []

        rclone.falla = True
        with pytest.raises(ErrorDeCuenta):
            await conectadas.conectar("koofr", "yo@correo.test", "secreta")
        assert cuentas == [] and "rag-koofr" not in configuracion.ruta.read_text()

        rclone.falla = False
        nueva = await conectadas.conectar("koofr", "yo@correo.test", "secreta")
        assert (nueva.nombre, nueva.proveedor, nueva.capacidad) == (
            "rag-koofr",
            "koofr",
            10_737_418_240,
        )
        assert cuentas == [nueva]
        seccion = configuracion.ruta.read_text()
        assert "[rag-koofr]" in seccion and "password = OCULTA" in seccion
        with pytest.raises(ErrorDeCuenta):  # una cuenta por proveedor
            await conectadas.conectar("koofr", "otro@correo.test", "secreta")
        with psycopg.connect(base) as c:
            guardado = b"".join(bytes(f[0]) for f in c.execute("SELECT contenido FROM credencial"))
        assert b"correo.test" not in guardado and b"OCULTA" not in guardado

        otra = tmp_path / "despues"
        otra.mkdir()
        configuracion, conectadas, cuentas = _montar(base, otra, b"[dos]\ntype = local\n", rclone)
        await configuracion.preparar()  # la semilla cambió: manda la nueva
        await conectadas.cargar()
        texto = configuracion.ruta.read_text()
        assert "[dos]" in texto and texto.count("[rag-koofr]") == 1
        assert [c.nombre for c in cuentas] == ["rag-koofr"]

    ejecutar(caso())


class CanalEnMemoria:
    """Como la cuenta de Telegram: objetos en memoria, con la opción de no dejar borrar."""

    proveedor, solo_respaldo, saliendo = "telegram", True, False
    capacidad = maximo_objeto = 10**6

    def __init__(self, nombre: str, chat: str) -> None:
        self.nombre, self.chat = nombre, chat
        self.objetos: dict[str, bytes] = {}

    async def subir(self, origen: Path, objeto: str) -> None:
        self.objetos[objeto] = origen.read_bytes()

    async def bajar(self, objeto: str, destino: Path) -> None:
        destino.write_bytes(self.objetos[objeto])

    async def borrar(self, objeto: str) -> None:
        if self.chat == "-sin-permiso":
            raise ErrorDeCuenta("no borra")
        del self.objetos[objeto]


def test_rqf80_el_canal_se_prueba_se_guarda_y_vuelve_tras_reiniciar(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        (tmp_path / "semilla.conf").write_bytes(b"[uno]\ntype = local\n")
        configuracion = ConfiguracionDeCuentas(
            base, Boveda(CLAVE), tmp_path / "semilla.conf", tmp_path / "rclone.conf"
        )
        await configuracion.preparar()

        def montar(telegram: type[CanalEnMemoria] | None) -> tuple[CuentasConectadas, list]:  # type: ignore[type-arg]
            cuentas: list[CuentaDeAlmacen] = []
            return CuentasConectadas(
                base,
                Boveda(CLAVE),
                Path("rclone"),
                configuracion.ruta,
                cuentas,
                configuracion.guardar_si_cambio,
                RcloneFalso(),
                telegram,
            ), cuentas

        conectadas, cuentas = montar(CanalEnMemoria)
        with pytest.raises(ErrorDeCuenta):
            await conectadas.conectar("telegram", "-sin-permiso", "")
        assert cuentas == []
        await conectadas.conectar("telegram", "-100", "")
        assert [c.nombre for c in cuentas] == ["rag-telegram"]
        assert not cuentas[0].objetos  # la prueba se borró

        otra, vuelta = montar(CanalEnMemoria)
        await otra.cargar()
        assert [c.chat for c in vuelta] == ["-100"]
        sin_bot, ninguna = montar(None)  # el respaldo a disco corre sin bot
        await sin_bot.cargar()
        assert ninguna == []

        objetos = ObjetosTelegramPostgres(base)
        await objetos.anotar("o", "-100", "7", "ficha")
        assert await objetos.buscar("o") == ("-100", "7", "ficha")
        await objetos.olvidar("o")
        assert await objetos.buscar("o") is None

    ejecutar(caso())


def test_rqf81_lo_que_se_desconecta_no_vuelve_y_se_puede_conectar_otra_vez(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        def arrancar() -> tuple[ConfiguracionDeCuentas, CuentasConectadas, list[CuentaDeAlmacen]]:
            montado = _montar(base, tmp_path, b"[rag-koofr]\ntype = local\n", RcloneFalso())
            montado[2].append(CanalEnMemoria("rag-gmail", ""))  # una de RAG_CUENTAS
            return montado

        configuracion, conectadas, cuentas = arrancar()
        await configuracion.preparar()
        await conectadas.cargar()
        await conectadas.conectar("koofr", "yo@correo.test", "secreta")
        texto = configuracion.ruta.read_text()
        assert texto.count("[rag-koofr]") == 1 and "type = local" not in texto  # manda la nueva
        await conectadas.marcar_saliente("rag-gmail")

        _, otra, vuelta = arrancar()
        await otra.cargar()
        assert {c.nombre: c.saliendo for c in vuelta} == {"rag-gmail": True, "rag-koofr": False}
        await otra.retirar("rag-gmail")
        await otra.retirar("rag-koofr")

        _, tercera, final = arrancar()
        await tercera.cargar()
        assert final == []
        await tercera.conectar("koofr", "yo@correo.test", "secreta")
        _, cuarta, ultima = arrancar()
        await cuarta.cargar()
        assert [c.nombre for c in ultima] == ["rag-koofr"]

    ejecutar(caso())


def test_rqf81_las_copias_de_una_cuenta_se_hallan_en_todos_los_espacios(base: str) -> None:
    async def caso() -> None:
        repositorio = RetiroPostgres(base)
        assert await repositorio.pendientes("rag-mega") == []
        assert await repositorio.copias_por_archivo() == 0
        assert await repositorio.usado() == {}
        await InstantaneasPostgres(base).anotar("uno", "rag-mega", "marca")
        assert await repositorio.instantaneas("rag-mega") == ["uno"]
        await repositorio.olvidar_instantanea("uno", "rag-mega")
        assert await repositorio.instantaneas("rag-mega") == []

    ejecutar(caso())


def test_rqf82_mega_escribe_su_clave_como_la_espera_rclone(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        configuracion, conectadas, _ = _montar(base, tmp_path, b"", RcloneFalso())
        await configuracion.preparar()
        cuenta = await conectadas.conectar("mega", "yo@correo.test", "secreta")
        texto = configuracion.ruta.read_text()
        assert cuenta.nombre == "rag-mega" and "type = mega" in texto
        assert "\npass = OCULTA" in texto and "password" not in texto

    ejecutar(caso())


class RclonePermiso(RcloneFalso):
    """Box no dice su tamaño y, al usarse, renueva el permiso en el archivo."""

    async def __call__(self, orden: list[str], entrada: str = "") -> str:
        if "about" in orden:
            raise ErrorDeCuenta("about no está")
        if "lsd" in orden:
            if self.falla:
                raise ErrorDeCuenta("no entró")
            return ""
        return await super().__call__(orden, entrada)


def test_rqf83_box_se_guarda_con_su_permiso_y_recuerda_el_renovado(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        rclone = RclonePermiso()
        configuracion, conectadas, cuentas = _montar(base, tmp_path, b"", rclone)
        await configuracion.preparar()
        clave = json.dumps({"secreto": "s", "token": '{"refresh_token":"viejo"}'})
        cuenta = await conectadas.conectar("box", "id", clave)
        texto = configuracion.ruta.read_text()
        assert "type = box" in texto and 'token = {"refresh_token":"viejo"}' in texto
        assert (cuenta.nombre, cuenta.capacidad, cuenta.maximo_objeto) == (
            "rag-box",
            10 * 10**9,
            250 * 10**6,
        )
        assert isinstance(cuenta, CuentaRclone) and cuenta.al_terminar is not None
        configuracion.ruta.write_text(texto.replace("viejo", "nuevo"))
        await cuenta.al_terminar()

        # Con otra semilla la configuración se rehace: debe volver el permiso renovado.
        otra_base, otra, vuelta = _montar(base, tmp_path, b"[x]\ntype = local\n", rclone)
        await otra_base.preparar()
        await otra.cargar()
        assert [c.nombre for c in vuelta] == ["rag-box"]
        assert "nuevo" in otra_base.ruta.read_text()

    ejecutar(caso())


def test_rqf81_una_quitada_de_otro_nombre_no_tapa_a_la_conectada(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        class Vieja(CanalEnMemoria):
            proveedor = "mega"

        def arrancar() -> tuple[ConfiguracionDeCuentas, CuentasConectadas, list[CuentaDeAlmacen]]:
            montado = _montar(base, tmp_path, b"", RcloneFalso())
            montado[2].append(Vieja("mi-mega", ""))
            return montado

        configuracion, conectadas, cuentas = arrancar()
        await configuracion.preparar()
        await conectadas.cargar()
        await conectadas.retirar("mi-mega")
        _, otra, vuelta = arrancar()
        await otra.cargar()
        await otra.conectar("mega", "yo@correo.test", "secreta")
        _, tercera, final = arrancar()
        await tercera.cargar()
        assert [c.nombre for c in final] == ["rag-mega"]

    ejecutar(caso())


def test_rqf83_box_sin_aplicacion_no_escribe_id_ni_secreto(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        configuracion, conectadas, _ = _montar(base, tmp_path, b"", RclonePermiso())
        await configuracion.preparar()
        await conectadas.conectar("box", "", json.dumps({"token": '{"refresh_token":"r"}'}))
        texto = configuracion.ruta.read_text()
        assert "type = box" in texto and 'token = {"refresh_token":"r"}' in texto
        assert "client_id" not in texto and "client_secret" not in texto

    ejecutar(caso())
