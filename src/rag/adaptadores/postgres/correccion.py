"""Corregir lo organizado respondiendo a un mensaje (siempre dentro de en_espacio)."""

from collections.abc import Callable, Sequence
from uuid import UUID, uuid7

import psycopg
from psycopg.types.json import Jsonb

from rag.adaptadores.postgres.comunes import anadir_dicho
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres, _catalogo, guardar_nombres
from rag.adaptadores.postgres.preguntas import PreguntasPostgres, _bloquear
from rag.dominio.archivo import categoria
from rag.dominio.busqueda import llano
from rag.dominio.correccion import Correccion
from rag.dominio.organizacion import Catalogo, Entidad, Resolucion, clave, tipo_de_relacion
from rag.dominio.persona import Persona
from rag.puertos.correccion import Elemento, Referido


class CorreccionesPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url
        self._organizacion = OrganizacionPostgres(database_url)
        self._preguntas = PreguntasPostgres(database_url)

    async def ligar(
        self,
        espacio_id: UUID,
        conversacion: str,
        mensaje: str,
        archivos: Sequence[UUID],
        pregunta_id: UUID | None = None,
    ) -> None:
        if not mensaje:
            return
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "INSERT INTO mensaje_ligado (espacio_id, conversacion, mensaje, elemento_id,"
                " pregunta_id) SELECT %s, %s, %s, elemento_id, %s FROM version"
                " WHERE archivo_id = ANY (%s)",
                (espacio_id, conversacion, mensaje, pregunta_id, list(archivos)),
            )

    async def referido(self, persona: Persona, conversacion: str, mensaje: str) -> Referido | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT elemento_id, pregunta_id FROM mensaje_ligado"
                " WHERE conversacion = %s AND mensaje = %s"
                # O lo que la propia persona envió en ese mensaje.
                " UNION SELECT v.elemento_id, NULL FROM recepcion r"
                " JOIN tarea t ON t.recepcion_id = r.id"
                " JOIN version v ON v.archivo_id = t.archivo_id"
                " WHERE r.conversacion = %s AND r.mensaje = %s",
                (conversacion, mensaje, conversacion, mensaje),
            )
            filas = await cursor.fetchall()
            if not filas:
                return None
            ids = list({f[0] for f in filas})
            elementos = await _elementos(c, ids)
            cursor = await c.execute(
                "SELECT bool_or(sensible) FROM elemento WHERE id = ANY (%s)", (ids,)
            )
            marcado = await cursor.fetchone()
        marcas = {f[1] for f in filas if f[1]}
        abiertas = await self._preguntas.abiertas(persona) if marcas else []
        return Referido(
            elementos,
            next((p for p in abiertas if p.id in marcas), None),
            # También lo que se escribió siendo sensible, aunque ya no lo sea (DS-10).
            bool(marcado and marcado[0])
            or not await self._organizacion.permitido(persona.espacio_id),
        )

    async def con_archivos(self, persona: Persona, conversacion: str, mensaje: str) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            return bool(await _envios(c, conversacion, mensaje))

    async def describir(
        self, persona: Persona, conversacion: str, mensaje: str, texto: str
    ) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            envios = await _envios(c, conversacion, mensaje)
            if envios:
                await anadir_dicho(c, envios, texto)
        return bool(envios)

    async def catalogo(self, persona: Persona) -> Catalogo:
        return await self._organizacion.catalogo(persona.espacio_id)

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None:
        await self._organizacion.anotar_uso(espacio_id, modelo, tarea, fichas)

    async def corregir(
        self,
        persona: Persona,
        elementos: Sequence[UUID],
        correccion: Correccion,
        texto: str,
        resolver: Callable[[Catalogo], Resolucion],
    ) -> None:
        espacio = persona.espacio_id
        async with en_espacio(self._url, espacio) as c:
            await _bloquear(c, espacio)
            resolucion = resolver(await _catalogo(c))
            await guardar_nombres(
                c,
                espacio,
                resolucion.dimensiones_nuevas,
                resolucion.entidades_nuevas,
                resolucion.alias_nuevos,
            )
            for elemento in elementos:
                await _corregir_uno(c, persona, elemento, correccion, resolucion)
            await c.execute(
                # Con la marca de ahora: lo escrito siendo sensible no irá a la IA (DS-10).
                "INSERT INTO aclaracion (id, espacio_id, usuario_id, texto, sensible)"
                " SELECT %s, id, %s, %s, sensible FROM espacio WHERE id = %s",
                (uuid7(), persona.usuario_id, texto, espacio),
            )


