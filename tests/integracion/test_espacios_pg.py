"""RQF-53, RQF-65, RNF-47: espacios de un usuario sobre PostgreSQL."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid7

import psycopg
import pytest

from rag.adaptadores.postgres.administracion import AdministracionPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.dominio.formato import barra
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.puertos.espacios import LimiteExcedido
from tests.integracion.conftest import ejecutar

GB = 10**9
AHORA = datetime(2026, 12, 8, 12, tzinfo=UTC)


async def _admin(base: str, remitente: str = "100", nombre: str = "Ana") -> Persona:
    return await DirectorioPostgres(base).crear_administrador("telegram", remitente, nombre)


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
        await espacios.redimensionar(persona, GB)
        archivo = uuid7()
        async with en_espacio(base, persona.espacio_id) as c:
            await c.execute(
                "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
                " VALUES (%s, %s, 'h', 850000000, '\\x00', true)",
                (archivo, persona.espacio_id),
            )
            await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada,"
                " tamano) VALUES (%s, %s, 'a', 'o', 'x', 850000000)",
                (persona.espacio_id, archivo),
            )
        with pytest.raises(LimiteExcedido) as error:
            await espacios.redimensionar(persona, 8 * 10**8)
        assert error.value.motivo == "ocupado"
        await espacios.redimensionar(persona, 850000000)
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
            await espacios.crear(persona, "Nuevo", GB)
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


async def _compartir(base: str, dueno: Persona, huella: str = "h1") -> EspaciosPostgres:
    espacios = EspaciosPostgres(base)
    await espacios.invitar(dueno, huella, AHORA + timedelta(hours=24))
    return espacios


def test_rqf66_solo_un_usuario_activo_entra_y_el_espacio_pasa_a_compartido(base: str) -> None:
    async def caso() -> None:
        dueno, beto = await _admin(base, "100"), await _admin(base, "200")
        espacios = await _compartir(base, dueno)
        # Un desconocido con el código no entra: la entrada de personas nuevas es otra (ADR-024).
        directorio = DirectorioPostgres(base)
        administracion = AdministracionPostgres(base)
        assert await administracion.canjear_persona("telegram", "300", "Caro", "h1", AHORA) is None
        assert await directorio.persona("telegram", "300") is None
        # Un usuario suspendido tampoco, y el código no se gasta.
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute(
                "UPDATE usuario SET estado = 'suspendido' WHERE id = %s", (beto.usuario_id,)
            )
        assert await espacios.canjear(beto.usuario_id, "h1", AHORA) is None
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute("UPDATE usuario SET estado = 'activo'")
        assert await espacios.canjear(beto.usuario_id, "h1", AHORA) == dueno.espacio_id
        assert await espacios.canjear(beto.usuario_id, "h1", AHORA) is None  # un solo uso
        resumen = next(r for r in await espacios.listar(beto) if r.espacio_id == dueno.espacio_id)
        assert (resumen.tipo, resumen.rol, resumen.miembros) == ("compartido", "miembro", 2)

    ejecutar(caso())


def test_rqf66_una_invitacion_vencida_no_sirve(base: str) -> None:
    async def caso() -> None:
        dueno, beto = await _admin(base, "100"), await _admin(base, "200")
        espacios = await _compartir(base, dueno)
        assert await espacios.canjear(beto.usuario_id, "h1", AHORA + timedelta(hours=25)) is None
        assert await espacios.canjear(beto.usuario_id, "otra", AHORA) is None

    ejecutar(caso())


def test_rqf66_maximo_de_personas(base: str) -> None:
    async def caso() -> None:
        dueno = await _admin(base, "100")
        espacios = EspaciosPostgres(base)
        otros = [await _admin(base, str(n)) for n in (200, 300, 400)]
        for n, otro in enumerate(otros[:2]):  # el dueño y dos más: las 3 personas del máximo
            await espacios.invitar(dueno, f"h{n}", AHORA + timedelta(hours=1))
            assert await espacios.canjear(otro.usuario_id, f"h{n}", AHORA) == dueno.espacio_id
        with pytest.raises(LimiteExcedido) as error:
            await espacios.invitar(dueno, "h9", AHORA + timedelta(hours=1))
        assert error.value.motivo == "personas"

    ejecutar(caso())


def test_rqf66_un_invitado_no_puede_invitar_a_otros(base: str) -> None:
    async def caso() -> None:
        dueno, beto = await _admin(base, "100"), await _admin(base, "200")
        espacios = await _compartir(base, dueno)
        await espacios.canjear(beto.usuario_id, "h1", AHORA)
        como_miembro = Persona(beto.usuario_id, dueno.espacio_id, "miembro")
        with pytest.raises(LimiteExcedido) as error:
            await espacios.invitar(como_miembro, "h2", AHORA + timedelta(hours=1))
        assert error.value.motivo == "dueno"

    ejecutar(caso())


async def _guardar_como(base: str, quien: Persona, n: int, tamano: int) -> None:
    """Deja un archivo ya guardado por `quien` en el espacio de `quien`."""
    await BandejaPostgres(base).registrar(quien, *_mensaje(n))
    tarea = await BandejaPostgres(base).tomar(AHORA + timedelta(days=3650))
    assert tarea is not None
    archivo = uuid7()
    async with en_espacio(base, quien.espacio_id) as c:
        await c.execute(
            "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
            " VALUES (%s, %s, %s, %s, '\\x00', true)",
            (archivo, quien.espacio_id, f"h{n}", tamano),
        )
        await c.execute(
            "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada, tamano)"
            " VALUES (%s, %s, 'a', %s, 'x', %s)",
            (quien.espacio_id, archivo, f"o{n}", tamano),
        )
        await c.execute(
            "UPDATE tarea SET estado = 'hecha', archivo_id = %s, reservado = 0 WHERE id = %s",
            (archivo, tarea.id),
        )


def test_rnf48_quitar_es_inmediato_y_conserva_lo_subido_a_nombre_de_quien_lo_subio(
    base: str,
) -> None:
    async def caso() -> None:
        directorio, catalogo = DirectorioPostgres(base), CatalogoPostgres(base)
        dueno, beto = await _admin(base, "100"), await _admin(base, "200", "Beto")
        espacios = await _compartir(base, dueno)
        await espacios.canjear(beto.usuario_id, "h1", AHORA)
        como_beto = Persona(beto.usuario_id, dueno.espacio_id, "miembro")
        await _guardar_como(base, como_beto, 1, 40)
        assert [g.quien for g in await catalogo.listar(dueno)] == ["Beto"]
        assert await directorio.revocar(dueno, "telegram", "200") is True
        async with await psycopg.AsyncConnection.connect(base) as c:
            fila = await (
                await c.execute("SELECT count(*) FROM membresia WHERE baja IS NOT NULL")
            ).fetchone()
        assert fila == (1,)  # la fila sigue: solo tiene baja
        # Sus botones viejos ya no lo llevan al espacio, ni puede volver a elegirlo.
        ahora = await directorio.persona("telegram", "200")
        assert ahora is not None and ahora.espacio_id == beto.espacio_id
        assert await espacios.activar(beto, dueno.espacio_id) is None
        # Lo que subió se queda, con su nombre, y sigue contando en la cuota del dueño.
        assert len(await catalogo.listar(dueno)) == 1
        resumen = next(r for r in await espacios.listar(dueno) if r.espacio_id == dueno.espacio_id)
        assert resumen.ocupado_bytes == 40 and (resumen.tipo, resumen.miembros) == ("privado", 1)
        assert [m.id_en_canal for m in await directorio.miembros(dueno)] == ["100"]

    ejecutar(caso())


def test_rqf66_un_miembro_puede_salir_y_el_dueno_no(base: str) -> None:
    async def caso() -> None:
        dueno, beto = await _admin(base, "100"), await _admin(base, "200")
        espacios = await _compartir(base, dueno)
        await espacios.canjear(beto.usuario_id, "h1", AHORA)
        como_beto = Persona(beto.usuario_id, dueno.espacio_id, "miembro")
        assert await espacios.salir(dueno) is False
        assert await espacios.salir(como_beto) is True
        assert await espacios.salir(como_beto) is False  # ya no es miembro
        assert await espacios.activar(beto, dueno.espacio_id) is None
        async with en_espacio(base, dueno.espacio_id) as c:
            acciones = {
                fila[0] for fila in await (await c.execute("SELECT accion FROM evento")).fetchall()
            }
        assert {"invitar", "unirse", "salir"} <= acciones

    ejecutar(caso())


def test_rqf66_quien_vuelve_a_entrar_recupera_su_lugar(base: str) -> None:
    async def caso() -> None:
        dueno, beto = await _admin(base, "100"), await _admin(base, "200")
        espacios = EspaciosPostgres(base)
        for huella in ("h1", "h2"):
            await espacios.invitar(dueno, huella, AHORA + timedelta(hours=1))
        await espacios.canjear(beto.usuario_id, "h1", AHORA)
        await espacios.salir(Persona(beto.usuario_id, dueno.espacio_id, "miembro"))
        assert await espacios.canjear(beto.usuario_id, "h2", AHORA) == dueno.espacio_id
        assert [
            r.miembros for r in await espacios.listar(beto) if r.espacio_id == dueno.espacio_id
        ] == [2]

    ejecutar(caso())


async def _con_dos_espacios(base: str) -> tuple[Persona, EspaciosPostgres, Persona]:
    espacios = EspaciosPostgres(base)
    ana = await _admin(base)
    await espacios.redimensionar(ana, 2 * GB)
    estudio = await espacios.crear(ana, "Estudio", 3 * GB)
    activa = await espacios.activar(ana, estudio)
    assert activa is not None
    return ana, espacios, activa


def test_rqf65_borrar_marca_papelera_con_fecha_a_siete_dias_y_recuperar_la_limpia(
    base: str,
) -> None:
    async def caso() -> None:
        ana, espacios, estudio = await _con_dos_espacios(base)
        for escrito, motivo in (("otro", "nombre"), ("", "nombre")):
            with pytest.raises(LimiteExcedido) as error:
                await espacios.borrar(estudio, escrito, AHORA)
            assert error.value.motivo == motivo
        await espacios.borrar(estudio, "  ESTUDIO ", AHORA)
        async with await psycopg.AsyncConnection.connect(base) as c:
            fila = await (
                await c.execute(
                    "SELECT estado, borrar_en FROM espacio WHERE id = %s", (estudio.espacio_id,)
                )
            ).fetchone()
        assert fila == ("en_papelera", AHORA + timedelta(days=7))
        assert [r.nombre for r in await espacios.listar(ana)] == ["Ana"]
        enpapelera = await espacios.papelera(ana)
        assert [(r.nombre, r.borrar_en) for r in enpapelera] == [
            ("Estudio", AHORA + timedelta(days=7))
        ]
        assert await espacios.recuperar(ana, estudio.espacio_id, AHORA + timedelta(days=1))
        assert await espacios.papelera(ana) == []
        assert {r.nombre for r in await espacios.listar(ana)} == {"Ana", "Estudio"}

    ejecutar(caso())


def test_rqf65_solo_el_dueno_borra_y_nunca_el_unico_espacio(base: str) -> None:
    async def caso() -> None:
        dueno, beto = await _admin(base, "100"), await _admin(base, "200", "Beto")
        espacios = await _compartir(base, dueno)
        await espacios.canjear(beto.usuario_id, "h1", AHORA)
        como_miembro = await espacios.activar(beto, dueno.espacio_id)
        assert como_miembro is not None
        with pytest.raises(LimiteExcedido) as error:
            await espacios.borrar(como_miembro, "Ana", AHORA)
        assert error.value.motivo == "dueno"
        with pytest.raises(LimiteExcedido) as error:
            await espacios.borrar(dueno, "Ana", AHORA)
        assert error.value.motivo == "unico"

    ejecutar(caso())


def test_rqf65_en_papelera_el_tamano_sigue_contado_pero_el_maximo_de_espacios_no(
    base: str,
) -> None:
    async def caso() -> None:
        ana, espacios, estudio = await _con_dos_espacios(base)
        await espacios.borrar(estudio, "Estudio", AHORA)
        cupo = await espacios.cupo(ana)
        assert (cupo.repartido, cupo.espacios) == (5 * GB, 1)  # el tamaño cuenta; el lugar, no
        with pytest.raises(LimiteExcedido) as error:
            await espacios.crear(ana, "Otro", GB)
        assert error.value.motivo == "asignacion"  # no cabe mientras no se depure
        await espacios.redimensionar(ana, GB)  # lo suyo se puede reducir para hacer sitio
        await espacios.crear(ana, "Otro", GB)

    ejecutar(caso())


def test_rqf65_no_se_recupera_lo_vencido_ni_si_ya_no_cabe_el_lugar(base: str) -> None:
    async def caso() -> None:
        ana, espacios, estudio = await _con_dos_espacios(base)
        await espacios.borrar(estudio, "Estudio", AHORA)
        assert not await espacios.recuperar(ana, estudio.espacio_id, AHORA + timedelta(days=8))
        await espacios.redimensionar(ana, GB)
        await espacios.crear(ana, "Otro", GB)  # 2 espacios activos: el máximo
        with pytest.raises(LimiteExcedido) as error:
            await espacios.recuperar(ana, estudio.espacio_id, AHORA + timedelta(days=1))
        assert error.value.motivo == "espacios"

    ejecutar(caso())


def test_rqf65_vaciar_exige_el_nombre_y_marca_el_espacio(base: str) -> None:
    async def caso() -> None:
        ana, espacios = await _admin(base), EspaciosPostgres(base)
        with pytest.raises(LimiteExcedido) as error:
            await espacios.vaciar(ana, "otro")
        assert error.value.motivo == "nombre"
        await espacios.vaciar(ana, "ana")  # vale con su único espacio
        async with await psycopg.AsyncConnection.connect(base) as c:
            fila = await (
                await c.execute(
                    "SELECT vaciar_pendiente FROM espacio WHERE id = %s", (ana.espacio_id,)
                )
            ).fetchone()
        assert fila == (True,)

    ejecutar(caso())


def test_rqf62_renombrar_solo_lo_hace_el_dueno_y_deja_evento(base: str) -> None:
    async def caso() -> None:
        directorio, espacios = DirectorioPostgres(base), EspaciosPostgres(base)
        ana = await directorio.crear_administrador("telegram", "100", "Ana")
        assert not await espacios.introduccion_vista(ana.usuario_id)
        await espacios.marcar_introduccion(ana.usuario_id)
        assert await espacios.introduccion_vista(ana.usuario_id)
        await espacios.renombrar(ana, "Personal")
        assert [r.nombre for r in await espacios.listar(ana)] == ["Personal"]
        await espacios.pedir_primer_nombre(ana, True)
        assert await espacios.esperando_primer_nombre(ana)
        await espacios.pedir_primer_nombre(ana, False)
        assert not await espacios.esperando_primer_nombre(ana)
        otra = replace(ana, usuario_id=uuid7())
        await espacios.renombrar(otra, "Robado")
        assert [r.nombre for r in await espacios.listar(ana)] == ["Personal"]
        async with await psycopg.AsyncConnection.connect(base) as c:
            filas = await (await c.execute("SELECT accion FROM evento")).fetchall()
        assert ("renombrar",) in filas

    ejecutar(caso())


def test_rqf66_crear_con_reparto_reduce_y_crea_en_una_transaccion(base: str) -> None:
    async def caso() -> None:
        ana = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        espacios = EspaciosPostgres(base)
        plan = await espacios.vista_previa(ana, 2 * GB)
        assert plan is not None and [t for *_, t in plan.despues] == [3 * GB]
        assert [r.tamano_bytes for r in await espacios.listar(ana)] == [5 * GB]
        await espacios.crear_con_reparto(ana, "Trabajo", 2 * GB)
        assert [r.tamano_bytes for r in await espacios.listar(ana)] == [3 * GB, 2 * GB]
        with pytest.raises(LimiteExcedido) as error:
            await espacios.crear_con_reparto(ana, "Otro", GB)
        assert error.value.motivo == "espacios"

    ejecutar(caso())


def test_rqf66_dos_creaciones_a_la_vez_no_pasan_de_la_asignacion(base: str) -> None:
    async def caso() -> None:
        ana = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute("UPDATE usuario SET max_espacios = 5")
        espacios = EspaciosPostgres(base)
        resultados = await asyncio.gather(
            # Iguales y casi totales: en cualquier orden la segunda ya no cabe.
            espacios.crear_con_reparto(ana, "Uno", 5 * GB - 5 * 10**8),
            espacios.crear_con_reparto(ana, "Dos", 5 * GB - 5 * 10**8),
            return_exceptions=True,
        )
        assert sum(isinstance(r, LimiteExcedido) for r in resultados) == 1
        assert sum(r.tamano_bytes for r in await espacios.listar(ana)) == 5 * GB

    ejecutar(caso())


def test_rqf66_no_reduce_por_debajo_de_lo_guardado(base: str) -> None:
    async def caso() -> None:
        ana = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        archivo = uuid7()
        async with en_espacio(base, ana.espacio_id) as c:
            await c.execute(
                "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
                " VALUES (%s, %s, 'h', %s, '\\x00', true)",
                (archivo, ana.espacio_id, 4 * GB),
            )
            await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada,"
                " tamano) VALUES (%s, %s, 'a', 'o', 'x', %s)",
                (ana.espacio_id, archivo, 4 * GB),
            )
        espacios = EspaciosPostgres(base)
        assert await espacios.vista_previa(ana, 2 * GB) is None
        with pytest.raises(LimiteExcedido):
            await espacios.crear_con_reparto(ana, "Trabajo", 2 * GB)
        plan = await espacios.vista_previa(ana, GB)
        assert plan is not None and [t for *_, t in plan.despues] == [4 * GB]

    ejecutar(caso())


def test_rqf66_con_archivos_guardados_la_barra_se_puede_dibujar(base: str) -> None:
    """La base suma en `numeric`: lo ocupado debe llegar como entero, o la pantalla se cae."""

    async def caso() -> None:
        ana, espacios = await _admin(base), EspaciosPostgres(base)
        archivo = uuid7()
        async with en_espacio(base, ana.espacio_id) as c:
            await c.execute(
                "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
                " VALUES (%s, %s, 'h', 85, '\\x00', true)",
                (archivo, ana.espacio_id),
            )
            await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada,"
                " tamano) VALUES (%s, %s, 'a', 'o', 'x', 85)",
                (ana.espacio_id, archivo),
            )
        (resumen,) = await espacios.listar(ana)
        assert type(resumen.ocupado_bytes) is int and resumen.ocupado_bytes == 85
        assert barra(resumen.ocupado_bytes, 100).startswith("🟩")  # entero: se puede dibujar

    ejecutar(caso())
