"""Lo recibido y su cola de tareas sobre PostgreSQL (SDD §7, ADR-020)."""

from dataclasses import asdict
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID, uuid7

import psycopg
from psycopg.types.json import Jsonb

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.organizacion import VENTANA, unir_a_contexto
from rag.dominio.analisis import clase_de
from rag.dominio.cuota import LIMITE_DEL_CANAL, LIMITE_GRANDE, Limites, decidir, fisico
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.tarea import Tanda, Tarea
from rag.puertos.bandeja import Admision, Uso


async def _tanda_abierta(c: psycopg.AsyncConnection, espacio_id: UUID, conversacion: str) -> UUID:
    """La tanda a la que se suma lo que llega: la de hace poco o la que aún se está guardando."""
    # Un álbum llega en paralelo: de a uno por conversación para que no abra varias.
    await c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (conversacion,))
    cursor = await c.execute(
        "UPDATE tanda SET actualizada = now() WHERE id = (SELECT id FROM tanda g"
        " WHERE g.conversacion = %s AND (g.actualizada > now() - interval '90 seconds'"
        " OR EXISTS (SELECT 1 FROM tarea t WHERE t.tanda_id = g.id"
        " AND t.estado IN ('pendiente', 'en_curso')))"
        " ORDER BY g.actualizada DESC LIMIT 1) RETURNING id",
        (conversacion,),
    )
    if fila := await cursor.fetchone():
        return cast(UUID, fila[0])
    await c.execute(
        "INSERT INTO tanda (id, espacio_id, conversacion) VALUES (%s, %s, %s)",
        (nueva := uuid7(), espacio_id, conversacion),
    )
    return nueva


MAXIMO_POR_DEFECTO = LIMITE_GRANDE


def _restringir(*listas: list[str] | None) -> frozenset[str] | None:
    """Tipos permitidos: lo que permiten todas; None si ninguna restringe."""
    usadas = [frozenset(lista) for lista in listas if lista is not None]
    return frozenset.intersection(*usadas) if usadas else None


async def _ocupado(c: psycopg.AsyncConnection) -> int:
    """Espacio físico del espacio: copias confirmadas más lo reservado por tareas en curso."""
    cursor = await c.execute(
        "SELECT (SELECT coalesce(sum(tamano), 0) FROM copia)"
        " + (SELECT coalesce(sum(reservado), 0) FROM tarea"
        " WHERE estado NOT IN ('hecha', 'rechazada'))"
    )
    fila = await cursor.fetchone()
    return int(fila[0]) if fila else 0


async def _encolar_analisis(
    c: psycopg.AsyncConnection, tarea: Tarea, archivo_id: UUID, clase: str
) -> None:
    """En la misma transacción que da por guardado el archivo: ninguno queda sin su turno."""
    # Si llega otra vez: se reintenta lo que no se pudo, y un audio ya borrado, que acaba de
    # volver a las nubes, se vuelve a borrar sin transcribirlo de nuevo.
    await c.execute(
        "INSERT INTO analisis AS a (archivo_id, espacio_id, clase, nombre, conversacion, duracion)"
        " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (archivo_id) DO UPDATE SET"
        " conversacion = EXCLUDED.conversacion, intentos = 0, no_antes_de = now(),"
        " estado = 'pendiente' WHERE a.estado IN ('omitida', 'fallida')"
        " OR (a.estado = 'hecha' AND a.descartar)",
        (
            archivo_id,
            tarea.espacio_id,
            clase,
            tarea.adjunto.nombre,
            tarea.conversacion,
            tarea.adjunto.duracion,
        ),
    )
    await c.execute("UPDATE archivo SET descartado_en = NULL WHERE id = %s", (archivo_id,))


async def _olvidar_nota(c: psycopg.AsyncConnection, tarea: Tarea) -> None:
    """La nota viaja en su tarea; cerrada esta, solo queda el archivo cifrado."""
    if tarea.adjunto.tipo == "nota":
        await c.execute(
            'UPDATE tarea SET adjunto = adjunto || \'{"referencia": ""}\' WHERE id = %s',
            (tarea.id,),
        )