async def _envios(c: psycopg.AsyncConnection, conversacion: str, mensaje: str) -> list[UUID]:
    """Los envíos con archivos de que habla un mensaje: el propio, o los que el bot nombró."""
    cursor = await c.execute(
        "SELECT r.id FROM recepcion r WHERE r.conversacion = %(c)s AND r.mensaje = %(m)s"
        " AND EXISTS (SELECT 1 FROM tarea t WHERE t.recepcion_id = r.id"
        " AND t.estado <> 'rechazada')"
        " UNION SELECT (SELECT t.recepcion_id FROM tarea t"
        " JOIN recepcion r ON r.id = t.recepcion_id WHERE t.archivo_id = v.archivo_id"
        " ORDER BY r.fecha DESC LIMIT 1) FROM mensaje_ligado m"
        " JOIN version v ON v.elemento_id = m.elemento_id"
        " WHERE m.conversacion = %(c)s AND m.mensaje = %(m)s",
        {"c": conversacion, "m": mensaje},
    )
    return [fila[0] for fila in await cursor.fetchall() if fila[0]]


async def _elementos(c: psycopg.AsyncConnection, ids: list[UUID]) -> tuple[Elemento, ...]:
    cursor = await c.execute(
        "SELECT e.id, e.titulo, e.fecha, e.precision, t.adjunto ->> 'nombre' FROM elemento e"
        " JOIN version v ON v.elemento_id = e.id AND v.numero = 1"
        " JOIN LATERAL (SELECT adjunto FROM tarea WHERE archivo_id = v.archivo_id"
        " ORDER BY id LIMIT 1) t ON true WHERE e.id = ANY (%s) ORDER BY e.creado, e.id",
        (ids,),
    )
    filas = await cursor.fetchall()
    cursor = await c.execute(
        "SELECT r.origen_id, n.id, n.nombre, n.dimension_id, n.clase FROM relacion r"
        " JOIN entidad n ON n.id = r.destino_id"
        " WHERE r.origen_id = ANY (%s) AND r.estado <> 'rechazada' ORDER BY n.creada, n.id",
        (ids,),
    )
    temas: dict[UUID, list[Entidad]] = {}
    for origen, *entidad in await cursor.fetchall():
        temas.setdefault(origen, []).append(Entidad(*entidad))
    return tuple(Elemento(f[0], f[1], f[2], f[3], f[4], tuple(temas.get(f[0], ()))) for f in filas)


async def _corregir_uno(
    c: psycopg.AsyncConnection,
    persona: Persona,
    elemento: UUID,
    correccion: Correccion,
    resolucion: Resolucion,
) -> None:
    [antes] = await _elementos(c, [elemento])
    titulo = correccion.titulo or antes.titulo
    await c.execute(
        "UPDATE elemento SET titulo = %s,"
        " titulo_origen = CASE WHEN %s THEN 'usuario' ELSE titulo_origen END,"
        " fecha = coalesce(%s, fecha), precision = coalesce(%s, precision),"
        " fecha_origen = CASE WHEN %s THEN 'usuario' ELSE fecha_origen END, llano = %s,"
        " sensible = sensible OR (SELECT sensible FROM espacio s WHERE s.id = elemento.espacio_id)"
        " WHERE id = %s",
        (
            titulo,
            bool(correccion.titulo),
            correccion.fecha,
            correccion.precision,
            correccion.fecha is not None,
            llano(f"{titulo}\n{antes.nombre}"),
            elemento,
        ),
    )
    if fuera := [clave(q) for q in correccion.quitar]:
        await c.execute(
            "UPDATE relacion r SET estado = 'rechazada', autor = 'usuario' FROM entidad n"
            " WHERE n.id = r.destino_id AND r.origen_id = %s"
            " AND (n.llano = ANY (%s) OR string_to_array(n.llano_alias, ' | ') && %s::text[])",
            (elemento, fuera, fuera),
        )
    clase_de_archivo = categoria("", antes.nombre)
    for asignado in resolucion.valores:
        await c.execute(
            "INSERT INTO relacion (espacio_id, origen_tipo, origen_id, tipo, destino_tipo,"
            " destino_id, estado, autor, confianza) VALUES"
            " (%s, 'elemento', %s, %s, 'entidad', %s, 'confirmada', 'usuario', 1)"
            " ON CONFLICT (espacio_id, origen_id, tipo, destino_id)"
            " DO UPDATE SET estado = 'confirmada', autor = 'usuario'",
            (
                persona.espacio_id,
                elemento,
                tipo_de_relacion(asignado.entidad.clase, clase_de_archivo),
                asignado.entidad.id,
            ),
        )
    await c.execute(
        "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo, objetivo_id,"
        " antes, despues, operacion)"
        " VALUES (%s, %s, now(), %s, 'correccion', 'elemento', %s, %s, %s, %s)",
        (
            uuid7(),
            persona.espacio_id,
            f"usuario:{persona.usuario_id}",
            elemento,
            Jsonb(
                {
                    "titulo": antes.titulo,
                    "fecha": antes.fecha.isoformat() if antes.fecha else None,
                    "temas": [t.nombre for t in antes.temas],
                }
            ),
            # Qué se le enmendó: de aquí sale lo que después se pregunta (RQF-22).
            Jsonb(
                {
                    "fecha": correccion.fecha is not None,
                    "temas": bool(correccion.poner or correccion.quitar),
                }
            ),
            uuid7(),
        ),
    )
