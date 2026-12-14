"""Los informes encargados, en PostgreSQL."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID, uuid7

from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.comunes import DICHO_PARA_IA
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.informe import Fuente
from rag.dominio.persona import Persona
from rag.puertos.informes import Encargo, Material

# Lo que puede ir a la IA: entendido y nunca sensible, ni ahora ni cuando se guardó (DS-10).
_DICHO = DICHO_PARA_IA.format(columna="archivo_id")
# Solo se unen textos fijos; los valores van aparte.
_FUENTES = (
    "SELECT a.archivo_id, coalesce(el.titulo, a.nombre), el.fecha, a.nombre,"  # noqa: S608
    " a.resumen || chr(10) || a.texto || coalesce(chr(10) || "
    + _DICHO
    + ", ''), coalesce(el.sensible, false)"
    " FROM analisis a LEFT JOIN version v ON v.archivo_id = a.archivo_id"
    " LEFT JOIN elemento el ON el.id = v.elemento_id"
    " WHERE a.archivo_id = ANY(%s) AND a.estado = 'hecha' ORDER BY el.fecha, a.nombre"
)


class InformesPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url
        self._catalogo = CatalogoPostgres(database_url)

    async def permitido(self, espacio_id: UUID) -> bool:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT NOT sensible AND estado = 'activo' FROM espacio WHERE id = %s",
                (espacio_id,),
            )
            fila = await cursor.fetchone()
        return bool(fila and fila[0])

    async def frenada(self, espacio_id: UUID) -> bool:
        return await sistema.ia_frenada(self._url, espacio_id)

    async def encargar(
        self, persona: Persona, conversacion: str, pedido: str, archivos: Sequence[UUID]
    ) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            await c.execute(
                "INSERT INTO resultado (id, espacio_id, usuario_id, conversacion, pedido,"
                " archivos) VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    uuid7(),
                    persona.espacio_id,
                    persona.usuario_id,
                    conversacion,
                    pedido,
                    list(archivos),
                ),
            )

    async def tomar(self, ahora: datetime) -> Encargo | None:
        fila = await sistema.tomar_encargo(self._url, ahora)
        if fila is None:
            return None
        id_, espacio, conversacion, pedido, archivos, intentos = fila
        return Encargo(id_, espacio, conversacion, pedido, tuple(archivos), intentos)

    async def puede_recibir(self, encargo: Encargo) -> bool:
        return await sistema.puede_recibir_informe(self._url, encargo.id)

    async def material(self, encargo: Encargo) -> Material:
        async with en_espacio(self._url, encargo.espacio_id) as c:
            cursor = await c.execute(_FUENTES, (list(encargo.archivos),))
            filas = await cursor.fetchall()
        utiles = [f for f in filas if not f[5]]
        fuentes = tuple(
            Fuente(f"f{n}", f[0], f[1], f[2], f[3], f[4]) for n, f in enumerate(utiles, 1)
        )
        quienes = {f.archivo_id for f in fuentes}
        persona = Persona(encargo.id, encargo.espacio_id, "")  # solo cuenta el espacio
        dichas = await self._catalogo.afirmaciones(persona)
        return Material(
            fuentes,
            tuple(a for a in dichas if a.archivo_id in quienes),
            len(filas) - len(utiles),
        )

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "INSERT INTO uso_ia (espacio_id, modelo, tarea, fichas) VALUES (%s, %s, %s, %s)",
                (espacio_id, modelo, tarea, fichas),
            )

    async def terminar(
        self, encargo: Encargo, titulo: str, modelo: str, citados: Sequence[UUID], contenido: str
    ) -> None:
        async with en_espacio(self._url, encargo.espacio_id) as c:
            await c.execute(
                "UPDATE resultado SET estado = 'hecho', titulo = %s, modelo = %s, citados = %s,"
                " contenido = %s WHERE id = %s",
                (titulo, modelo, list(citados), Jsonb(contenido, dumps=str), encargo.id),
            )

    async def fallar(self, encargo: Encargo) -> None:
        async with en_espacio(self._url, encargo.espacio_id) as c:
            await c.execute("UPDATE resultado SET estado = 'fallido' WHERE id = %s", (encargo.id,))

    async def reintentar(self, encargo: Encargo, cuando: datetime) -> None:
        async with en_espacio(self._url, encargo.espacio_id) as c:
            await c.execute(
                "UPDATE resultado SET no_antes_de = %s WHERE id = %s", (cuando, encargo.id)
            )

    async def proxima(self) -> datetime | None:
        return await sistema.proximo_encargo(self._url)

    async def citados(self, persona: Persona, resultado_id: UUID) -> list[UUID]:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute("SELECT citados FROM resultado WHERE id = %s", (resultado_id,))
            fila = await cursor.fetchone()
        return list(fila[0]) if fila else []
