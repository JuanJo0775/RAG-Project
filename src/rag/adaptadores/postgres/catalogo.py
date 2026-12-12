"""Lo guardado en un espacio, para mostrarlo (siempre dentro de en_espacio)."""

from uuid import UUID

from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.archivo import Detalle, Guardado
from rag.dominio.persona import Persona


class CatalogoPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def listar(self, persona: Persona) -> list[Guardado]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                # Un original repetido aparece una vez, con su envío más reciente.
                "SELECT * FROM (SELECT DISTINCT ON (t.archivo_id) t.archivo_id,"
                " t.adjunto ->> 'nombre', t.adjunto ->> 'tipo', r.fecha, coalesce(u.nombre, '')"
                " FROM tarea t JOIN recepcion r ON r.id = t.recepcion_id"
                " JOIN usuario u ON u.id = r.usuario_id"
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

    async def detalle(self, persona: Persona, archivo_id: UUID) -> Detalle | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT coalesce(n.resumen, ''), coalesce(n.texto, ''),"
                " a.descartado_en IS NOT NULL FROM archivo a"
                " LEFT JOIN analisis n ON n.archivo_id = a.id WHERE a.id = %s",
                (archivo_id,),
            )
            fila = await cursor.fetchone()
        return Detalle(*fila) if fila else None

    async def con_palabra(self, persona: Persona, palabra: str) -> set[UUID]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            # strpos y no LIKE: lo que escribe la persona nunca es un comodín.
            cursor = await c.execute(
                "SELECT archivo_id FROM analisis WHERE strpos(llano, %s) > 0", (palabra,)
            )
            return {fila[0] for fila in await cursor.fetchall()}
