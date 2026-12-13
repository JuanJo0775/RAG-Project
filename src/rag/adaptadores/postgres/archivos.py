"""Repositorio de archivos sobre PostgreSQL (ADR-017)."""

from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.archivo import Archivo, Copia


class RepositorioPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def registrar(self, espacio_id: UUID, huella: str, tamano: int, clave: bytes) -> Archivo:
        await sistema.rescatar_por_huella(self._url, espacio_id, huella)
        async with en_espacio(self._url, espacio_id) as c:
            await c.execute(
                "INSERT INTO archivo (id, espacio_id, huella, tamano, clave)"
                " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (espacio_id, huella) DO NOTHING",
                (uuid7(), espacio_id, huella, tamano, clave),
            )
            # Volver a enviar lo depurado lo guarda de nuevo: quien lo manda lo quiere.
            await c.execute("UPDATE archivo SET depurado_en = NULL WHERE huella = %s", (huella,))
            cursor = await c.execute(
                "SELECT id, huella, tamano, clave, conservado, depurar_pedido IS NOT NULL"
                " FROM archivo WHERE huella = %s",
                (huella,),
            )
            fila = await cursor.fetchone()
        assert fila is not None  # noqa: S101 - se acaba de insertar o ya existía
        return Archivo(*fila)

    async def buscar(self, espacio_id: UUID, archivo_id: UUID) -> Archivo | None:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT id, huella, tamano, clave, conservado FROM archivo WHERE id = %s",
                (archivo_id,),
            )
            fila = await cursor.fetchone()
        return Archivo(*fila) if fila else None

    async def copias(self, espacio_id: UUID, archivo_id: UUID) -> list[Copia]:
        async with en_espacio(self._url, espacio_id) as c:
            cursor = await c.execute(
                "SELECT cuenta, objeto, huella_cifrada, tamano FROM copia"
                " WHERE archivo_id = %s ORDER BY verificada_en",
                (archivo_id,),
            )
            filas = await cursor.fetchall()
        return [Copia(*fila) for fila in filas]

    async def usado(self) -> dict[str, int]:
        # No es de ningún espacio: no pasa por en_espacio.
        async with await psycopg.AsyncConnection.connect(self._url) as c:
            cursor = await c.execute("SELECT cuenta, usado FROM uso_de_cuenta")
            return dict(await cursor.fetchall())

    async def anotar_copia(self, espacio_id: UUID, archivo_id: UUID, copia: Copia) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            nueva = await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada,"
                " tamano) VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                (
                    espacio_id,
                    archivo_id,
                    copia.cuenta,
                    copia.objeto,
                    copia.huella_cifrada,
                    copia.tamano,
                ),
            )
            if nueva.rowcount:
                await c.execute(
                    "INSERT INTO uso_de_cuenta AS u (cuenta, usado) VALUES (%s, %s)"
                    " ON CONFLICT (cuenta) DO UPDATE SET usado = u.usado + EXCLUDED.usado",
                    (copia.cuenta, copia.tamano),
                )

    async def marcar_conservado(self, espacio_id: UUID, archivo_id: UUID, actor: str) -> None:
        async with en_espacio(self._url, espacio_id) as c:
            cambio = await c.execute(
                "UPDATE archivo SET conservado = true WHERE id = %s AND NOT conservado",
                (archivo_id,),
            )
            if cambio.rowcount:
                await c.execute(
                    "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo,"
                    " objetivo_id, operacion)"
                    " VALUES (%s, %s, now(), %s, 'conservar', 'archivo', %s, %s)",
                    (uuid7(), espacio_id, actor, archivo_id, f"conservar:{archivo_id}"),
                )
