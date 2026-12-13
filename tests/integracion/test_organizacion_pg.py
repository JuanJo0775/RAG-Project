"""RQF-06, RQF-16, RQF-17: contextos, registro de lo organizado y su borrado."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.analisis import AnalisisPostgres
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres
from rag.dominio.organizacion import Asignado, Catalogo, Dimension, Entidad
from rag.puertos.organizacion import Contexto, Ficha, Registro
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _guardar, _persona


def _despues(minutos: int = 10) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=minutos)


async def _entender(base: str) -> None:
    repo = AnalisisPostgres(base)
    while trabajo := await repo.tomar(_despues()):
        await repo.guardar(trabajo, "Taller de lectura", "clase de castellano", False, None)


def _registro(archivos: list[UUID], catalogo: Catalogo) -> Registro:
    """Como lo arma la aplicación: reutiliza la entidad si ya está."""
    dimension = Dimension(uuid7(), "Asignatura")
    entidad = next(iter(catalogo.entidades), None)
    nuevas: tuple[Entidad, ...] = (
        () if entidad else (Entidad(uuid7(), "Castellano", dimension.id, "valor"),)
    )
    entidad = entidad or nuevas[0]
    valor = (Asignado(entidad, "confirmada", 0.9, "lo dijo"), "pertenece_a")
    return Registro(
        tuple(
            Ficha(a, "Taller", "ia", date(2026, 7, 12), "dia", "usuario", "taller", (valor,))
            for a in archivos
        ),
        nuevas,
        (dimension,) if nuevas else (),
    )


def _contar(base: str, tabla: str) -> int:
    consultas = {
        "elemento": "SELECT count(*) FROM elemento",
        "version": "SELECT count(*) FROM version",
        "entidad": "SELECT count(*) FROM entidad",
        "relacion": "SELECT count(*) FROM relacion",
        "contexto": "SELECT count(*) FROM contexto",
        "dimension": "SELECT count(*) FROM dimension",
    }
    with psycopg.connect(base) as c:
        fila = c.execute(consultas[tabla]).fetchone()
    assert fila is not None
    return int(fila[0])


async def _tomar(repo: OrganizacionPostgres) -> Contexto:
    contexto = await repo.tomar(_despues())
    assert contexto is not None
    return contexto


def test_rqf06_lo_enviado_seguido_es_un_contexto_y_espera_a_entenderse(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = OrganizacionPostgres(base)
        uno = await _guardar(base, persona, "Acta.pdf", "documento", "1")
        dos = await _guardar(base, persona, "foto.jpg", "foto", "2")
        assert _contar(base, "contexto") == 1
        assert await repo.tomar(_despues()) is None  # aún no se han entendido
        assert await repo.proxima() is None  # y por eso no hay que despertar solo
        await _entender(base)
        assert await repo.tomar(datetime.now(UTC)) is None  # la persona puede seguir enviando
        proxima = await repo.proxima()
        assert proxima is not None and proxima > datetime.now(UTC)
        contexto = await _tomar(repo)
        material = await repo.material(contexto)
        assert [p.archivo_id for p in material.piezas] == [uno, dos]
        assert material.piezas[0].resumen == "Taller de lectura"
        assert await repo.tomar(_despues()) is None

    ejecutar(caso())


def test_rqf06_terminar_cierra_sin_esperar_y_lo_siguiente_es_otro_contexto(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = OrganizacionPostgres(base)
        await _guardar(base, persona, "Acta.pdf", "documento", "1")
        await _entender(base)
        await repo.terminar_envio(persona.espacio_id, "100")
        assert await repo.tomar(datetime.now(UTC) + timedelta(seconds=2)) is not None
        await _guardar(base, persona, "Otra.pdf", "documento", "2")
        assert _contar(base, "contexto") == 2

    ejecutar(caso())


def test_rqf17_registrar_no_repite_ni_elementos_ni_entidades(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = OrganizacionPostgres(base)
        uno = await _guardar(base, persona, "Acta.pdf", "documento", "1")
        await _entender(base)
        primero = await _tomar(repo)
        assert await repo.registrar(primero, lambda c, _: _registro([uno], c)) is not None
        assert await repo.registrar(primero, lambda c, _: _registro([uno], c)) is None  # ya hecho
        await repo.terminar_envio(persona.espacio_id, "100")
        # El mismo archivo otra vez y uno nuevo: un elemento más, la misma entidad.
        await _guardar(base, persona, "Acta.pdf", "documento", "1")
        dos = await _guardar(base, persona, "foto.jpg", "foto", "2")
        await _entender(base)
        segundo = await _tomar(repo)
        await repo.registrar(segundo, lambda c, _: _registro([uno, dos], c))
        assert [_contar(base, t) for t in ("elemento", "version", "entidad", "relacion")] == [
            2,
            2,
            1,
            2,
        ]
        catalogo = await repo.catalogo(persona.espacio_id)
        assert [e.nombre for e in catalogo.entidades] == ["Castellano"]
        assert [d.nombre for d in catalogo.dimensiones] == ["Asignatura"]

    ejecutar(caso())


def test_los_alias_quedan_en_la_entidad(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = OrganizacionPostgres(base)
        archivo = await _guardar(base, persona, "Acta.pdf", "documento", "1")
        await _entender(base)
        contexto = await _tomar(repo)

        def con_alias(catalogo: Catalogo, _: object) -> Registro:
            registro = _registro([archivo], catalogo)
            entidad = registro.entidades[0]
            alias = ((entidad.id, "Español"), (entidad.id, "Español"))
            return Registro(registro.fichas, registro.entidades, registro.dimensiones, alias)

        await repo.registrar(contexto, con_alias)
        [entidad] = (await repo.catalogo(persona.espacio_id)).entidades
        assert entidad.alias == ("Español",)

    ejecutar(caso())


def test_adr026_vaciar_se_lleva_lo_organizado(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = OrganizacionPostgres(base)
        archivo = await _guardar(base, persona, "Acta.pdf", "documento", "1")
        await _entender(base)
        await repo.registrar(await _tomar(repo), lambda c, _: _registro([archivo], c))
        objetos = {("rag-gmail", "o1")}
        assert await sistema.borrar_filas_del_espacio(base, persona.espacio_id, False, objetos)

    ejecutar(caso())
    for tabla in ("contexto", "elemento", "version", "entidad", "relacion", "dimension"):
        assert _contar(base, tabla) == 0, tabla


def test_rnf31_solo_se_avisa_a_quien_sigue_en_el_espacio(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        repo = OrganizacionPostgres(base)
        await _guardar(base, persona, "Acta.pdf", "documento", "1")
        await _entender(base)
        contexto = await _tomar(repo)
        assert await repo.puede_recibir(contexto) is True
        with psycopg.connect(base) as c:
            c.execute("UPDATE membresia SET baja = now()")
        assert await repo.puede_recibir(contexto) is False

    ejecutar(caso())
