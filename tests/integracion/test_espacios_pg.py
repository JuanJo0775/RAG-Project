"""RQF-53, RQF-65, RNF-47: espacios de un usuario sobre PostgreSQL."""

from datetime import UTC, datetime, timedelta
from uuid import uuid7

import psycopg
import pytest

from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.puertos.espacios import LimiteExcedido
from tests.integracion.conftest import ejecutar

GB = 10**9
AHORA = datetime(2026, 12, 8, 12, tzinfo=UTC)


async def _admin(base: str, remitente: str = "100") -> Persona:
    return await DirectorioPostgres(base).crear_administrador("telegram", remitente, "Ana")


def test_rqf65_crear_dentro_de_la_asignacion_y_del_maximo(base: str) -> None:
    async def caso() -> None:
        persona, espacios = await _admin(base), EspaciosPostgres(base)
        await espacios.redimensionar(persona, 3 * GB)  # el primero nace con toda la asignación
        with pytest.raises(LimiteExcedido) as error:
            await espacios.crear(persona, "Estudio", 3 * GB)
        assert error.value.motivo == "asignacion"
        await espacios.crear(persona, "Estudio", 2 * GB)
        with pytest.raises(LimiteExcedido) as error:
            await espacios.crear(persona, "Otro", 1)
        assert error.value.motivo == "espacios"
        lista = await espacios.listar(persona)
        assert sorted((r.nombre, r.tamano_bytes) for r in lista) == [
            ("Ana", 3 * GB),
            ("Estudio", 2 * GB),
        ]
        assert all(r.rol == "administrador" and r.miembros == 1 for r in lista)

    ejecutar(caso())


def test_rqf65_no_se_baja_por_debajo_de_lo_ocupado_ni_se_borra_nada(base: str) -> None:
    async def caso() -> None:
        persona, espacios = await _admin(base), EspaciosPostgres(base)
        await espacios.redimensionar(persona, 100)
        archivo = uuid7()
        async with en_espacio(base, persona.espacio_id) as c:
            await c.execute(
                "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
                " VALUES (%s, %s, 'h', 85, '\\x00', true)",
                (archivo, persona.espacio_id),
            )
            await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada,"
                " tamano) VALUES (%s, %s, 'a', 'o', 'x', 85)",
                (persona.espacio_id, archivo),
            )
        with pytest.raises(LimiteExcedido) as error:
            await espacios.redimensionar(persona, 80)
        assert error.value.motivo == "ocupado"
        await espacios.redimensionar(persona, 85)
        async with en_espacio(base, persona.espacio_id) as c:
            fila = await (await c.execute("SELECT count(*) FROM copia")).fetchone()
        assert fila == (1,)

    ejecutar(caso())


def test_rqf65_bajar_la_asignacion_no_borra_ni_deja_crear_ni_agrandar(base: str) -> None:
    async def caso() -> None:
        persona, espacios = await _admin(base), EspaciosPostgres(base)
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute("UPDATE usuario SET asignacion_bytes = %s", (GB,))
        with pytest.raises(LimiteExcedido) as error:
            await espacios.crear(persona, "Nuevo", 1)
        assert error.value.motivo in ("asignacion", "espacios")
        with pytest.raises(LimiteExcedido):
            await espacios.redimensionar(persona, 6 * GB)
        assert [r.tamano_bytes for r in await espacios.listar(persona)] == [5 * GB]  # intacto
        await espacios.redimensionar(persona, GB)  # achicar siempre se puede si no pasa lo usado

    ejecutar(caso())


def _mensaje(n: int) -> tuple[Mensaje, tuple[Adjunto, ...]]:
    foto = Adjunto("foto", f"r{n}", f"f{n}.jpg", 10, True)
    return Mensaje("telegram", "100", str(n), "100", "Ana", True, "", AHORA, (foto,)), (foto,)


