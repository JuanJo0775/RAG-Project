"""Lo guardado en un espacio, para mostrarlo (siempre dentro de en_espacio)."""

from collections.abc import Sequence
from uuid import UUID

from rag.adaptadores.postgres.comunes import DICHO_DE, anotar_evento
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.archivo import Detalle, Guardado
from rag.dominio.busqueda import formas, llano
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.mensaje import Adjunto
from rag.dominio.persona import Persona

_VERSIONES = """
WITH RECURSIVE cadena (id) AS (
  SELECT elemento_id FROM version WHERE archivo_id = %s
  UNION
  SELECT CASE WHEN r.origen_id = c.id THEN r.destino_id ELSE r.origen_id END
  FROM cadena c JOIN relacion r ON (r.origen_id = c.id OR r.destino_id = c.id)
  AND r.tipo = 'es_version_de' AND r.estado = 'confirmada'
)
SELECT DISTINCT v.archivo_id FROM cadena c JOIN version v ON v.elemento_id = c.id
"""


class CatalogoPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def listar(self, persona: Persona) -> list[Guardado]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                # Un original repetido aparece una vez, con su envío más reciente.
                "SELECT * FROM (SELECT DISTINCT ON (t.archivo_id) t.archivo_id,"
                " t.adjunto ->> 'nombre', t.adjunto ->> 'tipo', r.fecha, coalesce(u.nombre, ''),"
                " CASE WHEN el.titulo_origen <> 'nombre' THEN el.titulo ELSE '' END,"
                " CASE WHEN el.fecha_origen <> 'envio' THEN el.fecha END,"
                " CASE WHEN el.fecha_origen <> 'envio' THEN el.precision END,"
                " EXISTS (SELECT 1 FROM relacion rv WHERE rv.destino_id = el.id"
                " AND rv.tipo = 'es_version_de' AND rv.estado = 'confirmada'),"
                " a.depurado_en IS NOT NULL, a.tamano"
                " FROM tarea t JOIN recepcion r ON r.id = t.recepcion_id"
                " JOIN archivo a ON a.id = t.archivo_id"
                " JOIN usuario u ON u.id = r.usuario_id"
                " LEFT JOIN version v ON v.archivo_id = t.archivo_id"
                " LEFT JOIN elemento el ON el.id = v.elemento_id"
                " WHERE t.estado = 'hecha' AND t.archivo_id IS NOT NULL"
                " ORDER BY t.archivo_id, r.fecha DESC) AS guardados ORDER BY fecha DESC"
            )
            filas = await cursor.fetchall()
        return [Guardado(*fila) for fila in filas]

    async def pendientes(self, persona: Persona) -> int:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT count(*) FROM tarea WHERE estado NOT IN ('hecha', 'rechazada')"
            )
            fila = await cursor.fetchone()
        return int(fila[0]) if fila else 0

    async def elemento(self, persona: Persona, archivo_id: UUID) -> UUID | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT elemento_id FROM version WHERE archivo_id = %s", (archivo_id,)
            )
            fila = await cursor.fetchone()
        return fila[0] if fila else None

    async def original(self, persona: Persona, archivo_id: UUID) -> tuple[Adjunto, str] | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT t.adjunto, CASE WHEN r.reservado THEN '' ELSE r.texto END"
                " FROM tarea t JOIN recepcion r ON r.id = t.recepcion_id"
                " JOIN archivo a ON a.id = t.archivo_id WHERE t.archivo_id = %s"
                " AND t.estado = 'hecha' AND a.descartado_en IS NULL AND a.depurado_en IS NULL"
                " ORDER BY r.fecha DESC LIMIT 1",
                (archivo_id,),
            )
            fila = await cursor.fetchone()
        return (Adjunto(**fila[0]), str(fila[1])) if fila else None

    async def marcar_sensible(self, persona: Persona, archivo_id: UUID, sensible: bool) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cambio = await c.execute(
                "UPDATE elemento SET sensible = %s WHERE id IN"
                " (SELECT elemento_id FROM version WHERE archivo_id = %s)",
                (sensible, archivo_id),
            )
            if not cambio.rowcount:
                return False
            accion = "marcar_sensible" if sensible else "quitar_sensible"
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, accion, archivo_id, "archivo"
            )
        return True

    async def detalle(self, persona: Persona, archivo_id: UUID) -> Detalle | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT coalesce(n.resumen, ''), coalesce(n.texto, ''),"  # noqa: S608 - textos fijos
                " a.descartado_en IS NOT NULL, coalesce((SELECT e.sensible FROM version v"
                " JOIN elemento e ON e.id = v.elemento_id WHERE v.archivo_id = a.id), false),"
                f" coalesce({DICHO_DE.format(columna='id')}, '')"
                " FROM archivo a"
                " LEFT JOIN analisis n ON n.archivo_id = a.id WHERE a.id = %s",
                (archivo_id,),
            )
            fila = await cursor.fetchone()
        return Detalle(*fila) if fila else None

    async def temas(self, persona: Persona) -> dict[UUID, set[UUID]]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT v.archivo_id, array_agg(r.destino_id) FROM version v"
                " JOIN relacion r ON r.origen_id = v.elemento_id AND r.destino_tipo = 'entidad'"
                " AND r.estado <> 'rechazada' GROUP BY v.archivo_id"
            )
            return {fila[0]: set(fila[1]) for fila in await cursor.fetchall()}

    async def versiones(self, persona: Persona, archivo_id: UUID) -> list[UUID]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_VERSIONES, (archivo_id,))
            return [f[0] for f in await cursor.fetchall() if f[0] != archivo_id]

    async def nombres_de_temas(self, persona: Persona) -> dict[UUID, str]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute("SELECT id, nombre FROM entidad")
            return {fila[0]: fila[1] for fila in await cursor.fetchall()}

    async def afirmaciones(self, persona: Persona) -> list[Afirmacion]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT a.asunto, a.atributo, a.valor, a.vigencia, v.archivo_id, e.titulo"
                " FROM afirmacion a JOIN elemento e ON e.id = a.elemento_id"
                " JOIN version v ON v.elemento_id = e.id AND v.numero = 1"
                " WHERE a.vigencia <> 'descartada' ORDER BY a.creada, a.id"
            )
            return [Afirmacion(*fila) for fila in await cursor.fetchall()]

    async def dentro_de(
        self, persona: Persona, archivos: Sequence[UUID]
    ) -> dict[UUID, list[tuple[str, str]]]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT archivo_id, nombre, texto FROM contenido WHERE archivo_id = ANY(%s)"
                " ORDER BY archivo_id, posicion",
                (list(archivos),),
            )
            dentro: dict[UUID, list[tuple[str, str]]] = {}
            for archivo_id, nombre, texto in await cursor.fetchall():
                dentro.setdefault(archivo_id, []).append((nombre, texto))
            return dentro

    async def con_palabra(self, persona: Persona, palabra: str) -> set[UUID]:
        """Por lo que dice dentro, su título o los temas con que se relaciona."""
        async with en_espacio(self._url, persona.espacio_id) as c:
            # strpos y no LIKE: lo que escribe la persona nunca es un comodín.
            cursor = await c.execute(
                "WITH buscadas AS (SELECT unnest(%s::text[]) AS p)"
                " SELECT a.archivo_id FROM analisis a, buscadas WHERE strpos(a.llano, p) > 0"
                " UNION SELECT v.archivo_id FROM version v"
                " JOIN elemento e ON e.id = v.elemento_id, buscadas WHERE strpos(e.llano, p) > 0"
                " UNION SELECT v.archivo_id FROM version v"
                " JOIN relacion r ON r.origen_id = v.elemento_id AND r.estado <> 'rechazada'"
                " JOIN entidad n ON n.id = r.destino_id"
                " LEFT JOIN dimension d ON d.id = n.dimension_id, buscadas"
                " WHERE strpos(n.llano || ' | ' || n.llano_alias || ' | '"
                " || coalesce(d.llano, ''), p) > 0",
                (list(formas(palabra)),),
            )
            halladas = {fila[0] for fila in await cursor.fetchall()}
            # Lo dicho no tiene forma llana guardada: se compara aquí.
            cursor = await c.execute(
                "SELECT t.archivo_id, r.texto FROM tarea t"
                " JOIN recepcion r ON r.id = t.recepcion_id"
                " WHERE t.archivo_id IS NOT NULL AND r.texto <> ''"
            )
            buscadas = formas(palabra)
            return halladas | {
                archivo
                for archivo, dicho in await cursor.fetchall()
                if any(forma in llano(dicho) for forma in buscadas)
            }