class BandejaPostgres:
    def __init__(
        self,
        database_url: str,
        copias_por_defecto: int = 1,
        ventana: timedelta = VENTANA,
        maximo_del_canal: int = LIMITE_DEL_CANAL,
    ) -> None:
        self._maximo_del_canal = maximo_del_canal
        self._url = database_url
        self._copias = copias_por_defecto
        self._ventana = ventana

    async def registrar(
        self, persona: Persona, mensaje: Mensaje, adjuntos: tuple[Adjunto, ...]
    ) -> Admision:
        recepcion_id = uuid7()
        async with en_espacio(self._url, persona.espacio_id) as c:
            # Se bloquea el espacio antes de escribir nada: el INSERT de recepcion ya toma un
            # bloqueo suave de su fila y pedir el fuerte después hace que dos envíos se esperen.
            limites = await self._limites(c, persona.espacio_id) if adjuntos else None
            nueva = await c.execute(
                "INSERT INTO recepcion (id, espacio_id, usuario_id, canal, conversacion,"
                " mensaje, texto, fecha, reservado) VALUES (%s, %s, %s, %s, %s, %s, %s, %s,"
                # Escrito con el espacio sensible: no irá a ninguna IA (DS-10).
                " (SELECT sensible FROM espacio WHERE id = %s))"
                " ON CONFLICT (canal, conversacion, mensaje, fecha) DO NOTHING",
                (
                    recepcion_id,
                    persona.espacio_id,
                    persona.usuario_id,
                    mensaje.canal,
                    mensaje.conversacion,
                    mensaje.id,
                    mensaje.texto,
                    mensaje.fecha,
                    persona.espacio_id,
                ),
            )
            if not nueva.rowcount:
                return Admision(False, (), ())
            if limites is None:
                return Admision(True, (), ())
            ocupado = await _ocupado(c)
            admitidos, rechazos = decidir(limites, ocupado, adjuntos)
            if admitidos:
                tanda_id = await _tanda_abierta(c, persona.espacio_id, mensaje.conversacion)
                contexto_id = await unir_a_contexto(
                    c, persona.espacio_id, persona.usuario_id, mensaje.conversacion, self._ventana
                )
                await c.execute(
                    "UPDATE recepcion SET contexto_id = %s WHERE id = %s",
                    (contexto_id, recepcion_id),
                )
            for adjunto in admitidos:
                await c.execute(
                    "INSERT INTO tarea (id, espacio_id, recepcion_id, adjunto, tanda_id, reservado,"
                    " copias) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (
                        uuid7(),
                        persona.espacio_id,
                        recepcion_id,
                        Jsonb(asdict(adjunto)),
                        tanda_id,
                        fisico(adjunto.tamano, limites.copias),
                        limites.copias,
                    ),
                )
        maximo = min(limites.tamano_max, self._maximo_del_canal)
        return Admision(
            True, tuple(admitidos), tuple(rechazos), ocupado, limites.tamano_bytes, maximo
        )

    async def _limites(self, c: psycopg.AsyncConnection, espacio_id: UUID) -> Limites:
        # El bloqueo de la fila del espacio hace que dos envíos a la vez no se pasen de la cuota.
        cursor = await c.execute(
            "SELECT e.tamano_bytes, e.copias, e.tipos, e.tamano_max, u.tipos, u.tamano_max,"
            " u.permite_2_copias, e.vaciar_pendiente FROM espacio e"
            " LEFT JOIN usuario u ON u.id = e.dueno_id"
            " WHERE e.id = %s FOR UPDATE OF e",
            (espacio_id,),
        )
        fila = await cursor.fetchone()
        assert fila is not None  # noqa: S101 - la persona pertenece a este espacio
        tamano, copias, tipos_e, maximo_e, tipos_u, maximo_u, permite_2, vaciando = fila
        copias = copias or self._copias
        if copias == 2 and permite_2 is False:
            copias = 1
        tipos = _restringir(tipos_e, tipos_u)
        maximo = min(x for x in (maximo_e, maximo_u, MAXIMO_POR_DEFECTO) if x is not None)
        return Limites(tamano, copias, tipos, maximo, bool(vaciando), self._maximo_del_canal)

    async def tomar(self, ahora: datetime) -> Tarea | None:
        fila = await sistema.tomar_tarea(self._url, ahora)
        if fila is None:
            return None
        (
            tarea_id,
            espacio_id,
            conversacion,
            usuario_id,
            adjunto,
            intentos,
            tanda_id,
            copias,
            maximo,
        ) = fila
        return Tarea(
            tarea_id,
            espacio_id,
            conversacion,
            f"usuario:{usuario_id}",
            Adjunto(**adjunto),
            intentos,
            tanda_id,
            copias,
            min(maximo, self._maximo_del_canal),
        )

    async def terminar(self, tarea: Tarea, archivo_id: UUID) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tarea SET estado = 'hecha', archivo_id = %s, error = NULL,"
                " bloqueada_hasta = NULL WHERE id = %s",
                (archivo_id, tarea.id),
            )
            await _olvidar_nota(c, tarea)
            if clase := clase_de(tarea.adjunto.tipo, tarea.adjunto.nombre):
                await _encolar_analisis(c, tarea, archivo_id, clase)

    async def rechazar(self, tarea: Tarea, motivo: str) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tarea SET estado = 'rechazada', error = %s, bloqueada_hasta = NULL"
                " WHERE id = %s",
                (motivo, tarea.id),
            )
            await _olvidar_nota(c, tarea)

    async def uso(self, tarea: Tarea) -> Uso:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            cursor = await c.execute(
                "SELECT (SELECT coalesce(sum(tamano), 0) FROM copia), tamano_bytes, aviso_cuota"
                " FROM espacio WHERE id = %s",
                (tarea.espacio_id,),
            )
            fila = await cursor.fetchone()
            assert fila is not None  # noqa: S101 - la tarea pertenece a este espacio
            confirmado, tamano, aviso = int(fila[0]), int(fila[1]), int(fila[2])
            if aviso and confirmado * 100 < 80 * tamano:  # bajó del 80 %: vuelve a avisar
                await c.execute(
                    "UPDATE espacio SET aviso_cuota = 0 WHERE id = %s", (tarea.espacio_id,)
                )
                aviso = 0
        return Uso(confirmado, tamano, aviso)

    async def anotar_umbral(self, tarea: Tarea, umbral: int) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE espacio SET aviso_cuota = %s WHERE id = %s", (umbral, tarea.espacio_id)
            )

    async def reintentar(self, tarea: Tarea, cuando: datetime, error: str) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tarea SET estado = 'reintentar', no_antes_de = %s, error = %s,"
                " bloqueada_hasta = NULL WHERE id = %s",
                (cuando, error, tarea.id),
            )

    async def tanda(self, tarea: Tarea, hecha: bool) -> Tanda:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            cursor = await c.execute("SELECT aviso FROM tanda WHERE id = %s", (tarea.tanda_id,))
            aviso = await cursor.fetchone()
            cursor = await c.execute(
                "SELECT usuario_id FROM recepcion WHERE id = (SELECT recepcion_id FROM tarea"
                " WHERE id = %s)",
                (tarea.id,),
            )
            autor = await cursor.fetchone()
            cursor = await c.execute(
                "SELECT id, adjunto ->> 'tipo', adjunto ->> 'nombre', estado, error FROM tarea"
                " WHERE tanda_id = %s OR id = %s ORDER BY id",
                (tarea.tanda_id, tarea.tanda_id),
            )
            filas = await cursor.fetchall()
        guardados, fallos, rechazados, en_curso = [], [], [], 0
        for tarea_id, tipo, nombre, estado, error in filas:
            if estado == "hecha" or (hecha and tarea_id == tarea.id):
                guardados.append((tipo, nombre))
            elif estado == "reintentar":
                fallos.append(nombre)
            elif estado == "rechazada":
                rechazados.append((nombre, error))
            else:
                en_curso += 1
        return Tanda(
            aviso[0] if aviso else None,
            tuple(guardados),
            en_curso,
            tuple(fallos),
            tuple(rechazados),
            await sistema.etiqueta_de(self._url, autor[0], tarea.espacio_id) if autor else "",
        )

    async def anotar_aviso(self, tarea: Tarea, mensaje_id: str) -> None:
        async with en_espacio(self._url, tarea.espacio_id) as c:
            await c.execute(
                "UPDATE tanda SET aviso = %s WHERE id = %s", (mensaje_id, tarea.tanda_id)
            )

    async def proxima(self) -> datetime | None:
        return await sistema.proxima_tarea(self._url)
