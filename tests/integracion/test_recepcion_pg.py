"""RQF-01, RQF-39, RQF-40, RNF-22: personas, invitaciones y tareas sobre PostgreSQL."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid7

import psycopg

from rag.adaptadores.postgres.administracion import AdministracionPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.adaptadores.postgres.pin import PinesPostgres
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Espacio, Persona
from rag.dominio.pin import BLOQUEO
from rag.dominio.tarea import Tarea
from rag.puertos.bandeja import Uso
from tests.integracion.conftest import ejecutar

AHORA = datetime(2026, 12, 8, 12, tzinfo=UTC)
FOTO = Adjunto("foto", "ref-1", "foto.jpg", 10, True)


def mensaje(id_: str, remitente: str = "100") -> Mensaje:
    return Mensaje("telegram", remitente, id_, remitente, "Ana", True, "pie", AHORA, (FOTO,))


def test_el_administrador_se_crea_una_sola_vez_y_guarda_el_proposito(base: str) -> None:
    async def caso() -> None:
        directorio = DirectorioPostgres(base)
        assert await directorio.persona("telegram", "100") is None
        uno = await directorio.crear_administrador("telegram", "100", "Ana")
        dos = await directorio.crear_administrador("telegram", "100", "Ana")
        assert uno == dos
        assert await directorio.espacio(uno) == Espacio(None, "", False, None)
        assert await directorio.confirmar_proposito(uno) is None
        await directorio.pedir_proposito(uno, "probar")
        assert await directorio.confirmar_proposito(uno) == "probar"
        await directorio.marcar_sensible(uno, True)
        await directorio.elegir_copias(uno, 2)
        assert await directorio.espacio(uno) == Espacio("probar", None, True, 2)

    ejecutar(caso())


def test_rqf62_una_invitacion_de_persona_se_usa_una_vez_y_crea_su_espacio(base: str) -> None:
    async def caso() -> None:
        directorio, administracion = DirectorioPostgres(base), AdministracionPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        await administracion.invitar_persona("h1", admin.usuario_id, AHORA + timedelta(hours=24))
        await administracion.invitar_persona("h2", admin.usuario_id, AHORA)  # ya vencida
        assert await administracion.canjear_persona("telegram", "200", "Alba", "h2", AHORA) is None
        alba = await administracion.canjear_persona("telegram", "200", "Alba", "h1", AHORA)
        assert alba is not None and alba.rol == "administrador"
        assert alba.espacio_id != admin.espacio_id and alba.usuario_id != admin.usuario_id
        espacios = await EspaciosPostgres(base).listar(alba)
        assert [(e.tipo, e.tamano_bytes) for e in espacios] == [("privado", 5 * 10**9)]
        assert await administracion.canjear_persona("telegram", "300", "Caro", "h1", AHORA) is None
        assert await directorio.persona("telegram", "300") is None
        # Quien ya usa el sistema no entra por una invitación de persona nueva.
        await administracion.invitar_persona("h3", admin.usuario_id, AHORA + timedelta(hours=1))
        assert await administracion.canjear_persona("telegram", "200", "Alba", "h3", AHORA) is None

    ejecutar(caso())


def test_rqf39_miembros_actividad_y_quitar(base: str) -> None:
    async def caso() -> None:
        directorio, espacios = DirectorioPostgres(base), EspaciosPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        beto = await directorio.crear_administrador("telegram", "200", "Beto")
        await espacios.invitar(admin, "h1", AHORA + timedelta(hours=24))
        assert await espacios.canjear(beto.usuario_id, "h1", AHORA) == admin.espacio_id
        async with en_espacio(base, admin.espacio_id) as c:
            fila = await (
                await c.execute("SELECT permisos FROM membresia WHERE rol = 'miembro'")
            ).fetchone()
        assert fila == (["consultar", "incorporar", "corregir", "exportar"],)  # C08 §2
        miembro = Persona(beto.usuario_id, admin.espacio_id, "miembro")
        await BandejaPostgres(base).registrar(miembro, mensaje("1", "200"), ())
        lista = {m.id_en_canal: m for m in await directorio.miembros(admin)}
        assert lista["200"].ultima_actividad == AHORA
        assert lista["100"].ultima_actividad is None
        assert await directorio.revocar(admin, "telegram", "100") is False
        assert await directorio.revocar(admin, "telegram", "200") is True
        persona = await directorio.persona("telegram", "200")
        assert persona is not None and persona.espacio_id == beto.espacio_id  # vuelve al suyo

    ejecutar(caso())


def test_rqf40_el_quinto_fallo_bloquea_24_horas(base: str) -> None:
    async def caso() -> None:
        directorio = DirectorioPostgres(base)
        await directorio.anotar_desconocido("telegram", "300", AHORA)
        for _ in range(4):
            assert not await directorio.anotar_fallo("telegram", "300", AHORA)
        assert not await directorio.bloqueado("telegram", "300", AHORA)
        assert await directorio.anotar_fallo("telegram", "300", AHORA)
        assert await directorio.bloqueado("telegram", "300", AHORA)
        assert not await directorio.bloqueado("telegram", "300", AHORA + timedelta(hours=24))

    ejecutar(caso())


def test_rqf01_un_reenvio_no_crea_otra_tarea_y_la_cola_sobrevive_a_un_proceso_caido(
    base: str,
) -> None:
    async def caso() -> None:
        persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        bandeja = BandejaPostgres(base)
        assert (await bandeja.registrar(persona, mensaje("1"), (FOTO,))).nuevo
        assert not (await bandeja.registrar(persona, mensaje("1"), (FOTO,))).nuevo
        tarea = await bandeja.tomar(AHORA + timedelta(days=3650))
        assert tarea is not None
        assert (tarea.espacio_id, tarea.conversacion, tarea.intentos) == (
            persona.espacio_id,
            "100",
            1,
        )
        assert tarea.adjunto == FOTO
        assert tarea.actor == f"usuario:{persona.usuario_id}"

    ejecutar(caso())


def test_rqf13_una_tarea_tomada_vuelve_si_vence_su_bloqueo(base: str) -> None:
    async def caso() -> None:
        persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        bandeja = BandejaPostgres(base)
        await bandeja.registrar(persona, mensaje("1"), (FOTO,))
        ahora = datetime.now(UTC) + timedelta(seconds=1)
        primera = await bandeja.tomar(ahora)
        assert primera is not None
        assert await bandeja.tomar(ahora) is None
        vence = await bandeja.proxima()
        assert vence is not None and vence > ahora
        de_nuevo = await bandeja.tomar(vence)
        assert de_nuevo is not None and de_nuevo.intentos == 2
        await bandeja.reintentar(de_nuevo, vence + timedelta(minutes=5), "SinCopias")
        assert await bandeja.proxima() == vence + timedelta(minutes=5)
        ultima = await bandeja.tomar(vence + timedelta(minutes=5))
        assert ultima is not None
        async with en_espacio(base, persona.espacio_id) as c:
            await c.execute(
                "INSERT INTO archivo (id, espacio_id, huella, tamano, clave)"
                " VALUES (%s, %s, 'h', 1, 'x')",
                (archivo := uuid7(), persona.espacio_id),
            )
        await bandeja.terminar(ultima, archivo)
        assert await bandeja.proxima() is None

    ejecutar(caso())


def test_rnf22_otro_espacio_no_ve_lo_recibido(base: str) -> None:
    async def caso() -> None:
        persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        await BandejaPostgres(base).registrar(persona, mensaje("1"), (FOTO,))
        async with en_espacio(base, uuid7()) as c:
            for consulta in (
                "SELECT count(*) FROM recepcion",
                "SELECT count(*) FROM tarea",
                "SELECT count(*) FROM invitacion",
            ):
                assert await (await c.execute(consulta)).fetchone() == (0,)

    ejecutar(caso())


def test_rqf01_otro_bot_que_repite_numeros_no_se_confunde_con_un_reenvio(base: str) -> None:
    async def caso() -> None:
        persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        bandeja = BandejaPostgres(base)
        assert (await bandeja.registrar(persona, mensaje("1"), (FOTO,))).nuevo
        despues = replace(mensaje("1"), fecha=AHORA + timedelta(days=1))
        assert (await bandeja.registrar(persona, despues, (FOTO,))).nuevo

    ejecutar(caso())


async def _archivo(base: str, espacio_id: object, huella: str) -> object:
    async with en_espacio(base, espacio_id) as c:  # type: ignore[arg-type]
        await c.execute(
            "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
            " VALUES (%s, %s, %s, 1, 'x', true)",
            (identificador := uuid7(), espacio_id, huella),
        )
    return identificador


def test_un_album_comparte_tanda_y_el_catalogo_muestra_lo_guardado(base: str) -> None:
    async def caso() -> None:
        directorio = DirectorioPostgres(base)
        persona = await directorio.crear_administrador("telegram", "100", "Ana")
        await directorio.elegir_copias(persona, 2)
        bandeja, catalogo = BandejaPostgres(base), CatalogoPostgres(base)
        await asyncio.gather(
            *(bandeja.registrar(persona, mensaje(str(n)), (FOTO,)) for n in range(1, 5))
        )
        assert await catalogo.pendientes(persona) == 4
        tarde = datetime.now(UTC) + timedelta(seconds=5)
        primera, segunda = await bandeja.tomar(tarde), await bandeja.tomar(tarde)
        assert primera is not None and segunda is not None
        assert primera.tanda_id == segunda.tanda_id and primera.copias == 2
        antes = await bandeja.tanda(primera, hecha=True)
        assert (antes.aviso, len(antes.guardados), antes.en_curso) == (None, 1, 3)
        await bandeja.anotar_aviso(primera, "55")
        await bandeja.terminar(primera, await _archivo(base, persona.espacio_id, "a"))  # type: ignore[arg-type]
        await bandeja.reintentar(segunda, tarde + timedelta(hours=1), "SinCopias")
        despues = await bandeja.tanda(primera, hecha=False)
        assert (despues.aviso, despues.en_curso, despues.con_fallo) == ("55", 2, ("foto.jpg",))
        [guardado] = await catalogo.listar(persona)
        assert (guardado.nombre, guardado.tipo, guardado.quien) == ("foto.jpg", "foto", "Ana")
        otro = Persona(persona.usuario_id, uuid7(), "miembro")
        assert await catalogo.listar(otro) == [] and await catalogo.pendientes(otro) == 0

    ejecutar(caso())


MB = 1024 * 1024


def _de(n: int, tamano: int = 4 * MB) -> tuple[Mensaje, tuple[Adjunto, ...]]:
    foto = Adjunto("foto", f"r{n}", f"f{n}.jpg", tamano, True)
    return Mensaje("telegram", "100", str(n), "100", "Ana", True, "", AHORA, (foto,)), (foto,)


async def _espacio_de(base: str, tamano: int, copias: int | None = None) -> Persona:
    persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
    async with en_espacio(base, persona.espacio_id) as c:
        await c.execute(
            "UPDATE espacio SET tamano_bytes = %s, copias = %s WHERE id = %s",
            (tamano, copias, persona.espacio_id),
        )
    return persona


def test_rqf56_un_album_en_paralelo_no_pasa_la_cuota(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 10 * MB)
        bandeja = BandejaPostgres(base)
        resultados = await asyncio.gather(
            *(bandeja.registrar(persona, *_de(n)) for n in range(1, 6))
        )
        assert sum(len(r.admitidos) for r in resultados) == 2
        assert sorted(r.rechazos[0].motivo for r in resultados if r.rechazos) == ["cuota"] * 3
        async with en_espacio(base, persona.espacio_id) as c:
            fila = await (await c.execute("SELECT count(*), sum(reservado) FROM tarea")).fetchone()
        assert fila == (2, 8 * MB)

    ejecutar(caso())


def test_rqf56_la_reserva_cuenta_con_dos_copias(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 10 * MB, copias=2)
        bandeja = BandejaPostgres(base)
        resultados = await asyncio.gather(
            *(bandeja.registrar(persona, *_de(n)) for n in range(1, 4))
        )
        assert sum(len(r.admitidos) for r in resultados) == 1
        assert resultados[0].tamano == 10 * MB

    ejecutar(caso())


def test_rqf64_los_limites_del_usuario_mandan_sobre_el_espacio(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 100 * MB)
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute("UPDATE usuario SET tamano_max = %s, tipos = %s", (MB, ["pdf"]))
        resultado = await BandejaPostgres(base).registrar(persona, *_de(1, 2 * MB))
        assert resultado.admitidos == () and resultado.rechazos[0].motivo == "tamano"
        resultado = await BandejaPostgres(base).registrar(persona, *_de(2, 100))
        assert resultado.rechazos[0].motivo == "tipo"

    ejecutar(caso())


def test_rqf54_un_mensaje_repetido_no_reserva_dos_veces(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 10 * MB)
        bandeja = BandejaPostgres(base)
        primero = await bandeja.registrar(persona, *_de(1))
        segundo = await bandeja.registrar(persona, *_de(1))
        assert primero.nuevo and not segundo.nuevo and segundo.admitidos == ()

    ejecutar(caso())


def test_rqf56_la_tarea_guarda_las_copias_con_que_se_reservo(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 100 * MB, copias=2)
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute("UPDATE usuario SET permite_2_copias = false")
        bandeja = BandejaPostgres(base)
        await bandeja.registrar(persona, *_de(1))
        async with en_espacio(base, persona.espacio_id) as c:  # cambian después de recibir
            await c.execute("UPDATE espacio SET copias = 2")
        tarea = await bandeja.tomar(AHORA + timedelta(days=3650))
        assert tarea is not None and tarea.copias == 1  # no permitida la doble: una sola

    ejecutar(caso())


def test_rqf56_sin_eleccion_la_tarea_lleva_las_copias_por_defecto(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 100 * MB)
        bandeja = BandejaPostgres(base, copias_por_defecto=2)
        await bandeja.registrar(persona, *_de(1))
        tarea = await bandeja.tomar(AHORA + timedelta(days=3650))
        assert tarea is not None and tarea.copias == 2

    ejecutar(caso())


def test_rqf56_rechazar_libera_la_reserva_y_no_deja_la_cola_despierta(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 10 * MB)
        bandeja = BandejaPostgres(base)
        for n in (1, 2):
            await bandeja.registrar(persona, *_de(n))
        assert (await bandeja.registrar(persona, *_de(3))).rechazos[0].motivo == "cuota"
        tarde = AHORA + timedelta(days=3650)
        primera, segunda = await bandeja.tomar(tarde), await bandeja.tomar(tarde)
        assert primera is not None and segunda is not None
        await bandeja.rechazar(primera, "tipo")
        assert (await bandeja.registrar(persona, *_de(4))).admitidos  # cupo liberado
        tanda = await bandeja.tanda(segunda, hecha=False)
        assert tanda.rechazados == (("f1.jpg", "tipo"),) or tanda.rechazados == (
            ("f2.jpg", "tipo"),
        )
        assert await CatalogoPostgres(base).pendientes(persona) == 2  # la rechazada no cuenta
        await bandeja.rechazar(segunda, "tipo")
        await bandeja.rechazar(await _tomar(bandeja), "tipo")
        assert await bandeja.proxima() is None

    async def _tomar(bandeja: BandejaPostgres) -> Tarea:
        tarea = await bandeja.tomar(AHORA + timedelta(days=3650))
        assert tarea is not None
        return tarea

    ejecutar(caso())


def test_rqf57_uso_confirmado_y_umbral_se_anotan_y_se_reinician(base: str) -> None:
    async def caso() -> None:
        persona = await _espacio_de(base, 100)
        bandeja = BandejaPostgres(base)
        await bandeja.registrar(persona, *_de(1, 1))
        tarea = await bandeja.tomar(AHORA + timedelta(days=3650))
        assert tarea is not None
        assert await bandeja.uso(tarea) == Uso(0, 100, 0)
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
        await bandeja.anotar_umbral(tarea, 80)
        assert await bandeja.uso(tarea) == Uso(85, 100, 80)  # sigue sobre el 80 %: no repite
        async with await psycopg.AsyncConnection.connect(base) as c:
            await c.execute("DELETE FROM copia")  # p. ej. una depuración
        assert (await bandeja.uso(tarea)).aviso == 0  # bajó del 80 %: volverá a avisar

    ejecutar(caso())


def test_rqf68_el_pin_bloquea_al_quinto_fallo_y_se_puede_quitar(base: str) -> None:
    async def caso() -> None:
        ahora = datetime(2026, 12, 13, 12, tzinfo=UTC)
        ana = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        pines = PinesPostgres(base)
        await pines.esperar(ana.usuario_id, b"s" * 16, "nuevo")
        for tecla in "1234567":
            await pines.teclear(ana.usuario_id, tecla)
        assert await pines.teclear(ana.usuario_id, "b") == "12345"
        await pines.proponer(ana.usuario_id, b"h" * 64)
        await pines.fijar(ana.usuario_id, ahora, ahora)
        assert [await pines.fallar(ana.usuario_id, ahora) for _ in range(5)][-1] is True
        pin = await pines.leer(ana.usuario_id)
        assert pin and pin.huella == b"h" * 64 and pin.bloqueado_hasta == ahora + BLOQUEO
        await pines.quitar(ana.usuario_id)
        assert await pines.leer(ana.usuario_id) is None

    ejecutar(caso())
