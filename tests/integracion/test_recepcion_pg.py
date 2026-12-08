"""RQF-01, RQF-39, RQF-40, RNF-22: personas, invitaciones y tareas sobre PostgreSQL."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid7

from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.dominio.mensaje import Adjunto, Mensaje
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
        await directorio.guardar_proposito(uno, "probar")
        persona = await directorio.persona("telegram", "100")
        assert persona is not None
        assert (persona.rol, persona.proposito) == ("administrador", "probar")
        await directorio.marcar_sensible(persona, True)
        async with en_espacio(base, persona.espacio_id) as c:
            fila = await (await c.execute("SELECT sensible FROM espacio")).fetchone()
        assert fila == (True,)

    ejecutar(caso())


def test_rqf39_invitacion_de_un_uso_miembros_y_revocacion(base: str) -> None:
    async def caso() -> None:
        directorio = DirectorioPostgres(base)
        admin = await directorio.crear_administrador("telegram", "100", "Ana")
        await directorio.invitar(admin, "h1", AHORA + timedelta(hours=24))
        await directorio.invitar(admin, "h2", AHORA)
        assert await directorio.canjear("telegram", "200", "Beto", "h2", AHORA) is None
        miembro = await directorio.canjear("telegram", "200", "Beto", "h1", AHORA)
        assert miembro is not None and miembro.espacio_id == admin.espacio_id
        assert miembro.rol == "miembro"
        assert await directorio.canjear("telegram", "300", "Caro", "h1", AHORA) is None
        await BandejaPostgres(base).registrar(miembro, mensaje("1", "200"), ())
        lista = {m.id_en_canal: m for m in await directorio.miembros(admin)}
        assert lista["200"].ultima_actividad == AHORA
        assert lista["100"].ultima_actividad is None
        assert await directorio.revocar(admin, "telegram", "100") is False
        assert await directorio.revocar(admin, "telegram", "200") is True
        assert await directorio.persona("telegram", "200") is None

    ejecutar(caso())


def test_rqf40_el_quinto_fallo_bloquea_24_horas(base: str) -> None:
    async def caso() -> None:
        directorio = DirectorioPostgres(base)
        await directorio.anotar_desconocido("telegram", "300", AHORA)
        for _ in range(4):
            await directorio.anotar_fallo("telegram", "300", AHORA)
        assert not await directorio.bloqueado("telegram", "300", AHORA)
        await directorio.anotar_fallo("telegram", "300", AHORA)
        assert await directorio.bloqueado("telegram", "300", AHORA)
        assert not await directorio.bloqueado("telegram", "300", AHORA + timedelta(hours=24))

    ejecutar(caso())


def test_rqf01_un_reenvio_no_crea_otra_tarea_y_la_cola_sobrevive_a_un_proceso_caido(
    base: str,
) -> None:
    async def caso() -> None:
        persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        bandeja = BandejaPostgres(base)
        assert await bandeja.registrar(persona, mensaje("1"), (FOTO,)) is True
        assert await bandeja.registrar(persona, mensaje("1"), (FOTO,)) is False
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
        await bandeja.reintentar(de_nuevo, vence + timedelta(minutes=5), "SinDosCopias")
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
        assert await bandeja.registrar(persona, mensaje("1"), (FOTO,)) is True
        despues = replace(mensaje("1"), fecha=AHORA + timedelta(days=1))
        assert await bandeja.registrar(persona, despues, (FOTO,)) is True

    ejecutar(caso())
