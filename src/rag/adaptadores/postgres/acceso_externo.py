"""Los accesos de chats externos y lo que leen, en PostgreSQL."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID, uuid7

from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.comunes import DICHO_PARA_IA, anotar_evento
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.informe import Fuente
from rag.dominio.persona import Persona
from rag.puertos.acceso_externo import CLAVE, Clave, Secreto

_DICHO = DICHO_PARA_IA.format(columna="archivo_id")
# Solo se unen textos fijos; los valores van aparte.
_FUENTES = (
    "SELECT a.archivo_id, coalesce(el.titulo, a.nombre), el.fecha, a.nombre,"  # noqa: S608
    " a.resumen || chr(10) || a.texto || coalesce(chr(10) || " + _DICHO + ", '')"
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

    async def revocar(self, persona: Persona, clave_id: UUID | None = None) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            if clave_id is None:
                cursor = await c.execute(
                    "DELETE FROM acceso_ia WHERE usuario_id = %s", (persona.usuario_id,)
                )
            else:
                cursor = await c.execute(
                    "DELETE FROM acceso_ia WHERE usuario_id = %(quien)s AND ((id = %(id)s"
                    " AND clase = 'clave') OR datos ->> 'clave' = (SELECT huella FROM acceso_ia"
                    " WHERE id = %(id)s AND usuario_id = %(quien)s AND clase = 'clave'))",
                    {"quien": persona.usuario_id, "id": clave_id},
                )
            if not cursor.rowcount:
                return False
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, "quitar_clave_ia",
                persona.espacio_id, "espacio",
            )  # fmt: skip
        return True

    async def desconectar(self, persona: Persona, ia: str) -> bool:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "DELETE FROM acceso_ia WHERE usuario_id = %s AND clase <> 'clave'"
                " AND datos ->> 'ia' = %s",
                (persona.usuario_id, ia),
            )
            if not cursor.rowcount:
                return False
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, "desconectar_ia",
                persona.espacio_id, "espacio",
            )  # fmt: skip
        return True

    async def claves(self, persona: Persona) -> list[Clave]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "SELECT k.id, coalesce(k.datos ->> 'numero', '1')::int, k.creado, ARRAY("
                " SELECT DISTINCT t.datos ->> 'ia' FROM acceso_ia t"
                " WHERE t.usuario_id = k.usuario_id AND t.clase IN ('acceso', 'renovacion')"
                " AND t.datos ->> 'clave' = k.huella AND t.datos ->> 'ia' <> ''"
                " AND (t.vence IS NULL OR t.vence > now()) ORDER BY 1)"
                " FROM acceso_ia k WHERE k.usuario_id = %s AND k.clase = 'clave'"
                " ORDER BY k.creado, k.id",
                (persona.usuario_id,),
            )
            filas = await cursor.fetchall()
        return [Clave(f[0], f[1], f[2], tuple(f[3])) for f in filas]

    async def fuentes(self, persona: Persona, archivos: Sequence[UUID]) -> list[Fuente]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(_FUENTES, (list(archivos),))
            filas = {f[0]: f for f in await cursor.fetchall()}
            cursor = await c.execute(
                "SELECT archivo_id, nombre, texto FROM contenido WHERE archivo_id = ANY(%s)"
                " ORDER BY archivo_id, posicion",
                (list(filas),),
            )
            dentro: dict[UUID, list[tuple[str, str]]] = {}
            for archivo_id, nombre, texto in await cursor.fetchall():
                dentro.setdefault(archivo_id, []).append((nombre, texto))
        return [
            Fuente(str(i), f[0], f[1], f[2], f[3], f[4], tuple(dentro.get(i, ())))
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
        return await self._catalogo.versiones(persona, archivo_id)

    async def anotar(self, persona: Persona, herramienta: str) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, f"ia_{herramienta}",
                persona.espacio_id, "espacio",
            )  # fmt: skip
