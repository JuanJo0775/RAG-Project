"""RQF-60, RQF-64, RQF-69, RNF-45: la administración ve cifras y fija límites, sobre PostgreSQL."""

from dataclasses import fields
from datetime import UTC, datetime, timedelta
from typing import Literal

import psycopg
import pytest

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.administracion import AdministracionPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.puertos.administracion import ResumenEspacioAjeno
from rag.puertos.espacios import LimiteExcedido
from tests.integracion.conftest import ejecutar

GB = 10**9
Estado = Literal["activo", "suspendido", "revocado"]
AHORA = datetime(2026, 12, 8, 12, tzinfo=UTC)


def test_rnf45_el_resumen_de_un_espacio_ajeno_solo_lleva_cifras(base: str) -> None:
    assert {f.name for f in fields(ResumenEspacioAjeno)} == {
        "nombre",
        "tipo",
        "tamano_bytes",
        "ocupado_bytes",
        "miembros",
        "espacio_id",  # opaco: para poner su parte de IA (RQF-59)
        "parte_ia",
    }

    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        espacios = EspaciosPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        alba = await directorio.crear_administrador("telegram", "200", "Alba")
        beto = await directorio.crear_administrador("telegram", "300", "Beto")
        await espacios.invitar(alba, "h1", AHORA + timedelta(hours=1))
        await espacios.canjear(beto.usuario_id, "h1", AHORA)
        usuarios = {u.nombre: u for u in await administracion.usuarios()}
        assert set(usuarios) == {"Ana", "Alba", "Beto"}
        assert admin.usuario_id == usuarios["Ana"].usuario_id
        resumen = usuarios["Alba"]
        assert [(e.tipo, e.miembros) for e in resumen.espacios] == [("compartido", 2)]
        assert (resumen.asignacion_bytes, resumen.repartido_bytes) == (5 * GB, 5 * GB)
        assert "Beto" not in repr(resumen)  # cuántas personas, no quiénes

    ejecutar(caso())


def test_rqf64_fijar_limites_deja_evento_y_solo_toca_lo_indicado(base: str) -> None:
    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        alba = await directorio.crear_administrador("telegram", "200", "Alba")
        await administracion.fijar_limites(alba.usuario_id, por=admin.usuario_id, max_personas=5)
        await administracion.fijar_limites(
            alba.usuario_id, por=admin.usuario_id, permite_2_copias=False, tamano_max=10 * 2**20
        )
        await administracion.fijar_limites(alba.usuario_id, por=admin.usuario_id)  # sin cambios
        u = next(u for u in await administracion.usuarios() if u.nombre == "Alba")
        assert (u.max_personas, u.max_espacios, u.permite_2_copias) == (5, 2, False)
        assert u.tamano_max == 10 * 2**20 and u.asignacion_bytes == 5 * GB
        async with en_espacio(base, alba.espacio_id) as c:
            filas = await (await c.execute("SELECT accion FROM evento")).fetchall()
        assert filas.count(("limites",)) == 2

    ejecutar(caso())


def test_rqf64_bajar_la_asignacion_no_borra_ni_deja_crear_ni_agrandar(base: str) -> None:
    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        espacios = EspaciosPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        alba = await directorio.crear_administrador("telegram", "200", "Alba")
        await administracion.fijar_limites(
            alba.usuario_id, por=admin.usuario_id, asignacion_bytes=GB
        )
        antes = [(r.nombre, r.tamano_bytes) for r in await espacios.listar(alba)]
        assert antes == [("Alba", 5 * GB)]  # nada se encoge ni se borra
        with pytest.raises(LimiteExcedido):
            await espacios.crear(alba, "Otro", 1)
        with pytest.raises(LimiteExcedido):
            await espacios.redimensionar(alba, 6 * GB)
        await espacios.redimensionar(alba, GB // 2)  # achicar siempre se puede
        await espacios.crear(alba, "Otro", GB // 2)  # y al liberar vuelve a poder crear
        u = next(u for u in await administracion.usuarios() if u.nombre == "Alba")
        assert u.repartido_bytes == GB <= u.asignacion_bytes

    ejecutar(caso())


def test_rqf69_la_nube_compara_lo_asignado_con_la_capacidad(base: str) -> None:
    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        await directorio.crear_administrador("telegram", "100", "Ana")
        await directorio.crear_administrador("telegram", "200", "Alba")
        nube = await administracion.nube(35 * GB)
        assert (nube.asignado, nube.ocupado, nube.capacidad) == (10 * GB, 0, 35 * GB)

    ejecutar(caso())


async def _estado(base: str, usuario_id: object) -> str:
    async with await psycopg.AsyncConnection.connect(base) as c:
        fila = await (
            await c.execute("SELECT estado FROM usuario WHERE id = %s", (usuario_id,))
        ).fetchone()
    assert fila is not None
    return str(fila[0])


def test_rqf63_las_transiciones_validas_y_las_que_no(base: str) -> None:
    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        alba = await directorio.crear_administrador("telegram", "200", "Alba")
        quien = alba.usuario_id
        assert await administracion.cambiar_estado(quien, "suspendido", por=admin.usuario_id)
        assert await _estado(base, quien) == "suspendido"
        assert await administracion.cambiar_estado(quien, "activo", por=admin.usuario_id)
        assert await administracion.cambiar_estado(quien, "suspendido", por=admin.usuario_id)
        assert await administracion.cambiar_estado(quien, "revocado", por=admin.usuario_id)
        destinos: tuple[Estado, ...] = ("activo", "suspendido", "revocado")
        for destino in destinos:  # un revocado no vuelve
            assert not await administracion.cambiar_estado(quien, destino, por=admin.usuario_id)
        assert await _estado(base, quien) == "revocado"
        for destino in ("suspendido", "revocado"):  # nadie se lo hace a sí mismo
            assert not await administracion.cambiar_estado(
                admin.usuario_id, destino, por=admin.usuario_id
            )
        assert await _estado(base, admin.usuario_id) == "activo"

    ejecutar(caso())


def test_rqf63_cambiar_el_estado_corta_la_sesion_y_deja_evento(base: str) -> None:
    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        alba = await directorio.crear_administrador("telegram", "200", "Alba")
        await sistema.entrar_control(base, alba.usuario_id, AHORA + timedelta(minutes=15))
        await sistema.anotar_pendiente(base, alba.usuario_id, "nuevo:5")
        assert await administracion.cambiar_estado(
            alba.usuario_id, "suspendido", por=admin.usuario_id
        )
        async with await psycopg.AsyncConnection.connect(base) as c:
            sesion = await (
                await c.execute(
                    "SELECT modo, control_hasta, pendiente, espacio_activo FROM sesion"
                    " WHERE usuario_id = %s",
                    (alba.usuario_id,),
                )
            ).fetchone()
            assert sesion == ("mi_espacio", None, None, None)
            eventos = await (
                await c.execute(
                    "SELECT accion FROM evento WHERE espacio_id = %s ORDER BY fecha",
                    (alba.espacio_id,),
                )
            ).fetchall()
        assert ("suspender",) in eventos
        await administracion.cambiar_estado(alba.usuario_id, "activo", por=admin.usuario_id)
        await administracion.cambiar_estado(alba.usuario_id, "revocado", por=admin.usuario_id)
        async with await psycopg.AsyncConnection.connect(base) as c:
            acciones = {
                f[0]
                for f in await (
                    await c.execute(
                        "SELECT accion FROM evento WHERE espacio_id = %s", (alba.espacio_id,)
                    )
                ).fetchall()
            }
        assert {"suspender", "reactivar", "revocar"} <= acciones

    ejecutar(caso())
