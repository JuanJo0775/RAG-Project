"""RQF-19, RQF-20, RQF-23: versiones y contradicciones en la base, respondidas y deshechas."""

from datetime import date
from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres, prudencia
from rag.adaptadores.postgres.preguntas import PreguntasPostgres
from rag.dominio.evolucion import Dato
from rag.dominio.organizacion import Asignado, Catalogo, Entidad
from rag.dominio.persona import Persona
from rag.puertos.organizacion import DatoNuevo, Ficha, Pregunta, Previos, Registro
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _guardar, _persona
from tests.integracion.test_organizacion_pg import _despues, _entender

CASTELLANO = Entidad(uuid7(), "Castellano", None, "valor")


async def _envio(
    base: str, persona: Persona, nombre: str, dato: DatoNuevo, preguntar: str = ""
) -> tuple[Previos, Registro]:
    """Un envío de un documento organizado con un dato; `preguntar`: version o contradiccion."""
    repo = OrganizacionPostgres(base)
    archivo = await _guardar(base, persona, nombre, "documento", nombre)
    await _entender(base)
    await repo.terminar_envio(persona.espacio_id, "100")
    contexto = await repo.tomar(_despues())
    assert contexto is not None
    visto: list[Previos] = []

    def registro(catalogo: Catalogo, previos: Previos) -> Registro:
        visto.append(previos)
        preguntas: tuple[Pregunta, ...] = ()
        if preguntar == "contradiccion":
            [antes] = previos.datos
            preguntas = (
                Pregunta(
                    uuid7(),
                    dato.dato.valor,
                    None,
                    (archivo,),
                    preguntar,
                    antes.valor,
                    antes.asunto,
                    antes.id,
                    dato.id,
                ),
            )
        elif preguntar == "version":
            anterior = previos.documentos[-1]
            preguntas = (
                Pregunta(
                    uuid7(),
                    nombre,
                    None,
                    (archivo,),
                    preguntar,
                    anterior.titulo,
                    objetivo=anterior.elemento,
                ),
            )
        nuevas = () if catalogo.entidades else (CASTELLANO,)
        ficha = Ficha(
            archivo,
            nombre,
            "ia",
            date(2026, 7, 12),
            "dia",
            "usuario",
            nombre,
            ((Asignado(CASTELLANO, "confirmada", 0.9, ""), "pertenece_a"),),
            (dato,),
        )
        return Registro((ficha,), nuevas, preguntas=preguntas)

    hecho = await repo.registrar(contexto, registro)
    assert hecho is not None
    await repo.cerrar(contexto, "hecha", "")
    return visto[0], hecho


def _dato(valor: str, vigencia: str = "vigente", contradice: tuple[UUID, ...] = ()) -> DatoNuevo:
    dato = Dato("evaluación unidad 2", "fecha", valor)
    return DatoNuevo(uuid7(), dato, "documento", vigencia, contradice=contradice)


def _datos(base: str) -> list[tuple[str, str]]:
    with psycopg.connect(base) as c:
        return c.execute("SELECT valor, vigencia FROM afirmacion ORDER BY creada").fetchall()


async def _en_contradiccion(base: str, persona: Persona) -> Pregunta:
    viejo = _dato("2026-08-15")
    await _envio(base, persona, "plan.docx", viejo)
    nuevo = _dato("2026-08-22", "en_contradiccion", (viejo.id,))
    previos, hecho = await _envio(base, persona, "circular.docx", nuevo, "contradiccion")
    assert [d.valor for d in previos.datos] == ["2026-08-15"]
    assert [d.titulo for d in previos.documentos] == ["plan.docx"]
    [pregunta] = hecho.preguntas
    return pregunta


