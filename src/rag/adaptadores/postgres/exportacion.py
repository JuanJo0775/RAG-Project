"""Lee lo exportable dentro del espacio; la clave de cada archivo no sale nunca (ADR-017)."""

from psycopg import sql

from rag.adaptadores.postgres.comunes import DICHO_DE
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.persona import Persona

_TABLAS = (
    "elemento",
    "version",
    "dimension",
    "entidad",
    "relacion",
    "afirmacion",
    "analisis",
    "contenido",
    "pregunta",
    "aclaracion",
    "resultado",
    "evento",
)
# Solo se unen textos fijos; los valores van aparte.
_ARCHIVOS = (
    "SELECT to_jsonb(a)::text FROM (SELECT id, huella, tamano, conservado, creado_en,"  # noqa: S608
    " descartado_en, depurado_en, "
    + DICHO_DE.format(columna="id")
    + " AS dicho FROM archivo a ORDER BY creado_en) a"
)


class ExportacionPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def filas(self, persona: Persona) -> dict[str, list[str]]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_ARCHIVOS)
            salida = {"archivo": [f[0] for f in await cursor.fetchall()]}
            for tabla in _TABLAS:
                consulta = sql.SQL("SELECT (to_jsonb(t) - 'espacio_id')::text FROM {} t")
                cursor = await c.execute(consulta.format(sql.Identifier(tabla)))
                salida[tabla] = [f[0] for f in await cursor.fetchall()]
        return salida
