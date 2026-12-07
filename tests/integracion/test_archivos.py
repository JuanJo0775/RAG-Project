"""Registro de archivos y copias en PostgreSQL (RQF-02, RQF-03, RNF-27)."""

from uuid import UUID, uuid7

import psycopg
import pytest
from psycopg import errors

from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.archivo import Copia
from tests.integracion.conftest import ejecutar

HUELLA = "a" * 64


async def espacio_nuevo(base: str) -> UUID:
    espacio = uuid7()
    async with en_espacio(base, espacio) as c:
        await c.execute("INSERT INTO espacio (id, nombre) VALUES (%s, 'e')", (espacio,))
    return espacio


def test_rqf03_la_huella_es_unica_en_su_espacio_y_no_entre_espacios(base: str) -> None:
    async def caso() -> None:
        repositorio = RepositorioPostgres(base)
        uno, otro = await espacio_nuevo(base), await espacio_nuevo(base)
        primero = await repositorio.registrar(uno, HUELLA, 10, b"clave-1")
        repetido = await repositorio.registrar(uno, HUELLA, 10, b"clave-2")
        ajeno = await repositorio.registrar(otro, HUELLA, 10, b"clave-3")
        assert repetido == primero
        assert primero.clave == b"clave-1"
        assert ajeno.id != primero.id

    ejecutar(caso())


def test_rnf27_otro_espacio_no_ve_el_archivo_ni_sus_copias(base: str) -> None:
    async def caso() -> None:
        repositorio = RepositorioPostgres(base)
        uno, otro = await espacio_nuevo(base), await espacio_nuevo(base)
        archivo = await repositorio.registrar(uno, HUELLA, 10, b"c")
        await repositorio.anotar_copia(uno, archivo.id, Copia("mega", "obj", HUELLA, 38))
        assert await repositorio.buscar(otro, archivo.id) is None
        assert await repositorio.copias(otro, archivo.id) == []
        assert await repositorio.buscar(uno, archivo.id) == archivo
        with pytest.raises((errors.ForeignKeyViolation, errors.InsufficientPrivilege)):
            await repositorio.anotar_copia(otro, archivo.id, Copia("box", "obj", HUELLA, 38))

    ejecutar(caso())


def test_una_copia_repetida_no_suma_uso(base: str) -> None:
    async def caso() -> None:
        repositorio = RepositorioPostgres(base)
        uno, otro = await espacio_nuevo(base), await espacio_nuevo(base)
        copia = Copia("mega", "obj", HUELLA, 38)
        for espacio in (uno, otro):
            archivo = await repositorio.registrar(espacio, HUELLA, 10, b"c")
            await repositorio.anotar_copia(espacio, archivo.id, copia)
            await repositorio.anotar_copia(espacio, archivo.id, copia)
            assert await repositorio.copias(espacio, archivo.id) == [copia]
        assert await repositorio.usado() == {"mega": 76}

    ejecutar(caso())


def test_conservar_cambia_el_estado_y_deja_un_solo_evento(base: str) -> None:
    async def preparar() -> tuple[UUID, UUID]:
        repositorio = RepositorioPostgres(base)
        espacio = await espacio_nuevo(base)
        archivo = await repositorio.registrar(espacio, HUELLA, 10, b"c")
        await repositorio.marcar_conservado(espacio, archivo.id, "usuario-1")
        await repositorio.marcar_conservado(espacio, archivo.id, "usuario-1")
        guardado = await repositorio.buscar(espacio, archivo.id)
        assert guardado is not None and guardado.conservado
        return espacio, archivo.id

    espacio, archivo = ejecutar(preparar())
    with psycopg.connect(base) as c:
        eventos = c.execute("SELECT espacio_id, objetivo_id, actor, accion FROM evento").fetchall()
    assert eventos == [(espacio, archivo, "usuario-1", "conservar")]
