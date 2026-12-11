"""Lo guardado en un espacio, para mostrarlo (siempre dentro de en_espacio)."""

from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.archivo import Guardado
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
