"""RNF-27 (ADR-014, ADR-017): el espacio es la frontera de seguridad."""

from uuid import UUID, uuid7

import psycopg
import pytest
from psycopg import errors

from rag.adaptadores.postgres.conexion import base_disponible, en_espacio
from rag.adaptadores.postgres.migrar import migrar, revertir
from tests.integracion.conftest import ejecutar

INSERTAR_EVENTO = (
    "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo, objetivo_id,"
    " operacion) VALUES (%s, %s, now(), 'sistema', 'creacion', 'espacio', %s, %s)"
)


async def sembrar(base: str) -> tuple[UUID, UUID]:
    """Dos espacios, cada uno con un miembro y un evento."""
    espacios = (uuid7(), uuid7())
    for espacio in espacios:
        usuario = uuid7()
        async with en_espacio(base, espacio) as c:
            await c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'e')", (espacio,))
            await c.execute(
                "INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 'prueba', %s)",
                (usuario, str(usuario)),
            )
            await c.execute(
                "INSERT INTO membresia (espacio_id, usuario_id, rol)"
                " VALUES (%s, %s, 'administrador')",
                (espacio, usuario),
            )
            await c.execute(INSERTAR_EVENTO, (uuid7(), espacio, espacio, "alta"))
    return espacios


@pytest.mark.parametrize(
    "consulta",
    [
        "SELECT id FROM espacio",
        "SELECT espacio_id FROM membresia",
        "SELECT espacio_id FROM evento",
    ],
)
def test_cada_espacio_solo_ve_lo_suyo(base: str, consulta: str) -> None:
    async def caso() -> None:
        uno, otro = await sembrar(base)
        for espacio in (uno, otro):
            async with en_espacio(base, espacio) as c:
                filas = await (await c.execute(consulta)).fetchall()
            assert filas == [(espacio,)]

    ejecutar(caso())


def test_no_se_puede_escribir_en_otro_espacio(base: str) -> None:
    async def caso() -> None:
        uno, otro = await sembrar(base)
        with pytest.raises(errors.InsufficientPrivilege):
            async with en_espacio(base, uno) as c:
                await c.execute(INSERTAR_EVENTO, (uuid7(), otro, otro, "intrusa"))
        async with en_espacio(base, uno) as c:
            cambiados = await c.execute("UPDATE espacio SET nombre = 'x' WHERE id = %s", (otro,))
            assert cambiados.rowcount == 0

    ejecutar(caso())


def test_sin_espacio_no_se_ve_nada_ni_en_una_conexion_reutilizada(base: str) -> None:
    uno, _ = ejecutar(sembrar(base))
    with psycopg.connect(base, autocommit=True) as c:
        for fijar in (False, True, False):
            with c.transaction():
                c.execute("SET LOCAL ROLE rag_app")
                if fijar:
                    c.execute("SELECT set_config('rag.espacio_id', %s, true)", (str(uno),))
                fila = c.execute("SELECT count(*) FROM evento").fetchone()
            assert fila == ((1,) if fijar else (0,))


@pytest.mark.parametrize(
    "sentencia",
    ["UPDATE evento SET motivo = 'x'", "DELETE FROM evento", "TRUNCATE evento"],
)
def test_los_eventos_son_de_solo_insercion(base: str, sentencia: str) -> None:
    uno, _ = ejecutar(sembrar(base))

    async def como_aplicacion() -> None:
        async with en_espacio(base, uno) as c:
            await c.execute(sentencia.encode())

    with pytest.raises(errors.InsufficientPrivilege):
        ejecutar(como_aplicacion())
    with psycopg.connect(base) as duenio, pytest.raises(errors.RaiseException):
        duenio.execute(sentencia.encode())


def test_migrar_dos_veces_y_revertir(base: str) -> None:
    ejecutar(sembrar(base))
    migrar(base)
    revertir(base)
    with psycopg.connect(base) as c:
        assert c.execute("SELECT to_regclass('evento')").fetchone() == (None,)
    migrar(base)
    with psycopg.connect(base) as c:
        assert c.execute("SELECT count(*) FROM evento").fetchone() == (0,)


def test_base_disponible(base: str) -> None:
    assert ejecutar(base_disponible(base)) is True
    assert ejecutar(base_disponible("postgresql://nadie@127.0.0.1:1/nada")) is False
