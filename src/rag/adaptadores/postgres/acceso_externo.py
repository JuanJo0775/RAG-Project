"""Los accesos de chats externos y lo que leen, en PostgreSQL."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID, uuid7

from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.comunes import anotar_evento
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.informe import Fuente
from rag.dominio.persona import Persona
from rag.puertos.acceso_externo import CLAVE, Secreto

_FUENTES = (
    "SELECT a.archivo_id, coalesce(el.titulo, a.nombre), el.fecha, a.nombre,"
    " a.resumen || chr(10) || a.texto"
    " FROM analisis a LEFT JOIN version v ON v.archivo_id = a.archivo_id"
    " LEFT JOIN elemento el ON el.id = v.elemento_id"
    " WHERE a.archivo_id = ANY(%s) AND a.estado = 'hecha'"
    " AND NOT coalesce(el.sensible, false)"
)

_TEMAS = (
    "SELECT coalesce(d.nombre, n.clase), n.nombre, count(DISTINCT e.id)"
    " FROM entidad n LEFT JOIN dimension d ON d.id = n.dimension_id"
    " JOIN relacion r ON r.destino_id = n.id AND r.destino_tipo = 'entidad'"
    " AND r.estado <> 'rechazada'"
    " JOIN elemento e ON e.id = r.origen_id AND NOT e.sensible"
    " GROUP BY 1, 2 ORDER BY 1, 3 DESC, 2"
)

# La cadena de «es versión de», en los dos sentidos.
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


class AccesoExternoPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url
        self._catalogo = CatalogoPostgres(database_url)

    async def puede_compartir(self, espacio_id: UUID) -> bool:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT NOT sensible AND estado = 'activo' FROM espacio WHERE id = %s",
                (espacio_id,),
            )
            fila = await cursor.fetchone()
        return bool(fila and fila[0])

    async def guardar(
        self,
        persona: Persona,
        clase: str,
        huella: str,
        datos: dict[str, str],
        vence: datetime | None,
    ) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await c.execute(
                "DELETE FROM acceso_ia WHERE usuario_id = %s AND vence < now()",
                (persona.usuario_id,),
            )
            await c.execute(
                "INSERT INTO acceso_ia (id, espacio_id, usuario_id, clase, huella, datos, vence)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    uuid7(),
                    persona.espacio_id,
                    persona.usuario_id,
                    clase,
                    huella,
                    Jsonb(datos),
                    vence,
                ),
            )
            if clase == CLAVE:
                await anotar_evento(
                    c, persona.espacio_id, persona.usuario_id, "crear_clave_ia",
                    persona.espacio_id, "espacio",
                )  # fmt: skip

    async def resolver(self, huella: str, clases: Sequence[str]) -> Secreto | None:
        fila = await sistema.acceso_externo(self._url, huella, list(clases))
        if fila is None:
            return None
        usuario, espacio, rol, clase, creado, datos = fila
        return Secreto(Persona(usuario, espacio, rol), clase, creado, datos)

    async def gastar(self, huella: str, clases: Sequence[str]) -> Secreto | None:
        secreto = await self.resolver(huella, clases)
        if secreto is None:
            return None
        async with en_espacio(self._url, secreto.persona.espacio_id) as c:
            cursor = await c.execute("DELETE FROM acceso_ia WHERE huella = %s", (huella,))
            # Dos canjes a la vez: solo gana el que la borra.
            return secreto if cursor.rowcount == 1 else None

    async def revocar(self, persona: Persona) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "DELETE FROM acceso_ia WHERE usuario_id = %s", (persona.usuario_id,)
            )
            if not cursor.rowcount:
                return False
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, "quitar_clave_ia",
                persona.espacio_id, "espacio",
            )  # fmt: skip
        return True

    async def clave_desde(self, persona: Persona) -> datetime | None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT creado FROM acceso_ia WHERE usuario_id = %s AND clase = 'clave'",
                (persona.usuario_id,),
            )
            fila = await cursor.fetchone()
        return fila[0] if fila else None

    async def fuentes(self, persona: Persona, archivos: Sequence[UUID]) -> list[Fuente]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_FUENTES, (list(archivos),))
            filas = {f[0]: f for f in await cursor.fetchall()}
        return [
            Fuente(str(i), f[0], f[1], f[2], f[3], f[4])
            for i in archivos
            if (f := filas.get(i)) is not None
        ]

    async def dichas(self, persona: Persona) -> list[Afirmacion]:
        return await self._catalogo.afirmaciones(persona)

    async def temas(self, persona: Persona) -> list[tuple[str, str, int]]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_TEMAS)
            return [(f[0], f[1], int(f[2])) for f in await cursor.fetchall()]

    async def versiones(self, persona: Persona, archivo_id: UUID) -> list[UUID]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_VERSIONES, (archivo_id,))
            return [f[0] for f in await cursor.fetchall() if f[0] != archivo_id]

    async def anotar(self, persona: Persona, herramienta: str) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, f"ia_{herramienta}",
                persona.espacio_id, "espacio",
            )  # fmt: skip
