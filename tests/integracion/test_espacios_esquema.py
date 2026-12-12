"""RQF-62, RQF-64, RNF-47, RNF-49: el esquema de usuarios, espacios y segundo paso."""

from uuid import UUID, uuid7

import psycopg
import pytest
from psycopg import errors

from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.migrar import migrar
from tests.integracion.conftest import ejecutar


def test_rqf62_defaults_y_estados(base: str) -> None:
    with psycopg.connect(base) as c:
        c.execute("INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 'p', '1')", (uuid7(),))
        fila = c.execute(
            "SELECT asignacion_bytes, max_espacios, max_personas, tipos, tamano_max,"
            " permite_2_copias, estado FROM usuario"
        ).fetchone()
        assert fila == (5_000_000_000, 2, 3, None, 52_428_800, True, "activo")
        for estado in ("pendiente", "suspendido", "revocado"):
            c.execute("UPDATE usuario SET estado = %s", (estado,))
        with pytest.raises(errors.CheckViolation):
            c.execute("UPDATE usuario SET estado = 'x'")


def test_rqf65_un_espacio_nuevo_es_privado_y_trae_el_tamano_de_la_asignacion(base: str) -> None:
    with psycopg.connect(base) as c:
        c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'e')", (uuid7(),))
        fila = c.execute("SELECT tipo, tamano_bytes, aviso_cuota, dueno_id FROM espacio").fetchone()
        assert fila == ("privado", 5_000_000_000, 0, None)
        with pytest.raises(errors.CheckViolation):
            c.execute("UPDATE espacio SET tipo = 'x'")


def test_rnf47_un_espacio_no_ve_a_otro_con_las_tablas_nuevas(base: str) -> None:
    async def caso() -> None:
        a, b = uuid7(), uuid7()
        usuario = uuid7()
        async with en_espacio(base, a) as c:
            await c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'a')", (a,))
            await c.execute(
                "INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 'p', '1')", (usuario,)
            )
            await c.execute(
                "INSERT INTO membresia (espacio_id, usuario_id, rol)"
                " VALUES (%s, %s, 'administrador')",
                (a, usuario),
            )
        async with en_espacio(base, b) as c:
            await c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'b')", (b,))
        async with en_espacio(base, b) as c:
            nombres = await (await c.execute("SELECT nombre FROM espacio")).fetchall()
            miembros = await (await c.execute("SELECT * FROM membresia")).fetchall()
            tanda = await (await c.execute("SELECT * FROM tanda")).fetchall()
        assert nombres == [("b",)] and miembros == [] and tanda == []

    ejecutar(caso())


@pytest.mark.parametrize("tabla", ["sesion", "segundo_factor", "invitacion_persona"])
def test_rnf49_el_rol_de_la_aplicacion_no_toca_las_tablas_del_sistema(
    base: str, tabla: str
) -> None:
    with psycopg.connect(base) as c:
        c.execute("SET ROLE rag_app")
        with pytest.raises(errors.InsufficientPrivilege):
            c.execute(f"SELECT * FROM {tabla}")  # noqa: S608 - nombre fijo de la prueba


def test_migracion_conserva_lo_existente(base_vacia: str) -> None:
    migrar(base_vacia, "0005")
    espacio, usuario = uuid7(), uuid7()
    with psycopg.connect(base_vacia) as c:
        c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'admin')", (espacio,))
        c.execute("INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 't', '1')", (usuario,))
        c.execute(
            "INSERT INTO membresia (espacio_id, usuario_id, rol) VALUES (%s, %s, 'administrador')",
            (espacio, usuario),
        )
    migrar(base_vacia)
    with psycopg.connect(base_vacia) as c:
        fila = c.execute("SELECT dueno_id, tipo, tamano_bytes FROM espacio").fetchone()
        alta = c.execute("SELECT alta, baja FROM membresia").fetchone()
    assert fila == (usuario, "privado", 5_000_000_000)
    assert alta is not None and alta[0] is not None and alta[1] is None
    assert isinstance(fila[0], UUID)


def test_rqf65_el_espacio_tiene_estado_papelera_y_marca_de_vaciado(base: str) -> None:
    with psycopg.connect(base) as c:
        c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'e')", (uuid7(),))
        fila = c.execute("SELECT estado, borrar_en, vaciar_pendiente FROM espacio").fetchone()
        assert fila == ("activo", None, False)
        c.execute("UPDATE espacio SET estado = 'en_papelera'")
        with pytest.raises(errors.CheckViolation):
            c.execute("UPDATE espacio SET estado = 'x'")


def test_rqf61_la_tabla_de_ajustes_de_copias_es_del_sistema(base: str) -> None:
    with psycopg.connect(base) as c:
        assert c.execute("SELECT count(*) FROM ajuste_copia").fetchone() == (0,)
        permitido = c.execute(
            "SELECT has_table_privilege('rag_app', 'ajuste_copia', 'SELECT')"
        ).fetchone()
        assert permitido == (False,)


def test_rqf65_los_eventos_solo_se_borran_dentro_de_una_depuracion(base: str) -> None:
    espacio = uuid7()
    with psycopg.connect(base) as c:
        c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'e')", (espacio,))
        c.execute(
            "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo, objetivo_id,"
            " operacion) VALUES (%s, %s, now(), 'a', 'x', 'espacio', %s, 'x:1')",
            (uuid7(), espacio, espacio),
        )
    with psycopg.connect(base) as c, pytest.raises(errors.RaiseException):
        c.execute("DELETE FROM evento")
    with psycopg.connect(base) as c, pytest.raises(errors.RaiseException):
        c.execute("SET LOCAL rag.depuracion = 'on'")
        c.execute("UPDATE evento SET accion = 'y'")  # cambiar nunca se puede
    with psycopg.connect(base) as c:
        c.execute("SET LOCAL rag.depuracion = 'on'")
        c.execute("DELETE FROM evento")


def test_rqf62_quien_ya_usaba_el_sistema_no_vuelve_a_ver_la_introduccion(base_vacia: str) -> None:
    migrar(base_vacia, "0007")
    with psycopg.connect(base_vacia) as c:
        c.execute(
            "INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 'telegram', '1')",
            (uuid7(),),
        )
    migrar(base_vacia)
    with psycopg.connect(base_vacia) as c:
        assert c.execute("SELECT introduccion_vista FROM usuario").fetchall() == [(True,)]
        c.execute(
            "INSERT INTO usuario (id, canal, id_en_canal) VALUES (%s, 'telegram', '2')",
            (uuid7(),),
        )
        nueva = c.execute("SELECT introduccion_vista FROM usuario WHERE id_en_canal = '2'")
        assert nueva.fetchone() == (False,)
