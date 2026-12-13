"""La cola de análisis sobre PostgreSQL: cada espacio dentro de en_espacio (ADR-017)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID, uuid7

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.busqueda import llano
from rag.puertos.analisis import Trabajo


class AnalisisPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def tomar(self, ahora: datetime) -> Trabajo | None:
        fila = await sistema.tomar_analisis(self._url, ahora)
        return Trabajo(*fila) if fila else None

    async def permitido(self, espacio_id: UUID) -> bool:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT NOT sensible AND estado = 'activo' FROM espacio WHERE id = %s",
                (espacio_id,),
            )
            fila = await cursor.fetchone()
        return bool(fila and fila[0])

    async def guardar(
        self,
        trabajo: Trabajo,
        resumen: str,
        texto: str,
        descartar: bool,
        motivo: str | None,
        contenidos: Sequence[tuple[str, str]] = (),
    ) -> None:
        # Postgres no admite el carácter nulo en un texto.
        resumen, texto = resumen.replace("\0", ""), texto.replace("\0", "")
        async with en_espacio(self._url, trabajo.espacio_id) as c:
            for posicion, (nombre, dentro) in enumerate(contenidos):
                await c.execute(
                    "INSERT INTO contenido (espacio_id, archivo_id, posicion, nombre, texto)"
                    " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (archivo_id, posicion)"
                    " DO UPDATE SET nombre = EXCLUDED.nombre, texto = EXCLUDED.texto",
                    (
                        trabajo.espacio_id,
                        trabajo.archivo_id,
                        posicion,
                        nombre.replace("\0", ""),
                        dentro.replace("\0", ""),
                    ),
                )
            await c.execute(
                "UPDATE analisis SET resumen = %s, texto = %s, llano = %s, motivo = %s,"
                " descartar = %s, estado = %s,"
                " bloqueada_hasta = CASE WHEN %s THEN bloqueada_hasta END WHERE archivo_id = %s",
                (
                    resumen,
                    texto,
                    llano(f"{resumen}\n{texto}"),
                    motivo,
                    descartar,
                    "en_curso" if descartar else "hecha",
                    descartar,
                    trabajo.archivo_id,
                ),
            )

    async def cerrar(self, trabajo: Trabajo, estado: str, motivo: str) -> None:
        async with en_espacio(self._url, trabajo.espacio_id) as c:
            await c.execute(
                "UPDATE analisis SET estado = %s, motivo = %s, bloqueada_hasta = NULL"
                " WHERE archivo_id = %s",
                (estado, motivo, trabajo.archivo_id),
            )

    async def reintentar(self, trabajo: Trabajo, cuando: datetime, motivo: str) -> None:
        async with en_espacio(self._url, trabajo.espacio_id) as c:
            await c.execute(
                "UPDATE analisis SET estado = 'reintentar', no_antes_de = %s, motivo = %s,"
                " bloqueada_hasta = NULL WHERE archivo_id = %s",
                (cuando, motivo, trabajo.archivo_id),
            )

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "INSERT INTO uso_ia (espacio_id, modelo, tarea, fichas) VALUES (%s, %s, %s, %s)",
                (espacio_id, modelo, tarea, fichas),
            )

    async def quitar_copia(self, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
        await sistema.quitar_copia(self._url, espacio_id, archivo_id, cuenta)

    async def audio_descartado(self, trabajo: Trabajo) -> None:
        async with en_espacio(self._url, trabajo.espacio_id) as c:
            await c.execute(
                "UPDATE analisis SET estado = 'hecha', bloqueada_hasta = NULL"
                " WHERE archivo_id = %s",
                (trabajo.archivo_id,),
            )
            await c.execute(
                "UPDATE archivo SET descartado_en = now() WHERE id = %s", (trabajo.archivo_id,)
            )
            await c.execute(
                "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo,"
                " objetivo_id, operacion)"
                " VALUES (%s, %s, now(), 'sistema', 'descartar_audio', 'archivo', %s, %s)",
                (uuid7(), trabajo.espacio_id, trabajo.archivo_id, f"descartar:{uuid7()}"),
            )

    async def queda_algo(self, espacio_id: UUID, conversacion: str) -> bool:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT 1 FROM analisis WHERE conversacion = %s"
                " AND estado IN ('pendiente', 'en_curso', 'reintentar') LIMIT 1",
                (conversacion,),
            )
            return await cursor.fetchone() is not None

    async def proxima(self) -> datetime | None:
        return await sistema.proximo_analisis(self._url)
