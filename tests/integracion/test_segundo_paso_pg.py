"""RQF-67, RNF-49, RNF-50: el segundo factor y las sesiones de Control sobre PostgreSQL."""

import base64
from datetime import UTC, datetime, timedelta
from uuid import UUID

import psycopg
import pytest

from rag.__main__ import main
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.segundo_paso import SegundoPasoPostgres
from rag.adaptadores.postgres.sesiones import SesionesPostgres
from rag.dominio import totp
from rag.puertos.cifrador import ErrorDeCifrado
from tests.integracion.conftest import ejecutar

CLAVE = bytes(range(32))
SECRETO = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
AHORA = datetime(2026, 12, 8, 12, tzinfo=UTC)


async def _usuario(base: str) -> UUID:
    return (await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")).usuario_id


def test_rnf49_el_secreto_se_guarda_cifrado_y_solo_se_abre_con_la_clave_maestra(base: str) -> None:
    async def caso() -> None:
        usuario = await _usuario(base)
        factor = SegundoPasoPostgres(base, CLAVE)
        assert await factor.abrir(usuario) is None
        await factor.guardar(usuario, SECRETO, [totp.huella("abcde-fghij", CLAVE)])
        async with await psycopg.AsyncConnection.connect(base) as c:
            fila = await (await c.execute("SELECT secreto FROM segundo_factor")).fetchone()
        assert fila is not None and SECRETO.encode() not in bytes(fila[0])
        abierto = await factor.abrir(usuario)
        assert abierto is not None and abierto.secreto == SECRETO
        assert SECRETO not in repr(abierto)
        with pytest.raises(ErrorDeCifrado):
            await SegundoPasoPostgres(base, bytes(32)).abrir(usuario)

    ejecutar(caso())


def test_rnf50_un_paso_usado_no_vuelve_a_servir_ni_uno_anterior(base: str) -> None:
    async def caso() -> None:
        usuario = await _usuario(base)
        factor = SegundoPasoPostgres(base, CLAVE)
        await factor.guardar(usuario, SECRETO, [])
        assert await factor.aceptar(usuario, 100, AHORA) is True
        assert await factor.aceptar(usuario, 100, AHORA) is False
        assert await factor.aceptar(usuario, 99, AHORA) is False
        assert await factor.aceptar(usuario, 101, AHORA) is True
        abierto = await factor.abrir(usuario)
        assert abierto is not None and abierto.ultimo_paso == 101

    ejecutar(caso())


def test_rqf67_un_codigo_de_respaldo_sirve_una_vez(base: str) -> None:
    async def caso() -> None:
        usuario = await _usuario(base)
        factor = SegundoPasoPostgres(base, CLAVE)
        huella = totp.huella("abcde-fghij", CLAVE)
        await factor.guardar(usuario, SECRETO, [huella, totp.huella("zzzzz-yyyyy", CLAVE)])
        assert await factor.gastar_respaldo(usuario, "otra", AHORA) is False
        assert await factor.gastar_respaldo(usuario, huella, AHORA) is True
        assert await factor.gastar_respaldo(usuario, huella, AHORA) is False
        abierto = await factor.abrir(usuario)
        assert abierto is not None and len(abierto.respaldo) == 1

    ejecutar(caso())


def test_rqf67_el_quinto_fallo_bloquea_24_horas_y_un_acierto_reinicia_la_cuenta(base: str) -> None:
    async def caso() -> None:
        usuario = await _usuario(base)
        factor = SegundoPasoPostgres(base, CLAVE)
        await factor.guardar(usuario, SECRETO, [])
        assert [await factor.fallar(usuario, AHORA) for _ in range(4)] == [False] * 4
        assert await factor.aceptar(usuario, 5, AHORA) is True
        assert [await factor.fallar(usuario, AHORA) for _ in range(4)] == [False] * 4
        assert await factor.fallar(usuario, AHORA) is True
        abierto = await factor.abrir(usuario)
        assert abierto is not None and abierto.bloqueado_hasta == AHORA + timedelta(hours=24)

    ejecutar(caso())


def test_rqf67_la_sesion_de_control_se_renueva_y_vence(base: str) -> None:
    async def caso() -> None:
        usuario = await _usuario(base)
        sesiones = SesionesPostgres(base)
        assert await sesiones.modo(usuario) == ("mi_espacio", None)
        assert await sesiones.tocar(usuario, AHORA) is False
        await sesiones.entrar_control(usuario, AHORA + timedelta(minutes=15))
        assert await sesiones.tocar(usuario, AHORA + timedelta(minutes=10)) is True
        assert await sesiones.modo(usuario) == ("control", AHORA + timedelta(minutes=25))
        assert await sesiones.tocar(usuario, AHORA + timedelta(minutes=26)) is False
        assert await sesiones.modo(usuario) == ("mi_espacio", None)
        await sesiones.entrar_control(usuario, AHORA + timedelta(minutes=15))
        await sesiones.salir(usuario)
        assert (await sesiones.modo(usuario))[0] == "mi_espacio"

    ejecutar(caso())


def test_rqf67_esperar_el_codigo_no_pisa_el_espacio_activo(base: str) -> None:
    async def caso() -> None:
        persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        sesiones = SesionesPostgres(base)
        assert await sesiones.esperando_codigo(persona.usuario_id) is False
        await sesiones.esperar_codigo(persona.usuario_id, True)
        assert await sesiones.esperando_codigo(persona.usuario_id) is True
        await sesiones.esperar_codigo(persona.usuario_id, False)
        assert await sesiones.esperando_codigo(persona.usuario_id) is False
        otra = await DirectorioPostgres(base).persona("telegram", "100")
        assert otra == persona

    ejecutar(caso())


def _entorno(monkeypatch: pytest.MonkeyPatch, base: str) -> None:
    monkeypatch.setenv("RAG_DATABASE_URL", base)
    monkeypatch.setenv("RAG_CLAVE_MAESTRA", base64.b64encode(CLAVE).decode())
    monkeypatch.setenv("RAG_ADMIN_TELEGRAM_ID", "100")


def test_rqf67_totp_admin_muestra_una_vez_el_secreto_y_los_codigos(
    base: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _entorno(monkeypatch, base)
    assert main(["totp-admin"]) == 2  # la administración aún no le ha escrito al bot
    assert "/start" in capsys.readouterr().err
    ejecutar(_usuario(base))
    assert main(["totp-admin"]) == 0
    salida = capsys.readouterr().out
    secreto = next(
        p.split("=")[1] for p in salida.split("?")[1].split("&") if p.startswith("secret")
    )
    assert "otpauth://totp/" in salida
    codigos = [linea.strip() for linea in salida.splitlines() if len(linea.strip()) == 11]
    assert len(codigos) == 10 and all(c[5] == "-" for c in codigos)

    async def guardado() -> tuple[bytes, list[str]]:
        async with await psycopg.AsyncConnection.connect(base) as c:
            fila = await (
                await c.execute("SELECT secreto, respaldo FROM segundo_factor")
            ).fetchone()
        assert fila is not None
        return bytes(fila[0]), fila[1]

    sellado, huellas = ejecutar(guardado())
    assert secreto.encode() not in sellado
    assert not any(c in " ".join(huellas) for c in codigos)  # solo huellas, nunca el código
    assert huellas == [totp.huella(c, CLAVE) for c in codigos]
    # Ya activado: no se pisa sin pedirlo.
    assert main(["totp-admin"]) == 2 and "--reiniciar" in capsys.readouterr().err
    assert main(["totp-admin", "--reiniciar"]) == 0
    assert secreto not in capsys.readouterr().out.split("secret=")[1].split("&")[0]


def test_rnf50_el_bloqueo_lo_hace_cumplir_la_base_aunque_otro_intento_ya_lo_leyo(base: str) -> None:
    """Dos mensajes a la vez: uno lee «sin bloqueo» y el otro bloquea; el primero no debe entrar."""

    async def caso() -> None:
        usuario = await _usuario(base)
        factor = SegundoPasoPostgres(base, CLAVE)
        huella = totp.huella("abcde-fghij", CLAVE)
        await factor.guardar(usuario, SECRETO, [huella])
        for _ in range(5):
            await factor.fallar(usuario, AHORA)
        # Ya bloqueado: ni un paso nuevo ni un código de respaldo válidos entran.
        assert await factor.aceptar(usuario, 500, AHORA) is False
        assert await factor.gastar_respaldo(usuario, huella, AHORA) is False
        abierto = await factor.abrir(usuario)
        assert abierto is not None and abierto.bloqueado_hasta == AHORA + timedelta(hours=24)
        assert abierto.ultimo_paso == 0 and abierto.respaldo == (huella,)  # nada se gastó
        # Un fallo más no alarga ni reinicia el bloqueo.
        assert await factor.fallar(usuario, AHORA + timedelta(hours=1)) is False
        abierto = await factor.abrir(usuario)
        assert abierto is not None and abierto.bloqueado_hasta == AHORA + timedelta(hours=24)
        # Pasadas las 24 horas, vuelve a servir y limpia el bloqueo.
        despues = AHORA + timedelta(hours=25)
        assert await factor.aceptar(usuario, 500, despues) is True
        abierto = await factor.abrir(usuario)
        assert abierto is not None and abierto.bloqueado_hasta is None

    ejecutar(caso())