def test_rqf53_cambiar_de_espacio_cambia_donde_se_guarda_y_no_mezcla(base: str) -> None:
    async def caso() -> None:
        directorio, espacios = DirectorioPostgres(base), EspaciosPostgres(base)
        bandeja = BandejaPostgres(base)
        propia = await _admin(base)
        await espacios.redimensionar(propia, 3 * GB)
        estudio = await espacios.crear(propia, "Estudio", 2 * GB)
        actual = await directorio.persona("telegram", "100")
        assert actual is not None and actual.espacio_id == propia.espacio_id
        await bandeja.registrar(actual, *_mensaje(1))
        activa = await espacios.activar(propia, estudio)
        assert activa is not None and activa.espacio_id == estudio
        despues = await directorio.persona("telegram", "100")
        assert despues is not None and despues.espacio_id == estudio
        await bandeja.registrar(despues, *_mensaje(2))
        async with en_espacio(base, propia.espacio_id) as c:
            nombres = await (await c.execute("SELECT adjunto ->> 'nombre' FROM tarea")).fetchall()
        assert nombres == [("f1.jpg",)]  # lo de Estudio no está en el primero
        async with en_espacio(base, estudio) as c:
            nombres = await (await c.execute("SELECT adjunto ->> 'nombre' FROM tarea")).fetchall()
        assert nombres == [("f2.jpg",)]

    ejecutar(caso())


def test_rnf47_no_se_puede_activar_un_espacio_ajeno(base: str) -> None:
    async def caso() -> None:
        espacios = EspaciosPostgres(base)
        uno, otro = await _admin(base, "100"), await _admin(base, "200")
        assert await espacios.activar(uno, otro.espacio_id) is None
        assert await espacios.activar(uno, uuid7()) is None
        actual = await DirectorioPostgres(base).persona("telegram", "100")
        assert actual is not None and actual.espacio_id == uno.espacio_id
        with pytest.raises(LimiteExcedido):  # ni redimensionar el de otro
            await espacios.redimensionar(
                Persona(uno.usuario_id, otro.espacio_id, "administrador"), GB
            )

    ejecutar(caso())


def test_rqf65_el_nombre_pendiente_se_guarda_y_se_consume(base: str) -> None:
    async def caso() -> None:
        persona, espacios = await _admin(base), EspaciosPostgres(base)
        assert await espacios.pendiente(persona) is None
        await espacios.pedir_nombre(persona, 2 * GB)
        assert await espacios.pendiente(persona) == 2 * GB
        await espacios.pedir_nombre(persona, None)
        assert await espacios.pendiente(persona) is None

    ejecutar(caso())


def test_rqf60_crear_y_cambiar_de_tamano_quedan_como_eventos(base: str) -> None:
    async def caso() -> None:
        persona, espacios = await _admin(base), EspaciosPostgres(base)
        await espacios.redimensionar(persona, 3 * GB)
        nuevo = await espacios.crear(persona, "Estudio", 2 * GB)
        async with en_espacio(base, nuevo) as c:
            acciones = await (await c.execute("SELECT accion FROM evento")).fetchall()
        assert acciones == [("crear_espacio",)]
        async with en_espacio(base, persona.espacio_id) as c:
            acciones = await (await c.execute("SELECT accion FROM evento")).fetchall()
        assert ("redimensionar",) in acciones

    ejecutar(caso())


def test_rqf53_la_tanda_lleva_el_nombre_del_espacio_solo_si_hay_mas_de_uno(base: str) -> None:
    async def caso() -> None:
        persona, espacios, bandeja = (
            await _admin(base),
            EspaciosPostgres(base),
            BandejaPostgres(base),
        )
        await bandeja.registrar(persona, *_mensaje(1))
        tarde = AHORA + timedelta(days=3650)
        tarea = await bandeja.tomar(tarde)
        assert tarea is not None
        assert (await bandeja.tanda(tarea, hecha=False)).etiqueta == ""
        await espacios.redimensionar(persona, 3 * GB)
        await espacios.crear(persona, "Estudio", 2 * GB)
        assert (await bandeja.tanda(tarea, hecha=False)).etiqueta == "📂 Ana\n"

    ejecutar(caso())
