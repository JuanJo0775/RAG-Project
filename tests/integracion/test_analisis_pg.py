"""RQF-07, RQF-08, RQF-13: la cola de análisis, lo que guarda y lo que se borra con su archivo."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.analisis import AnalisisPostgres
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.dominio.archivo import Copia
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.puertos.analisis import Trabajo
from tests.integracion.conftest import ejecutar


def _ahora() -> datetime:
    return datetime.now(UTC) + timedelta(seconds=2)


async def _persona(base: str) -> Persona:
    return await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")


async def _guardar(base: str, persona: Persona, nombre: str, tipo: str, n: str) -> UUID:
    """Un archivo recibido y ya conservado, como lo deja el trabajador."""
    bandeja = BandejaPostgres(base)
    repositorio = RepositorioPostgres(base)
    adjunto = Adjunto(tipo, "ref", nombre, 10, False, 7)
    mensaje = Mensaje("telegram", "100", n, "100", "Ana", True, "", datetime.now(UTC), (adjunto,))
    await bandeja.registrar(persona, mensaje, (adjunto,))
    tarea = await bandeja.tomar(_ahora())
    assert tarea is not None
    archivo = await repositorio.registrar(persona.espacio_id, n * 64, 10, b"k")
    await repositorio.anotar_copia(
        persona.espacio_id, archivo.id, Copia("rag-gmail", f"o{n}", "h", 40)
    )
    await repositorio.marcar_conservado(persona.espacio_id, archivo.id, "prueba")
    await bandeja.terminar(tarea, archivo.id)
    return archivo.id


async def _tomar(repo: AnalisisPostgres) -> Trabajo:
    trabajo = await repo.tomar(_ahora())
    assert trabajo is not None
    return trabajo


def test_rqf07_lo_conservado_queda_en_cola_y_se_guarda_lo_entendido(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo, catalogo = AnalisisPostgres(base), CatalogoPostgres(base)
        archivo = await _guardar(base, persona, "Acta.pdf", "documento", "1")
        await _guardar(base, persona, "clase.pptx", "documento", "2")  # aún no se lee
        trabajo = await _tomar(repo)
        assert (trabajo.archivo_id, trabajo.clase, trabajo.nombre) == (archivo, "pdf", "Acta.pdf")
        assert (trabajo.sensible, trabajo.descartar, trabajo.duracion) == (False, False, 7)
        assert await repo.tomar(_ahora()) is None
        assert await repo.queda_algo(persona.espacio_id, "100") is True
        await repo.guardar(trabajo, "Sobre el taller", "La reunión es en JULIO", False, None)
        await repo.anotar_uso(persona.espacio_id, "modelo-x", "pdf", 12)
        assert await repo.queda_algo(persona.espacio_id, "100") is False
        detalle = await catalogo.detalle(persona, archivo)
        assert detalle is not None and detalle.resumen == "Sobre el taller"
        assert detalle.texto == "La reunión es en JULIO" and not detalle.descartado
        assert await catalogo.con_palabra(persona, "reunion") == {archivo}  # sin tildes
        assert await catalogo.con_palabra(persona, "taller") == {archivo}  # también el resumen
        assert await catalogo.con_palabra(persona, "%") == set()  # no es un comodín

    ejecutar(caso())


def test_rqf13_un_analisis_que_falla_vuelve_cuando_le_toca(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = AnalisisPostgres(base)
        await _guardar(base, persona, "a.pdf", "documento", "1")
        trabajo = await _tomar(repo)
        luego = _ahora() + timedelta(hours=1)
        await repo.reintentar(trabajo, luego, "ErrorDeIA")
        assert await repo.tomar(_ahora()) is None
        assert await repo.proxima() == luego
        otra = await repo.tomar(luego)
        assert otra is not None and otra.intentos == 2
        await repo.cerrar(otra, "fallida", "no se puede leer")
        assert await repo.proxima() is None

    ejecutar(caso())


def test_rqf08_borrar_el_audio_deja_el_texto_y_libera_las_nubes(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo, catalogo = AnalisisPostgres(base), CatalogoPostgres(base)
        repositorio = RepositorioPostgres(base)
        archivo = await _guardar(base, persona, "voz.ogg", "voz", "1")
        trabajo = await _tomar(repo)
        await repo.guardar(trabajo, "Una nota", "[00:00] hola", True, None)
        assert (await catalogo.listar(persona))[0].archivo_id == archivo
        await repo.quitar_copia(persona.espacio_id, archivo, "rag-gmail")
        await repo.audio_descartado(trabajo)
        assert await repositorio.copias(persona.espacio_id, archivo) == []
        assert (await repositorio.usado())["rag-gmail"] == 0
        detalle = await catalogo.detalle(persona, archivo)
        assert detalle is not None and detalle.descartado and detalle.texto == "[00:00] hola"
        assert await repo.tomar(_ahora()) is None
        # El mismo audio enviado otra vez: se vuelve a conservar y se vuelve a borrar.
        await _guardar(base, persona, "voz.ogg", "voz", "1b")

    ejecutar(caso())


def test_adr026_borrar_un_archivo_borra_lo_que_se_entendio_de_el(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _guardar(base, persona, "a.pdf", "documento", "1")
        with psycopg.connect(base) as c:
            c.execute("DELETE FROM tarea")
            c.execute("DELETE FROM copia")
            c.execute("DELETE FROM archivo")
            fila = c.execute("SELECT count(*) FROM analisis").fetchone()
        assert fila == (0,)

    ejecutar(caso())


def test_adr014_otro_espacio_no_ve_lo_entendido_y_lo_sensible_se_marca(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo, catalogo = AnalisisPostgres(base), CatalogoPostgres(base)
        archivo = await _guardar(base, persona, "a.pdf", "documento", "1")
        assert await repo.permitido(persona.espacio_id) is True
        await DirectorioPostgres(base).marcar_sensible(persona, True)
        assert await repo.permitido(persona.espacio_id) is False
        trabajo = await _tomar(repo)
        assert trabajo.sensible is True
        await repo.guardar(trabajo, "secreto", "secreto", False, None)
        ajeno = replace(persona, espacio_id=uuid7())
        assert await catalogo.detalle(ajeno, archivo) is None
        assert await catalogo.con_palabra(ajeno, "secreto") == set()

    ejecutar(caso())


def test_rqf08_el_respaldo_no_busca_el_audio_que_ya_es_solo_texto(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = AnalisisPostgres(base)
        archivo = await _guardar(base, persona, "voz.ogg", "voz", "1")
        trabajo = await _tomar(repo)
        await repo.guardar(trabajo, "Nota", "texto", True, None)
        assert [f[1] for f in await sistema.originales_conservados(base)] == [archivo]
        await repo.quitar_copia(persona.espacio_id, archivo, "rag-gmail")
        await repo.audio_descartado(trabajo)
        assert await sistema.originales_conservados(base) == []

    ejecutar(caso())
