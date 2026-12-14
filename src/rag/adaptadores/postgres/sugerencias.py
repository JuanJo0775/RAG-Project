"""Las propuestas de los chats de IA, en PostgreSQL."""

from uuid import UUID, uuid7

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.persona import Persona
from rag.puertos.sugerencias import MAXIMO_PENDIENTES, Sugerencia


class SugerenciasPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def proponer(
        self, persona: Persona, tipo: str, objetivo: UUID, valor: str
    ) -> UUID | None:
        nueva = uuid7()
        # Se escribe aunque el chat vaya en solo lectura: proponer no cambia nada de lo guardado.
        async with en_espacio(self._url, persona.espacio_id, cuenta_propia=True) as c:
            cursor = await c.execute(
                "SELECT count(*) FROM sugerencia WHERE usuario_id = %s AND estado = 'pendiente'"
                " AND creada > now() - interval '7 days'",
                (persona.usuario_id,),
            )
            fila = await cursor.fetchone()
            if fila and fila[0] >= MAXIMO_PENDIENTES:
                return None
            await c.execute(
                "INSERT INTO sugerencia (id, espacio_id, usuario_id, tipo, objetivo, valor)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (nueva, persona.espacio_id, persona.usuario_id, tipo, objetivo, valor),
            )
        return nueva

    async def tomar(self, usuario_id: UUID, sugerencia_id: UUID, hecha: bool) -> Sugerencia | None:
        estado = "hecha" if hecha else "rechazada"
        fila = await sistema.cerrar_sugerencia(self._url, usuario_id, sugerencia_id, estado)
        return Sugerencia(*fila) if fila else None

    async def conversacion(self, usuario_id: UUID) -> str | None:
        return await sistema.conversacion_de(self._url, usuario_id)