def test_rqf20_la_respuesta_decide_que_dato_vale(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        pregunta = await _en_contradiccion(base, persona)
        assert _datos(base) == [
            ("2026-08-15", "en_contradiccion"),
            ("2026-08-22", "en_contradiccion"),
        ]
        preguntas = PreguntasPostgres(base)
        [abierta] = await preguntas.abiertas(persona)
        assert (abierta.tipo, abierta.dicho, abierta.antes) == (
            "contradiccion",
            "2026-08-22",
            "2026-08-15",
        )
        assert await preguntas.responder(persona, pregunta.id, False) is not None

    ejecutar(caso())
    assert _datos(base) == [("2026-08-15", "vigente"), ("2026-08-22", "descartada")]


def test_rqf23_deshacer_el_envio_nuevo_devuelve_la_vigencia(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _en_contradiccion(base, persona)
        preguntas = PreguntasPostgres(base)
        ultima = await preguntas.ultima(persona)
        assert ultima is not None
        assert await preguntas.deshacer(persona, ultima.contexto_id) == 1

    ejecutar(caso())
    assert _datos(base) == [("2026-08-15", "vigente"), ("2026-08-22", "descartada")]


def test_rqf19_confirmar_la_version_la_deja_como_relacion(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        _, hecho = await _envio(base, persona, "plan_v2.docx", _dato("2026-08-15"), "version")
        [pregunta] = hecho.preguntas
        assert await PreguntasPostgres(base).responder(persona, pregunta.id, True) is not None

    ejecutar(caso())
    with psycopg.connect(base) as c:
        assert c.execute(
            "SELECT count(*) FROM relacion WHERE tipo = 'es_version_de' AND autor = 'usuario'"
        ).fetchone() == (1,)


def test_confirmar_la_version_hace_evolucionar_el_dato_en_duda(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        viejo = _dato("2026-08-15")
        await _envio(base, persona, "plan.docx", viejo)
        nuevo = _dato("2026-08-22", "en_contradiccion", (viejo.id,))
        _, hecho = await _envio(base, persona, "plan_v2.docx", nuevo, "version")
        preguntas = PreguntasPostgres(base)
        assert await preguntas.responder(persona, hecho.preguntas[0].id, True) is not None
        assert await preguntas.abiertas(persona) == []
        ultima = await preguntas.ultima(persona)
        assert ultima is not None
        await preguntas.deshacer(persona, ultima.contexto_id)

    ejecutar(caso())
    assert _datos(base) == [("2026-08-15", "vigente"), ("2026-08-22", "descartada")]
    with psycopg.connect(base) as c:
        assert c.execute("SELECT estado FROM relacion WHERE tipo = 'es_version_de'").fetchall() == [
            ("rechazada",)
        ]


def test_rqf19_la_version_anterior_se_ve_marcada(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        _, hecho = await _envio(base, persona, "plan_v2.docx", _dato("2026-08-15"), "version")
        catalogo = CatalogoPostgres(base)
        assert not any(g.anterior for g in await catalogo.listar(persona))
        await PreguntasPostgres(base).responder(persona, hecho.preguntas[0].id, True)
        marcados = {g.nombre: g.visible for g in await catalogo.listar(persona)}
        assert marcados == {"plan.docx": "⏳ plan.docx", "plan_v2.docx": "plan_v2.docx"}

    ejecutar(caso())


def test_una_duda_que_otra_version_ya_resolvio_deja_de_preguntarse(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _en_contradiccion(base, persona)
        with psycopg.connect(base) as c:
            ids = [f[0] for f in c.execute("SELECT id FROM afirmacion ORDER BY creada").fetchall()]
        ultimo = DatoNuevo(
            uuid7(),
            Dato("evaluación unidad 2", "fecha", "2026-09-01"),
            "usuario",
            "vigente",
            sustituye=tuple(ids),
        )
        repo = OrganizacionPostgres(base)
        archivo = await _guardar(base, persona, "cambio.txt", "documento", "9")
        await _entender(base)
        await repo.terminar_envio(persona.espacio_id, "100")
        contexto = await repo.tomar(_despues())
        assert contexto is not None

        def registro(_: Catalogo, __: Previos) -> Registro:
            ficha = Ficha(
                archivo,
                "Cambio",
                "ia",
                date(2026, 9, 1),
                "dia",
                "usuario",
                "cambio",
                (),
                (ultimo,),
                notas=("cambió",),
            )
            return Registro((ficha,), (), notas=("cambió",))

        hecho = await repo.registrar(contexto, registro)
        assert hecho is not None and hecho.notas == ("cambió",)
        assert await PreguntasPostgres(base).abiertas(persona) == []
        # Lo ya organizado no vuelve a cambiar nada, así que tampoco lo anuncia.
        await repo.cerrar(contexto, "pendiente", "")
        otra = await repo.tomar(_despues())
        assert otra is not None
        repetido = await repo.registrar(otra, registro)
        assert repetido is None or repetido.notas == ()

    ejecutar(caso())
    assert [v for _, v in _datos(base)] == ["sustituida", "sustituida", "vigente"]


def test_rqf30_los_datos_salen_con_su_fuente_y_sin_los_descartados(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _en_contradiccion(base, persona)
        catalogo = CatalogoPostgres(base)
        datos = await catalogo.afirmaciones(persona)
        assert [(d.valor, d.titulo) for d in datos] == [
            ("2026-08-15", "plan.docx"),
            ("2026-08-22", "circular.docx"),
        ]
        preguntas = PreguntasPostgres(base)
        [abierta] = await preguntas.abiertas(persona)
        await preguntas.responder(persona, abierta.id, False)
        assert [d.valor for d in await catalogo.afirmaciones(persona)] == ["2026-08-15"]

    ejecutar(caso())


def test_los_temas_de_cada_archivo_tienen_nombre(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        catalogo = CatalogoPostgres(base)
        nombres = await catalogo.nombres_de_temas(persona)
        [temas] = (await catalogo.temas(persona)).values()
        assert [nombres[t] for t in temas] == ["Castellano"]

    ejecutar(caso())


def test_rqf22_lo_corregido_seguido_se_pregunta_y_se_puede_volver_atras(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        with psycopg.connect(base) as c:
            [elemento] = c.execute("SELECT id FROM elemento").fetchone()  # type: ignore[misc]
            ids = [elemento, *(uuid7() for _ in range(29))]
            for otro in ids[1:]:
                c.execute(
                    "INSERT INTO elemento (id, espacio_id, titulo, titulo_origen, fecha,"
                    " precision, fecha_origen, llano, contexto_id, sensible)"
                    " SELECT %s, espacio_id, titulo, titulo_origen, fecha, precision,"
                    " fecha_origen, llano, contexto_id, sensible FROM elemento WHERE id = %s",
                    (otro, elemento),
                )
            for corregido in ids[:7]:
                c.execute(
                    "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo,"
                    " objetivo_id, despues, operacion) VALUES (%s, %s, now(), 'usuario',"
                    " 'correccion', 'elemento', %s, '{\"fecha\": true, \"temas\": false}', %s)",
                    (uuid7(), persona.espacio_id, corregido, uuid7()),
                )
        async with en_espacio(base, persona.espacio_id) as c:
            assert await prudencia(c) == (frozenset({"fecha"}), ("fecha",))
        async with en_espacio(base, persona.espacio_id) as c:
            assert await prudencia(c) == (frozenset({"fecha"}), ())  # se avisa una vez

        pregunta = uuid7()
        with psycopg.connect(base) as c:
            c.execute(
                "INSERT INTO pregunta (id, espacio_id, contexto_id, conversacion, dicho, llano,"
                " elementos, tipo, antes, asunto) SELECT %s, espacio_id, contexto_id, '100',"
                " '2026-07-10', 'x', ARRAY[id], 'fecha', titulo, 'dia' FROM elemento"
                " WHERE id = %s",
                (pregunta, elemento),
            )
        preguntas = PreguntasPostgres(base)
        hecha = await preguntas.responder(persona, pregunta, True)
        assert hecha is not None and hecha.tipo == "fecha"
        with psycopg.connect(base) as c:
            assert c.execute(
                "SELECT fecha, fecha_origen FROM elemento WHERE id = %s", (elemento,)
            ).fetchone() == (date(2026, 7, 10), "usuario")

        await preguntas.volver_a_aplicar(persona, "fecha")
        async with en_espacio(base, persona.espacio_id) as c:
            assert await prudencia(c) == (frozenset(), ())  # empieza de cero

    ejecutar(caso())
