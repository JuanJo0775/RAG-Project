"""Contextos y lo organizado sobre PostgreSQL: cada espacio dentro de en_espacio (ADR-017)."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.comunes import anadir_dicho
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.archivo import categoria
from rag.dominio.busqueda import HORA_LOCAL
from rag.dominio.evolucion import DatoPrevio, DocumentoPrevio
from rag.dominio.organizacion import (
    VENTANA_DE_DECISIONES,
    Catalogo,
    Dimension,
    Entidad,
    clave,
    conviene_preguntar,
)
from rag.puertos.organizacion import Contexto, Ficha, Material, Pieza, Previos, Registro

VENTANA = timedelta(minutes=5)  # sin envíos: se da por cerrado (AC-14)


async def unir_a_contexto(
    c: psycopg.AsyncConnection,
    espacio_id: UUID,
    usuario_id: UUID,
    conversacion: str,
    ventana: timedelta,
) -> UUID:
    """El contexto al que se suma lo que llega; los demás de la conversación se cierran."""
    await c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (conversacion,))
    cursor = await c.execute(
        "UPDATE contexto SET ultimo = now() WHERE id = (SELECT id FROM contexto"
        " WHERE usuario_id = %s AND conversacion = %s AND cerrado IS NULL"
        " AND estado = 'pendiente' AND ultimo > now() - %s ORDER BY ultimo DESC LIMIT 1)"
        " RETURNING id",
        (usuario_id, conversacion, ventana),
    )
    fila = await cursor.fetchone()
    nuevo = fila[0] if fila else uuid7()
    await c.execute(
        "UPDATE contexto SET cerrado = ultimo"
        " WHERE conversacion = %s AND cerrado IS NULL AND id <> %s",
        (conversacion, nuevo),
    )
    if not fila:
        await c.execute(
            "INSERT INTO contexto (id, espacio_id, usuario_id, conversacion)"
            " VALUES (%s, %s, %s, %s)",
            (nuevo, espacio_id, usuario_id, conversacion),
        )
    return UUID(str(nuevo))


ACLARACIONES = 10


class OrganizacionPostgres:
    def __init__(self, database_url: str, ventana: timedelta = VENTANA) -> None:
        self._url = database_url
        self._ventana = ventana

    async def tomar(self, ahora: datetime) -> Contexto | None:
        fila = await sistema.tomar_contexto(self._url, ahora, self._ventana)
        return Contexto(*fila) if fila else None

    async def proxima(self) -> datetime | None:
        return await sistema.proximo_contexto(self._url, self._ventana)

    async def permitido(self, espacio_id: UUID) -> bool:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT NOT sensible AND estado = 'activo' FROM espacio WHERE id = %s",
                (espacio_id,),
            )
            fila = await cursor.fetchone()
        return bool(fila and fila[0])

    async def puede_recibir(self, contexto: Contexto) -> bool:
        return await sistema.puede_recibir(self._url, contexto.id)

    async def material(self, contexto: Contexto) -> Material:
        async with en_espacio(self._url, contexto.espacio_id) as c:
            cursor = await c.execute(
                "SELECT coalesce(proposito, nombre) FROM espacio WHERE id = %s",
                (contexto.espacio_id,),
            )
            proposito = await cursor.fetchone()
            cursor = await c.execute(
                "SELECT texto FROM recepcion WHERE contexto_id = %s AND texto <> ''"
                " AND NOT reservado ORDER BY fecha, id",
                (contexto.id,),
            )
            dicho = tuple(f[0] for f in await cursor.fetchall())
            cursor = await c.execute(
                "SELECT * FROM (SELECT DISTINCT ON (t.archivo_id) t.archivo_id,"
                " t.adjunto ->> 'tipo', t.adjunto ->> 'nombre', coalesce(a.resumen, ''),"
                " coalesce(a.texto, ''), r.fecha, t.id"
                " FROM recepcion r JOIN tarea t ON t.recepcion_id = r.id AND t.estado = 'hecha'"
                " LEFT JOIN analisis a ON a.archivo_id = t.archivo_id"
                " WHERE r.contexto_id = %s AND t.archivo_id IS NOT NULL"
                " ORDER BY t.archivo_id, t.id) AS piezas ORDER BY 7",
                (contexto.id,),
            )
            piezas = tuple(
                Pieza(f[0], f[1], f[2], f[3], f[4], f[5].astimezone(HORA_LOCAL).date())
                for f in await cursor.fetchall()
            )
            cursor = await c.execute(
                "SELECT texto FROM aclaracion WHERE NOT sensible ORDER BY creada DESC, id LIMIT %s",
                (ACLARACIONES,),
            )
            aclaraciones = tuple(f[0] for f in await cursor.fetchall())
        return Material(proposito[0] if proposito else "", dicho, piezas, aclaraciones)

    async def catalogo(self, espacio_id: UUID) -> Catalogo:
        async with en_espacio(self._url, espacio_id) as c:
            return await _catalogo(c)

    async def registrar(
        self, contexto: Contexto, aplicar: Callable[[Catalogo, Previos], Registro]
    ) -> Registro | None:
        espacio = contexto.espacio_id
        async with en_espacio(self._url, espacio) as c:
            # De a uno por espacio: dos envíos a la vez no crean la misma entidad dos veces.
            await c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"org:{espacio}",))
            cursor = await c.execute(
                "UPDATE contexto SET estado = 'hecha', motivo = NULL, bloqueada_hasta = NULL"
                " WHERE id = %s AND estado = 'en_curso' RETURNING id",
                (contexto.id,),
            )
            if not await cursor.fetchone():
                return None  # ya se hizo, o el espacio se vació entretanto
            registro = aplicar(await _catalogo(c), await _previos(c))
            await guardar_nombres(
                c, espacio, registro.dimensiones, registro.entidades, registro.alias
            )
            elementos, nuevos = {}, set()
            for ficha in registro.fichas:
                elementos[ficha.archivo_id], nuevo = await _guardar(c, contexto, ficha)
                if nuevo:  # lo que ya era un elemento no vuelve a afirmar ni a preguntar
                    nuevos.add(ficha.archivo_id)
                    await _guardar_evolucion(c, contexto, elementos[ficha.archivo_id], ficha)
            for ligada in registro.ligadas:  # la nota también queda junto a su archivo (RQF-84)
                cursor = await c.execute(
                    "SELECT r.id FROM recepcion r JOIN tarea t ON t.recepcion_id = r.id"
                    " WHERE r.contexto_id = %s AND t.archivo_id = %s",
                    (contexto.id, ligada.archivo_id),
                )
                envios = [fila[0] for fila in await cursor.fetchall()]
                await anadir_dicho(c, envios, ligada.texto)
            abiertas = []
            for pregunta in registro.preguntas:
                if pregunta.tipo != "mismo" and not set(pregunta.elementos) <= nuevos:
                    continue
                cursor = await c.execute(
                    "INSERT INTO pregunta (id, espacio_id, contexto_id, conversacion, dicho,"
                    " llano, entidad_id, elementos, tipo, antes, asunto, objetivo, nuevo)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
                    " ON CONFLICT (espacio_id, llano, entidad_id) WHERE estado = 'abierta'"
                    " DO UPDATE SET elementos = pregunta.elementos || EXCLUDED.elementos"
                    " RETURNING id",
                    (
                        pregunta.id,
                        espacio,
                        contexto.id,
                        contexto.conversacion,
                        pregunta.dicho,
                        clave(pregunta.dicho),
                        pregunta.entidad.id if pregunta.entidad else None,
                        [elementos[a] for a in pregunta.elementos],
                        pregunta.tipo,
                        pregunta.antes,
                        pregunta.asunto,
                        pregunta.objetivo,
                        pregunta.nuevo,
                    ),
                )
                if await cursor.fetchone() == (pregunta.id,):
                    abiertas.append(pregunta)
        notas = tuple(n for f in registro.fichas if f.archivo_id in nuevos for n in f.notas)
        return replace(registro, preguntas=tuple(abiertas), notas=notas)

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None:
        # También lo llama la búsqueda de un chat externo, que atiende en solo lectura.
        async with en_espacio(self._url, espacio_id, cuenta_propia=True) as c:
            await c.execute(
                "INSERT INTO uso_ia (espacio_id, modelo, tarea, fichas) VALUES (%s, %s, %s, %s)",
                (espacio_id, modelo, tarea, fichas),
            )

    async def cerrar(self, contexto: Contexto, estado: str, motivo: str) -> None:
        async with en_espacio(self._url, contexto.espacio_id) as c:
            await c.execute(
                "UPDATE contexto SET estado = %s, motivo = %s, bloqueada_hasta = NULL"
                " WHERE id = %s",
                (estado, motivo, contexto.id),
            )

    async def reintentar(self, contexto: Contexto, cuando: datetime, motivo: str) -> None:
        async with en_espacio(self._url, contexto.espacio_id) as c:
            await c.execute(
                "UPDATE contexto SET estado = 'reintentar', no_antes_de = %s, motivo = %s,"
                " bloqueada_hasta = NULL WHERE id = %s",
                (cuando, motivo, contexto.id),
            )

    async def terminar_envio(self, espacio_id: UUID, conversacion: str) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "UPDATE contexto SET cerrado = now() WHERE conversacion = %s AND cerrado IS NULL",
                (conversacion,),
            )


async def guardar_nombres(
    c: psycopg.AsyncConnection,
    espacio: UUID,
    dimensiones: Sequence[Dimension],
    entidades: Sequence[Entidad],
    alias: Sequence[tuple[UUID, str]],
) -> None:
    """Las dimensiones, entidades y alias que resultaron de resolver."""
    for dimension in dimensiones:
        await c.execute(
            "INSERT INTO dimension (id, espacio_id, nombre, llano) VALUES (%s, %s, %s, %s)",
            (dimension.id, espacio, dimension.nombre, clave(dimension.nombre)),
        )
    for entidad in entidades:
        await c.execute(
            "INSERT INTO entidad (id, espacio_id, dimension_id, nombre, llano, clase)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            (
                entidad.id,
                espacio,
                entidad.dimension,
                entidad.nombre,
                clave(entidad.nombre),
                entidad.clase,
            ),
        )
    for entidad_id, otro in alias:
        await c.execute(
            "UPDATE entidad SET alias = array_append(alias, %s),"
            " llano_alias = llano_alias || ' | ' || %s"
            " WHERE id = %s AND NOT %s = ANY (alias)",
            (otro, clave(otro), entidad_id, otro),
        )


async def _catalogo(c: psycopg.AsyncConnection) -> Catalogo:
    cursor = await c.execute("SELECT id, nombre FROM dimension ORDER BY creada, id")
    dimensiones = tuple(Dimension(*f) for f in await cursor.fetchall())
    cursor = await c.execute(
        "SELECT e.id, e.nombre, e.dimension_id, e.clase, e.alias FROM entidad e"
        " LEFT JOIN relacion r ON r.destino_id = e.id GROUP BY e.id"
        " ORDER BY count(r.destino_id) DESC, e.creada, e.id"
    )
    return Catalogo(
        dimensiones,
        tuple(Entidad(f[0], f[1], f[2], f[3], tuple(f[4])) for f in await cursor.fetchall()),
    )


async def _previos(c: psycopg.AsyncConnection) -> Previos:
    """Lo vigente del espacio con sus temas.

    ponytail: se lee entero; con miles de documentos, filtrar por las entidades del envío.
    """
    temas = (
        "SELECT origen_id, array_agg(destino_id) AS ids FROM relacion"
        " WHERE destino_tipo = 'entidad' AND estado <> 'rechazada' GROUP BY origen_id"
    )
    cursor = await c.execute(
        "SELECT e.id, e.titulo, t.adjunto ->> 'nombre', t.adjunto ->> 'tipo', r.ids"  # noqa: S608 - textos fijos
        " FROM elemento e JOIN version v ON v.elemento_id = e.id AND v.numero = 1"
        f" JOIN ({temas}) r ON r.origen_id = e.id"
        " JOIN LATERAL (SELECT adjunto FROM tarea WHERE archivo_id = v.archivo_id"
        " ORDER BY id LIMIT 1) t ON true ORDER BY e.creado DESC, e.id"
    )
    documentos = tuple(
        DocumentoPrevio(f[0], f[1], f[2], frozenset(f[4]))
        for f in await cursor.fetchall()
        if categoria(f[3], f[2]) == "documento"
    )
    cursor = await c.execute(
        "SELECT a.id, a.elemento_id, a.asunto, a.atributo, a.valor, a.origen, r.ids"  # noqa: S608 - textos fijos
        f" FROM afirmacion a JOIN ({temas}) r ON r.origen_id = a.elemento_id"
        " WHERE a.vigencia IN ('vigente', 'en_contradiccion') ORDER BY a.creada, a.id"
    )
    datos = tuple(
        DatoPrevio(f[0], f[1], f[2], f[3], f[4], f[5], frozenset(f[6]))
        for f in await cursor.fetchall()
    )
    preguntar, recien = await prudencia(c)
    return Previos(documentos, datos, preguntar, recien)


async def prudencia(c: psycopg.AsyncConnection) -> tuple[frozenset[str], tuple[str, ...]]:
    """Qué hay que preguntar en este espacio y cuál de eso se acaba de aprender (RQF-22)."""
    preguntar, recien = set(), []
    for tipo in ("fecha", "temas"):
        cursor = await c.execute("SELECT preguntar, desde FROM politica WHERE tipo = %s", (tipo,))
        ya, desde = await cursor.fetchone() or (False, None)
        if ya:
            preguntar.add(tipo)
            continue
        cursor = await c.execute(
            "SELECT count(*) FILTER (WHERE EXISTS (SELECT 1 FROM evento v"
            " WHERE v.objetivo_id = e.id AND v.accion = 'correccion'"
            " AND (v.despues ->> %s)::boolean)), count(*)"
            " FROM (SELECT id FROM elemento WHERE creado > coalesce(%s, '-infinity'::timestamptz)"
            " ORDER BY creado DESC LIMIT %s) e",
            (tipo, desde, VENTANA_DE_DECISIONES),
        )
        corregidas, decisiones = await cursor.fetchone() or (0, 0)
        if conviene_preguntar(corregidas, decisiones):
            await c.execute(
                "INSERT INTO politica (espacio_id, tipo, preguntar)"
                " VALUES (rag_espacio_actual(), %s, true)"
                " ON CONFLICT (espacio_id, tipo) DO UPDATE SET preguntar = true",
                (tipo,),
            )
            preguntar.add(tipo)
            recien.append(tipo)
    return frozenset(preguntar), tuple(recien)


async def _guardar_evolucion(
    c: psycopg.AsyncConnection, contexto: Contexto, elemento: UUID, ficha: Ficha
) -> None:
    espacio = contexto.espacio_id
    if ficha.version_de:
        await c.execute(
            "INSERT INTO relacion (espacio_id, origen_tipo, origen_id, tipo, destino_tipo,"
            " destino_id, estado, confianza, contexto_id) VALUES"
            " (%s, 'elemento', %s, 'es_version_de', 'elemento', %s, 'confirmada', 1, %s)"
            " ON CONFLICT DO NOTHING",
            (espacio, elemento, ficha.version_de, contexto.id),
        )
    for nuevo in ficha.datos:
        await c.execute(
            "INSERT INTO afirmacion (id, espacio_id, elemento_id, asunto, atributo, valor,"
            " origen, vigencia, contexto_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                nuevo.id,
                espacio,
                elemento,
                nuevo.dato.asunto,
                nuevo.dato.atributo,
                nuevo.dato.valor,
                nuevo.origen,
                nuevo.vigencia,
                contexto.id,
            ),
        )
        for vigencia, afectadas in (
            ("sustituida", nuevo.sustituye),
            ("en_contradiccion", nuevo.contradice),
        ):
            if afectadas:
                await c.execute(
                    "UPDATE afirmacion SET vigencia = %s, frente_a = %s WHERE id = ANY (%s)",
                    (vigencia, nuevo.id, list(afectadas)),
                )
        if nuevo.sustituye:  # lo que se preguntaba sobre ello ya no hace falta
            await c.execute(
                "UPDATE pregunta SET estado = 'descartada' WHERE estado = 'abierta'"
                " AND tipo = 'contradiccion' AND (objetivo = ANY (%s) OR nuevo = ANY (%s))",
                (list(nuevo.sustituye), list(nuevo.sustituye)),
            )


async def _guardar(
    c: psycopg.AsyncConnection, contexto: Contexto, ficha: Ficha
) -> tuple[UUID, bool]:
    """El elemento de ese archivo y si es nuevo."""
    espacio_id = contexto.espacio_id
    cursor = await c.execute(
        "SELECT elemento_id FROM version WHERE archivo_id = %s", (ficha.archivo_id,)
    )
    fila = await cursor.fetchone()
    elemento = fila[0] if fila else uuid7()
    if not fila:  # un archivo que vuelve a llegar ya es un elemento: no se pisa
        await c.execute(
            "INSERT INTO elemento (id, espacio_id, titulo, titulo_origen, fecha, precision,"
            " fecha_origen, llano, contexto_id, sensible)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s,"
            " (SELECT %s OR sensible FROM espacio WHERE id = %s))",
            (
                elemento,
                espacio_id,
                ficha.titulo,
                ficha.titulo_origen,
                ficha.fecha,
                ficha.precision,
                ficha.fecha_origen,
                ficha.llano,
                contexto.id,
                contexto.sensible,
                espacio_id,
            ),
        )
        await c.execute(
            "INSERT INTO version (elemento_id, espacio_id, archivo_id) VALUES (%s, %s, %s)",
            (elemento, espacio_id, ficha.archivo_id),
        )
    for asignado, tipo in ficha.valores:
        await c.execute(
            "INSERT INTO relacion (espacio_id, origen_tipo, origen_id, tipo, destino_tipo,"
            " destino_id, estado, confianza, evidencia, contexto_id) VALUES"
            " (%s, 'elemento', %s, %s, 'entidad', %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (
                espacio_id,
                elemento,
                tipo,
                asignado.entidad.id,
                asignado.estado,
                asignado.confianza,
                asignado.evidencia,
                contexto.id,
            ),
        )
    return UUID(str(elemento)), not fila
