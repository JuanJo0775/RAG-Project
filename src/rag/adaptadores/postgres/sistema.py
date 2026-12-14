"""Lo que se consulta antes de saber el espacio, y tablas sin espacio (ADR-020).

Usa la conexión dueña, que no está sujeta a la seguridad por filas: cada consulta nueva aquí se
revisa como un cambio de seguridad.
"""

from datetime import datetime, timedelta
from typing import Any, LiteralString
from uuid import UUID, uuid7

import psycopg
from psycopg import sql

from rag.adaptadores.postgres.comunes import PERMISOS, anotar_evento
from rag.dominio.espacios import (
    DIAS_DE_PAPELERA,
    Reparto,
    motivo_de_borrado,
    motivo_de_creacion,
    motivo_de_tamano,
    motivo_de_vaciado,
    plan_de_reparto,
)
from rag.dominio.persona import ADMINISTRADOR, Persona, transicion_valida
from rag.puertos.espacios import LimiteExcedido

BLOQUEO_DE_TAREA = timedelta(minutes=15)  # si el proceso cae, otro la retoma después


async def _todas(
    url: str, consulta: LiteralString, datos: tuple[object, ...] | None = None
) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        return await (await c.execute(consulta, datos)).fetchall()


# Entra a un espacio quien es miembro, si el espacio no está en la papelera y su dueño no fue
# revocado. Un dueño suspendido no entra, pero sus invitados siguen (RQF-63, RQF-65).
DUENO = " LEFT JOIN usuario d ON d.id = e.dueno_id"
ACCESO = " AND e.estado = 'activo' AND coalesce(d.estado, 'activo') <> 'revocado'"


async def _una(
    url: str, consulta: LiteralString, datos: tuple[object, ...] | dict[str, object]
) -> tuple[Any, ...] | None:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(consulta, datos)
        return await cursor.fetchone() if cursor.description else None


async def persona(url: str, canal: str, remitente: str) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "SELECT u.id, m.espacio_id, m.rol FROM usuario u"  # noqa: S608 - DUENO y ACCESO son constantes, sin datos
        " JOIN membresia m ON m.usuario_id = u.id AND m.baja IS NULL"
        " JOIN espacio e ON e.id = m.espacio_id"
        + DUENO
        + " LEFT JOIN sesion s ON s.usuario_id = u.id"
        " WHERE u.canal = %s AND u.id_en_canal = %s AND u.estado = 'activo'"
        + ACCESO
        + " ORDER BY (m.espacio_id = s.espacio_activo) DESC NULLS LAST,"
        " m.rol = 'administrador' DESC, m.alta LIMIT 1",
        (canal, remitente),
    )


async def espacio_de_invitacion(url: str, huella: str) -> UUID | None:
    fila = await _una(url, "SELECT espacio_id FROM invitacion WHERE huella = %s", (huella,))
    return fila[0] if fila else None


async def bloqueado(url: str, canal: str, remitente: str, ahora: datetime) -> bool:
    fila = await _una(
        url,
        "SELECT 1 FROM intento WHERE canal = %s AND id_en_canal = %s AND bloqueado_hasta > %s",
        (canal, remitente, ahora),
    )
    return fila is not None


async def anotar_desconocido(url: str, canal: str, remitente: str, ahora: datetime) -> None:
    await _una(
        url,
        "INSERT INTO intento (canal, id_en_canal, ultimo) VALUES (%s, %s, %s)"
        " ON CONFLICT (canal, id_en_canal) DO UPDATE SET ultimo = EXCLUDED.ultimo",
        (canal, remitente, ahora),
    )


async def anotar_fallo(url: str, canal: str, remitente: str, ahora: datetime) -> bool:
    fila = await _una(
        url,
        "INSERT INTO intento AS i (canal, id_en_canal, ultimo, fallos) VALUES (%s, %s, %s, 1)"
        " ON CONFLICT (canal, id_en_canal) DO UPDATE SET ultimo = EXCLUDED.ultimo,"
        " fallos = CASE WHEN i.fallos >= 4 THEN 0 ELSE i.fallos + 1 END,"
        " bloqueado_hasta = CASE WHEN i.fallos >= 4 THEN %s ELSE i.bloqueado_hasta END"
        " RETURNING fallos = 0",
        (canal, remitente, ahora, ahora + timedelta(hours=24)),
    )
    return bool(fila and fila[0])


async def tomar_tarea(url: str, ahora: datetime) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "WITH elegida AS (SELECT id FROM tarea WHERE"
        " (estado IN ('pendiente', 'reintentar') AND no_antes_de <= %s)"
        " OR (estado = 'en_curso' AND bloqueada_hasta <= %s)"
        " ORDER BY no_antes_de, id FOR UPDATE SKIP LOCKED LIMIT 1)"
        " UPDATE tarea t SET estado = 'en_curso', intentos = t.intentos + 1,"
        " bloqueada_hasta = %s FROM elegida, recepcion r, espacio e"
        " LEFT JOIN usuario u ON u.id = e.dueno_id"
        " WHERE t.id = elegida.id AND r.id = t.recepcion_id AND e.id = t.espacio_id"
        " RETURNING t.id, t.espacio_id, r.conversacion, r.usuario_id, t.adjunto, t.intentos,"
        " coalesce(t.tanda_id, t.id), t.copias,"
        " least(coalesce(e.tamano_max, 209715200), coalesce(u.tamano_max, 209715200))",
        (ahora, ahora, ahora + BLOQUEO_DE_TAREA),
    )


async def proxima_tarea(url: str) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(CASE WHEN estado = 'en_curso' THEN bloqueada_hasta ELSE no_antes_de END)"
        " FROM tarea WHERE estado NOT IN ('hecha', 'rechazada')",
        (),
    )
    return fila[0] if fila else None


_BORRADO = "EXISTS (SELECT 1 FROM archivo x WHERE x.id = a.archivo_id AND x.borrar_en IS NOT NULL)"


async def tomar_analisis(url: str, ahora: datetime) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "WITH elegida AS (SELECT a.archivo_id FROM analisis a"  # noqa: S608 - textos fijos
        " JOIN espacio e ON e.id = a.espacio_id AND e.estado = 'activo' WHERE"
        " ((a.estado IN ('pendiente', 'reintentar') AND a.no_antes_de <= %s)"
        " OR (a.estado = 'en_curso' AND a.bloqueada_hasta <= %s))"
        " AND (a.descartar OR NOT rag_ia_frenada(a.espacio_id))"
        " AND NOT "
        + _BORRADO
        + " ORDER BY a.no_antes_de, a.archivo_id FOR UPDATE OF a SKIP LOCKED LIMIT 1)"
        " UPDATE analisis a SET estado = 'en_curso', intentos = a.intentos + 1,"
        " bloqueada_hasta = %s FROM elegida, espacio e"
        " WHERE a.archivo_id = elegida.archivo_id AND e.id = a.espacio_id"
        " RETURNING a.espacio_id, a.archivo_id, a.clase, a.nombre, a.conversacion, a.intentos,"
        " e.sensible, a.descartar, a.duracion",
        (ahora, ahora, ahora + BLOQUEO_DE_TAREA),
    )


async def proximo_analisis(url: str) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(CASE WHEN a.estado = 'en_curso' THEN a.bloqueada_hasta ELSE a.no_antes_de END)"  # noqa: S608
        " FROM analisis a JOIN espacio e ON e.id = a.espacio_id AND e.estado = 'activo'"
        " WHERE a.estado IN ('pendiente', 'en_curso', 'reintentar') AND NOT " + _BORRADO,
        (),
    )
    return fila[0] if fila else None


# Un contexto se puede organizar cuando está cerrado y ya no falta guardar ni entender nada suyo.
_CONTEXTO_LISTO = (
    " JOIN espacio e ON e.id = c.espacio_id AND e.estado = 'activo'"
    " WHERE c.estado IN ('pendiente', 'en_curso', 'reintentar')"
    " AND NOT rag_ia_frenada(c.espacio_id) AND NOT EXISTS ("
    "SELECT 1 FROM recepcion r JOIN tarea t ON t.recepcion_id = r.id"
    " LEFT JOIN analisis a ON a.archivo_id = t.archivo_id WHERE r.contexto_id = c.id"
    " AND (t.estado NOT IN ('hecha', 'rechazada')"
    " OR (a.estado IN ('pendiente', 'en_curso', 'reintentar') AND NOT EXISTS (SELECT 1"
    " FROM archivo x WHERE x.id = a.archivo_id AND x.borrar_en IS NOT NULL))))"
)
_CUANDO_TOCA = (
    "CASE WHEN c.estado = 'en_curso' THEN c.bloqueada_hasta"
    " ELSE greatest(c.no_antes_de, coalesce(c.cerrado, c.ultimo + %(ventana)s)) END"
)


async def tomar_contexto(url: str, ahora: datetime, ventana: timedelta) -> tuple[Any, ...] | None:
    return await _una(
        url,
        # Solo se unen textos fijos de este módulo; los valores van aparte.
        "WITH elegido AS (SELECT c.id FROM contexto c"  # noqa: S608
        + _CONTEXTO_LISTO
        + " AND "
        + _CUANDO_TOCA
        + " <= %(ahora)s ORDER BY c.no_antes_de, c.abierto FOR UPDATE OF c SKIP LOCKED LIMIT 1)"
        " UPDATE contexto c SET estado = 'en_curso', intentos = c.intentos + 1,"
        " cerrado = coalesce(c.cerrado, c.ultimo), bloqueada_hasta = %(hasta)s"
        " FROM elegido, espacio e WHERE c.id = elegido.id AND e.id = c.espacio_id"
        # También si algo de este envío se dejó sin analizar por ser sensible (DS-10).
        " RETURNING c.id, c.espacio_id, c.conversacion, c.intentos, e.sensible OR EXISTS"
        " (SELECT 1 FROM recepcion r JOIN tarea t ON t.recepcion_id = r.id"
        " JOIN analisis a ON a.archivo_id = t.archivo_id"
        " WHERE r.contexto_id = c.id AND a.motivo = 'sensible')",
        {"ahora": ahora, "ventana": ventana, "hasta": ahora + BLOQUEO_DE_TAREA},
    )


async def proximo_contexto(url: str, ventana: timedelta) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(" + _CUANDO_TOCA + ") FROM contexto c" + _CONTEXTO_LISTO,  # noqa: S608
        {"ventana": ventana},
    )
    return fila[0] if fila else None


# A quien ya no está en el espacio, o no puede entrar, no se le recuerda nada de él (RNF-31).
_RECORDABLES = (
    " FROM pregunta p JOIN contexto c ON c.id = p.contexto_id"
    " JOIN usuario u ON u.id = c.usuario_id AND u.estado = 'activo'"
    " JOIN espacio e ON e.id = p.espacio_id"
    " JOIN membresia m ON m.espacio_id = p.espacio_id AND m.usuario_id = c.usuario_id"
    " AND m.baja IS NULL" + DUENO + " WHERE p.estado = 'abierta' AND NOT p.recordada" + ACCESO
)


async def tomar_encargo(url: str, ahora: datetime) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "UPDATE resultado SET intentos = intentos + 1 WHERE id = (SELECT id FROM resultado"
        " WHERE estado = 'pendiente' AND no_antes_de <= %s AND NOT rag_ia_frenada(espacio_id)"
        " ORDER BY no_antes_de, id"
        " FOR UPDATE SKIP LOCKED LIMIT 1)"
        " RETURNING id, espacio_id, conversacion, pedido, archivos, intentos",
        (ahora,),
    )


async def proximo_encargo(url: str) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(no_antes_de) FROM resultado WHERE estado = 'pendiente'"
        " AND NOT rag_ia_frenada(espacio_id)",
        (),
    )
    return fila[0] if fila else None


async def puede_recibir_informe(url: str, resultado_id: UUID) -> bool:
    """Si quien lo pidió sigue dentro: solo entonces se le envía (RNF-31)."""
    fila = await _una(
        url,
        "SELECT 1 FROM resultado r JOIN usuario u ON u.id = r.usuario_id AND u.estado = 'activo'"  # noqa: S608 - textos fijos
        " JOIN espacio e ON e.id = r.espacio_id"
        " JOIN membresia m ON m.espacio_id = r.espacio_id AND m.usuario_id = r.usuario_id"
        " AND m.baja IS NULL" + DUENO + " WHERE r.id = %s" + ACCESO,
        (resultado_id,),
    )
    return fila is not None


async def acceso_externo(url: str, huella: str, clases: list[str]) -> tuple[Any, ...] | None:
    # Quien salió del espacio, o volvió después, no conserva lo que tenía (RNF-48).
    return await _una(
        url,
        "SELECT a.usuario_id, a.espacio_id, m.rol, a.clase, a.creado, a.datos FROM acceso_ia a"
        " JOIN membresia m ON m.espacio_id = a.espacio_id AND m.usuario_id = a.usuario_id"
        " AND m.baja IS NULL AND a.creado >= m.alta"
        " JOIN usuario u ON u.id = a.usuario_id AND u.estado = 'activo'"
        " JOIN espacio e ON e.id = a.espacio_id AND e.estado = 'activo' AND NOT e.sensible"
        " WHERE a.huella = %s AND a.clase = ANY(%s) AND (a.vence IS NULL OR a.vence > now())",
        (huella, clases),
    )


async def hay_vectores(url: str) -> bool:
    fila = await _una(
        url,
        "SELECT 1 FROM information_schema.columns"
        " WHERE table_name = 'significado' AND column_name = 'vector'",
        (),
    )
    return fila is not None


async def proximo_por_indexar(url: str) -> tuple[Any, ...] | None:
    # Solo lo ya organizado y nunca sensible: ni el espacio ahora, ni el elemento entonces (DS-10).
    return await _una(
        url,
        "SELECT a.espacio_id, a.archivo_id, a.nombre, a.resumen, a.texto FROM analisis a"
        " JOIN espacio e ON e.id = a.espacio_id AND e.estado = 'activo' AND NOT e.sensible"
        " JOIN version v ON v.archivo_id = a.archivo_id"
        " JOIN elemento el ON el.id = v.elemento_id AND NOT el.sensible AND el.borrar_en IS NULL"
        " WHERE a.estado = 'hecha' AND NOT rag_ia_frenada(a.espacio_id)"
        " AND NOT EXISTS (SELECT 1 FROM significado s WHERE s.archivo_id = a.archivo_id)"
        " LIMIT 1",
        (),
    )


async def puede_recibir(url: str, contexto_id: UUID) -> bool:
    """Si quien envió aquello sigue dentro: solo entonces se le habla del espacio (RNF-31)."""
    fila = await _una(
        url,
        "SELECT 1 FROM contexto c JOIN usuario u ON u.id = c.usuario_id AND u.estado = 'activo'"  # noqa: S608 - textos fijos
        " JOIN espacio e ON e.id = c.espacio_id"
        " JOIN membresia m ON m.espacio_id = c.espacio_id AND m.usuario_id = c.usuario_id"
        " AND m.baja IS NULL" + DUENO + " WHERE c.id = %s" + ACCESO,
        (contexto_id,),
    )
    return fila is not None


async def preguntas_por_recordar(url: str, ahora: datetime) -> list[tuple[UUID, list[UUID]]]:
    filas = await _todas(
        url,
        "SELECT p.espacio_id, array_agg(p.id)"
        + _RECORDABLES  # noqa: S608 - textos fijos
        + " AND p.creada <= %s - interval '7 days' GROUP BY p.espacio_id",
        (ahora,),
    )
    return [(f[0], f[1]) for f in filas]


async def proximo_recordatorio(url: str) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(p.creada) + interval '7 days'" + _RECORDABLES,  # noqa: S608 - textos fijos
        (),
    )
    return fila[0] if fila else None


async def leer_credencial(url: str, nombre: str) -> tuple[Any, ...] | None:
    return await _una(url, "SELECT contenido, semilla FROM credencial WHERE nombre = %s", (nombre,))


async def guardar_credencial(url: str, nombre: str, contenido: bytes, semilla: str) -> None:
    await _una(
        url,
        "INSERT INTO credencial (nombre, contenido, semilla) VALUES (%s, %s, %s)"
        " ON CONFLICT (nombre) DO UPDATE SET contenido = EXCLUDED.contenido,"
        " semilla = EXCLUDED.semilla, actualizada_en = now()",
        (nombre, contenido, semilla),
    )


async def copias_a_respaldar(url: str) -> list[tuple[Any, ...]]:
    """Solo para el respaldo que corre la persona dueña: todas las copias, de todo espacio."""
    return await _todas(
        url,
        "SELECT archivo_id, cuenta, objeto, huella_cifrada FROM copia"
        " ORDER BY archivo_id, verificada_en",
    )


async def originales_conservados(url: str) -> list[tuple[Any, ...]]:
    """Solo para restaurar: cada original con el nombre con que llegó."""
    return await _todas(
        url,
        "SELECT a.espacio_id, a.id, (SELECT t.adjunto ->> 'nombre' FROM tarea t"
        " WHERE t.archivo_id = a.id LIMIT 1) FROM archivo a WHERE a.conservado"
        " AND a.descartado_en IS NULL AND a.depurado_en IS NULL ORDER BY a.id",  # solo lo que hay
    )


# --- Espacios de un usuario: la asignación se reparte entre varios, por eso va aquí (ADR-020).

OCUPADO = (  # `sum` devuelve numeric: sin el ::bigint llega como Decimal y la barra falla
    "((SELECT coalesce(sum(c.tamano), 0) FROM copia c WHERE c.espacio_id = e.id)"
    " + (SELECT coalesce(sum(t.reservado), 0) FROM tarea t WHERE t.espacio_id = e.id"
    " AND t.estado NOT IN ('hecha', 'rechazada')))::bigint"
)


async def espacios_de(url: str, usuario_id: UUID) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT e.id, e.nombre, e.tipo, m.rol, e.tamano_bytes, " + OCUPADO + ","  # noqa: S608 - OCUPADO es una constante, sin datos
            " (SELECT count(*) FROM membresia x WHERE x.espacio_id = e.id AND x.baja IS NULL)"
            " FROM membresia m JOIN espacio e ON e.id = m.espacio_id"
            + DUENO
            + " WHERE m.usuario_id = %s AND m.baja IS NULL"
            + ACCESO
            + " ORDER BY m.alta, e.creado_en",
            (usuario_id,),
        )
        return await cursor.fetchall()


async def _bloquear_usuario(c: psycopg.AsyncConnection, usuario_id: UUID) -> tuple[int, int]:
    """Bloquea al usuario: dos repartos a la vez no pasan de su asignación."""
    cursor = await c.execute(
        "SELECT asignacion_bytes, max_espacios FROM usuario WHERE id = %s FOR UPDATE",
        (usuario_id,),
    )
    fila = await cursor.fetchone()
    assert fila is not None  # noqa: S101 - el usuario existe: acaba de hablar
    return int(fila[0]), int(fila[1])


async def cupo_de(url: str, usuario_id: UUID) -> tuple[int, int, int, int, bool]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT u.asignacion_bytes, coalesce(sum(e.tamano_bytes), 0),"
            " count(e.id) FILTER (WHERE e.estado = 'activo'),"
            " u.max_espacios, u.permite_2_copias FROM usuario u"
            " LEFT JOIN espacio e ON e.dueno_id = u.id WHERE u.id = %s GROUP BY u.id",
            (usuario_id,),
        )
        fila = await cursor.fetchone()
    assert fila is not None  # noqa: S101
    return int(fila[0]), int(fila[1]), int(fila[2]), int(fila[3]), bool(fila[4])


async def crear_espacio(url: str, usuario_id: UUID, nombre: str, tamano: int) -> UUID:
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        asignacion, maximo = await _bloquear_usuario(c, usuario_id)
        cursor = await c.execute(
            "SELECT tamano_bytes, estado FROM espacio WHERE dueno_id = %s", (usuario_id,)
        )
        filas = await cursor.fetchall()
        tamanos = [int(fila[0]) for fila in filas]  # lo de la papelera sigue contado
        activos = sum(fila[1] == "activo" for fila in filas)
        if motivo := motivo_de_creacion(asignacion, maximo, tamanos, tamano, activos):
            raise LimiteExcedido(motivo)
        return await _insertar_espacio(c, usuario_id, nombre, tamano)


async def _insertar_espacio(
    c: psycopg.AsyncConnection, usuario_id: UUID, nombre: str, tamano: int
) -> UUID:
    espacio_id = uuid7()
    await c.execute(
        "INSERT INTO espacio (id, nombre, tamano_bytes, dueno_id) VALUES (%s, %s, %s, %s)",
        (espacio_id, nombre, tamano, usuario_id),
    )
    await c.execute(
        "INSERT INTO membresia (espacio_id, usuario_id, rol, permisos) VALUES (%s, %s, %s, %s)",
        (espacio_id, usuario_id, ADMINISTRADOR, PERMISOS[ADMINISTRADOR]),
    )
    await anotar_evento(c, espacio_id, usuario_id, "crear_espacio", espacio_id, "espacio")
    return espacio_id


async def _plan(
    c: psycopg.AsyncConnection, usuario_id: UUID, asignacion: int, nuevo: int
) -> Reparto | None:
    """El reparto con los datos de ahora; lo de la papelera sigue contado y no se toca."""
    cursor = await c.execute(
        "SELECT e.id, e.nombre, e.tamano_bytes, " + OCUPADO + ", e.estado FROM espacio e"  # noqa: S608 - OCUPADO es una constante, sin datos
        " WHERE e.dueno_id = %s ORDER BY e.id",
        (usuario_id,),
    )
    filas = await cursor.fetchall()
    activos = [(f[0], f[1], int(f[2]), int(f[3])) for f in filas if f[4] == "activo"]
    en_papelera = sum(int(f[2]) for f in filas if f[4] != "activo")
    return plan_de_reparto(activos, asignacion - en_papelera, nuevo)


async def vista_de_reparto(url: str, usuario_id: UUID, nuevo: int) -> Reparto | None:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT asignacion_bytes FROM usuario WHERE id = %s", (usuario_id,)
        )
        fila = await cursor.fetchone()
        assert fila is not None  # noqa: S101 - el usuario existe: acaba de hablar
        return await _plan(c, usuario_id, int(fila[0]), nuevo)


async def crear_espacio_con_reparto(url: str, usuario_id: UUID, nombre: str, tamano: int) -> UUID:
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        asignacion, maximo = await _bloquear_usuario(c, usuario_id)
        # Se bloquean sus espacios: nadie reserva cupo entre el plan y el cambio.
        cursor = await c.execute(
            "SELECT estado FROM espacio WHERE dueno_id = %s ORDER BY id FOR UPDATE", (usuario_id,)
        )
        if sum(fila[0] == "activo" for fila in await cursor.fetchall()) >= maximo:
            raise LimiteExcedido("espacios")
        plan = await _plan(c, usuario_id, asignacion, tamano)
        if plan is None:
            raise LimiteExcedido("asignacion")
        for (espacio_id, _, antes), (_, _, despues) in zip(plan.antes, plan.despues, strict=True):
            if despues != antes:
                await c.execute(
                    "UPDATE espacio SET tamano_bytes = %s WHERE id = %s", (despues, espacio_id)
                )
                await anotar_evento(
                    c, espacio_id, usuario_id, "redimensionar", espacio_id, "espacio"
                )
        return await _insertar_espacio(c, usuario_id, nombre, tamano)


async def redimensionar_espacio(url: str, usuario_id: UUID, espacio_id: UUID, tamano: int) -> None:
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        asignacion, _ = await _bloquear_usuario(c, usuario_id)
        cursor = await c.execute(
            "SELECT e.dueno_id, " + OCUPADO + " FROM espacio e WHERE e.id = %s FOR UPDATE",  # noqa: S608 - OCUPADO es una constante, sin datos
            (espacio_id,),
        )
        fila = await cursor.fetchone()
        if fila is None or fila[0] != usuario_id:
            raise LimiteExcedido("dueno")
        cursor = await c.execute(
            "SELECT coalesce(sum(tamano_bytes), 0) FROM espacio WHERE dueno_id = %s AND id <> %s",
            (usuario_id, espacio_id),
        )
        otros = await cursor.fetchone()
        assert otros is not None  # noqa: S101 - un SUM siempre devuelve fila
        if motivo := motivo_de_tamano(asignacion, int(otros[0]), int(fila[1]), tamano):
            raise LimiteExcedido(motivo)
        await c.execute("UPDATE espacio SET tamano_bytes = %s WHERE id = %s", (tamano, espacio_id))
        await anotar_evento(c, espacio_id, usuario_id, "redimensionar", espacio_id, "espacio")


async def borrar_espacio(
    url: str, usuario_id: UUID, espacio_id: UUID, escrito: str, ahora: datetime
) -> str | None:
    """Manda el espacio a la papelera; el motivo si no se puede (RQF-65)."""
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        fila = await (
            await c.execute(
                "SELECT e.nombre, e.dueno_id, (SELECT count(*) FROM espacio x"
                " WHERE x.dueno_id = %s AND x.estado = 'activo') FROM espacio e"
                " WHERE e.id = %s AND e.estado = 'activo' FOR UPDATE OF e",
                (usuario_id, espacio_id),
            )
        ).fetchone()
        if fila is None:
            return "dueno"
        motivo = motivo_de_borrado(fila[0], escrito, fila[1] == usuario_id, int(fila[2]))
        if motivo:
            return motivo
        await c.execute(
            "UPDATE espacio SET estado = 'en_papelera', borrar_en = %s WHERE id = %s",
            (ahora + timedelta(days=DIAS_DE_PAPELERA), espacio_id),
        )
        await c.execute(
            "UPDATE sesion SET espacio_activo = NULL WHERE espacio_activo = %s", (espacio_id,)
        )
        await anotar_evento(c, espacio_id, usuario_id, "borrar", espacio_id, "espacio")
    return None


async def recuperar_espacio(url: str, usuario_id: UUID, espacio_id: UUID, ahora: datetime) -> bool:
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        _, maximo = await _bloquear_usuario(c, usuario_id)
        fila = await (
            await c.execute(
                "SELECT dueno_id, estado, borrar_en FROM espacio WHERE id = %s FOR UPDATE",
                (espacio_id,),
            )
        ).fetchone()
        if fila is None or fila[0] != usuario_id or fila[1] != "en_papelera" or fila[2] <= ahora:
            return False
        activos = await (
            await c.execute(
                "SELECT count(*) FROM espacio WHERE dueno_id = %s AND estado = 'activo'",
                (usuario_id,),
            )
        ).fetchone()
        assert activos is not None  # noqa: S101 - un count siempre devuelve fila
        if int(activos[0]) >= maximo:
            raise LimiteExcedido("espacios")
        await c.execute(
            "UPDATE espacio SET estado = 'activo', borrar_en = NULL WHERE id = %s", (espacio_id,)
        )
        await anotar_evento(c, espacio_id, usuario_id, "recuperar", espacio_id, "espacio")
    return True


async def papelera_de(url: str, usuario_id: UUID) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT e.id, e.nombre, e.tipo, 'administrador', e.tamano_bytes, " + OCUPADO + ","  # noqa: S608 - OCUPADO es una constante, sin datos
            " (SELECT count(*) FROM membresia x WHERE x.espacio_id = e.id AND x.baja IS NULL),"
            " e.estado, e.borrar_en FROM espacio e"
            " WHERE e.dueno_id = %s AND e.estado = 'en_papelera' ORDER BY e.borrar_en",
            (usuario_id,),
        )
        return await cursor.fetchall()


async def vaciar_espacio(url: str, usuario_id: UUID, espacio_id: UUID, escrito: str) -> str | None:
    """Marca el espacio para que el mantenimiento lo deje sin archivos; el motivo si no se puede."""
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        fila = await (
            await c.execute(
                "SELECT nombre, dueno_id FROM espacio WHERE id = %s AND estado = 'activo'"
                " FOR UPDATE",
                (espacio_id,),
            )
        ).fetchone()
        if fila is None:
            return "dueno"
        motivo = motivo_de_vaciado(fila[0], escrito, fila[1] == usuario_id)
        if motivo:
            return motivo
        await c.execute("UPDATE espacio SET vaciar_pendiente = true WHERE id = %s", (espacio_id,))
        await anotar_evento(c, espacio_id, usuario_id, "vaciar", espacio_id, "espacio")
    return None


async def archivos_por_ajustar(url: str, espacio_id: UUID, copias: int) -> int:
    """Archivos con menos copias que las pedidas (si son 2) o con más (si es 1)."""
    comparacion = "< 2" if copias == 2 else "> 1"
    fila = await _una(
        url,
        "SELECT count(*) FROM archivo a WHERE a.espacio_id = %s"  # noqa: S608 - constante
        f" AND (SELECT count(*) FROM copia k WHERE k.archivo_id = a.id) {comparacion}"
        " AND EXISTS (SELECT 1 FROM copia k WHERE k.archivo_id = a.id)",
        (espacio_id,),
    )
    return int(fila[0]) if fila else 0


async def elegir_copias(url: str, espacio_id: UUID, usuario_id: UUID, copias: int) -> None:
    """Cambia las copias del espacio y encola una reposición o un retiro por archivo (RQF-61)."""
    contrario = "retirar" if copias == 2 else "reponer"
    accion = "reponer" if copias == 2 else "retirar"
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        fila = await (
            await c.execute(
                "SELECT tamano_bytes FROM espacio WHERE id = %s FOR UPDATE", (espacio_id,)
            )
        ).fetchone()
        if fila is None:
            return
        if copias == 2:
            falta = await (
                await c.execute(
                    "SELECT coalesce(sum(k.tamano), 0) FROM copia k WHERE k.espacio_id = %s"
                    " AND (SELECT count(*) FROM copia o WHERE o.archivo_id = k.archivo_id) = 1",
                    (espacio_id,),
                )
            ).fetchone()
            fisico = await (
                await c.execute(
                    "SELECT (SELECT coalesce(sum(tamano), 0) FROM copia WHERE espacio_id = %s)"
                    " + (SELECT coalesce(sum(reservado), 0) FROM tarea WHERE espacio_id = %s"
                    " AND estado NOT IN ('hecha', 'rechazada'))",
                    (espacio_id, espacio_id),
                )
            ).fetchone()
            if fisico and falta and int(fisico[0]) + int(falta[0]) > int(fila[0]):
                raise LimiteExcedido("ocupado")
        await c.execute("UPDATE espacio SET copias = %s WHERE id = %s", (copias, espacio_id))
        await c.execute(
            "DELETE FROM ajuste_copia WHERE espacio_id = %s AND accion = %s"
            " AND estado = 'pendiente'",
            (espacio_id, contrario),
        )
        comparacion = "< 2" if copias == 2 else "> 1"
        await c.execute(
            "INSERT INTO ajuste_copia (id, espacio_id, archivo_id, accion)"  # noqa: S608 - constante
            " SELECT gen_random_uuid(), a.espacio_id, a.id, %s FROM archivo a"
            f" WHERE a.espacio_id = %s AND (SELECT count(*) FROM copia k WHERE k.archivo_id = a.id)"
            f" {comparacion} AND EXISTS (SELECT 1 FROM copia k WHERE k.archivo_id = a.id)"
            " ON CONFLICT (archivo_id, accion) DO UPDATE SET estado = 'pendiente', intentos = 0,"
            " error = NULL, no_antes_de = now()",
            (accion, espacio_id),
        )
        await anotar_evento(c, espacio_id, usuario_id, f"copias_{copias}", espacio_id)


async def ajustes_pendientes(url: str, ahora: datetime) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT j.id, j.espacio_id, j.archivo_id, j.accion, j.intentos FROM ajuste_copia j"
            " JOIN espacio e ON e.id = j.espacio_id WHERE j.estado = 'pendiente'"
            " AND j.no_antes_de <= %s AND e.estado = 'activo' AND NOT EXISTS"
            " (SELECT 1 FROM archivo x WHERE x.id = j.archivo_id AND x.borrar_en IS NOT NULL)"
            " ORDER BY j.no_antes_de LIMIT 50",
            (ahora,),
        )
        return await cursor.fetchall()


async def cerrar_ajuste(url: str, ajuste_id: UUID) -> None:
    async with await psycopg.AsyncConnection.connect(url) as c:
        await c.execute("UPDATE ajuste_copia SET estado = 'hecha' WHERE id = %s", (ajuste_id,))


async def fallar_ajuste(url: str, ajuste_id: UUID, error: str, no_antes_de: datetime) -> None:
    async with await psycopg.AsyncConnection.connect(url) as c:
        await c.execute(
            "UPDATE ajuste_copia SET intentos = intentos + 1, error = %s, no_antes_de = %s"
            " WHERE id = %s",
            (error, no_antes_de, ajuste_id),
        )


async def ajuste_vigente(url: str, ajuste_id: UUID) -> bool:
    fila = await _una(
        url, "SELECT 1 FROM ajuste_copia WHERE id = %s AND estado = 'pendiente'", (ajuste_id,)
    )
    return fila is not None


async def cabe_reponer(url: str, espacio_id: UUID, archivo_id: UUID) -> bool:
    """Lo guardado, lo reservado y la copia que falta no pasan del tamaño del espacio."""
    fila = await _una(
        url,
        "SELECT e.tamano_bytes >= (SELECT coalesce(sum(tamano), 0) FROM copia"
        " WHERE espacio_id = e.id) + (SELECT coalesce(sum(reservado), 0) FROM tarea"
        " WHERE espacio_id = e.id AND estado NOT IN ('hecha', 'rechazada'))"
        " + (SELECT coalesce(max(tamano), 0) FROM copia WHERE archivo_id = %s)"
        " FROM espacio e WHERE e.id = %s",
        (archivo_id, espacio_id),
    )
    return bool(fila and fila[0])


async def quitar_copia(url: str, espacio_id: UUID, archivo_id: UUID, cuenta: str) -> None:
    """Quita la fila de la copia y devuelve su tamaño a la cuenta (el objeto ya se borró)."""
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        fila = await (
            await c.execute(
                "DELETE FROM copia WHERE espacio_id = %s AND archivo_id = %s AND cuenta = %s"
                " RETURNING tamano",
                (espacio_id, archivo_id, cuenta),
            )
        ).fetchone()
        if fila:
            await c.execute(
                "UPDATE uso_de_cuenta SET usado = greatest(usado - %s, 0) WHERE cuenta = %s",
                (fila[0], cuenta),
            )


async def introduccion_vista(url: str, usuario_id: UUID) -> bool:
    fila = await _una(url, "SELECT introduccion_vista FROM usuario WHERE id = %s", (usuario_id,))
    return bool(fila and fila[0])


async def marcar_introduccion(url: str, usuario_id: UUID) -> None:
    async with await psycopg.AsyncConnection.connect(url) as c:
        await c.execute("UPDATE usuario SET introduccion_vista = true WHERE id = %s", (usuario_id,))


async def dueno_de(url: str, espacio_id: UUID) -> tuple[str, str] | None:
    fila = await _una(
        url,
        "SELECT u.canal, u.id_en_canal FROM espacio e JOIN usuario u ON u.id = e.dueno_id"
        " WHERE e.id = %s",
        (espacio_id,),
    )
    return (str(fila[0]), str(fila[1])) if fila else None


async def espacios_vencidos(url: str, ahora: datetime) -> list[tuple[Any, ...]]:
    """Lo que ya se puede depurar: papeleras vencidas y espacios que piden vaciarse."""
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT id, true, borrar_en FROM espacio WHERE estado = 'en_papelera'"
            " AND borrar_en <= %s UNION ALL SELECT id, false, 'epoch'::timestamptz FROM espacio"
            " WHERE estado = 'activo' AND vaciar_pendiente",
            (ahora,),
        )
        return await cursor.fetchall()


async def objetos_del_espacio(url: str, espacio_id: UUID) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT DISTINCT cuenta, objeto FROM copia WHERE espacio_id = %s ORDER BY 1, 2",
            (espacio_id,),
        )
        return await cursor.fetchall()


BORRAR = sql.SQL("DELETE FROM {} WHERE espacio_id = %s")
CONTENIDO = (
    "sugerencia",
    "resultado",
    "significado",
    "ajuste_copia",
    "tarea",
    "tanda",
    "recepcion",
    "contexto",
    "pregunta",
    "relacion",
    "afirmacion",
    "mensaje_ligado",
    "aclaracion",
    "version",
    "elemento",
    "entidad",
    "dimension",
    "copia",
    "archivo",
)
RESTO = ("evento", "invitacion", "acceso_ia", "membresia")


async def borrar_filas_del_espacio(
    url: str, espacio_id: UUID, entero: bool, objetos: set[tuple[str, str]]
) -> bool:
    """Falso, sin tocar nada, si el espacio cambió desde que se listaron sus objetos."""
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        existe = await (
            await c.execute("SELECT 1 FROM espacio WHERE id = %s FOR UPDATE", (espacio_id,))
        ).fetchone()
        if existe is None:
            return True
        guardando = await (
            await c.execute(
                "SELECT 1 FROM tarea WHERE espacio_id = %s AND estado = 'en_curso' LIMIT 1",
                (espacio_id,),
            )
        ).fetchone()
        actuales = {
            (str(f[0]), str(f[1]))
            for f in await (
                await c.execute(
                    "SELECT cuenta, objeto FROM copia WHERE espacio_id = %s", (espacio_id,)
                )
            ).fetchall()
        }
        if guardando is not None or not actuales <= objetos:
            return False
        await c.execute(
            "UPDATE uso_de_cuenta u SET usado = greatest(u.usado - d.total, 0) FROM"
            " (SELECT cuenta, sum(tamano) AS total FROM copia WHERE espacio_id = %s"
            " GROUP BY cuenta) d WHERE u.cuenta = d.cuenta",
            (espacio_id,),
        )
        for tabla in CONTENIDO:
            await c.execute(BORRAR.format(sql.Identifier(tabla)), (espacio_id,))
        if not entero:
            await c.execute(
                "UPDATE espacio SET vaciar_pendiente = false WHERE id = %s", (espacio_id,)
            )
            return True
        # Los eventos son de solo inserción salvo en la depuración de un espacio entero (AC-15).
        await c.execute("SET LOCAL rag.depuracion = 'on'")
        for tabla in RESTO:
            await c.execute(BORRAR.format(sql.Identifier(tabla)), (espacio_id,))
        await c.execute(
            "UPDATE sesion SET espacio_activo = NULL WHERE espacio_activo = %s", (espacio_id,)
        )
        await c.execute("DELETE FROM espacio WHERE id = %s", (espacio_id,))
    return True


async def originales_por_depurar(url: str) -> list[tuple[Any, ...]]:
    """Cada original pedido con sus copias, de todo espacio (AC-15)."""
    return await _todas(
        url,
        "SELECT a.espacio_id, a.id, coalesce(array_agg(ARRAY[c.cuenta, c.objeto])"
        " FILTER (WHERE c.cuenta IS NOT NULL), '{}') FROM archivo a"
        " LEFT JOIN copia c ON c.archivo_id = a.id WHERE a.depurar_pedido IS NOT NULL"
        " GROUP BY a.id ORDER BY a.depurar_pedido",
    )


async def cerrar_depuracion(
    url: str, espacio_id: UUID, archivo_id: UUID, objetos: set[tuple[str, str]]
) -> bool:
    """Quita las copias ya borradas y deja rastro; falso si algo cambió desde que se listaron."""
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        fila = await (
            await c.execute(
                "SELECT depurar_pedido_por, huella, tamano FROM archivo WHERE id = %s"
                " AND espacio_id = %s AND depurar_pedido IS NOT NULL FOR UPDATE",
                (archivo_id, espacio_id),
            )
        ).fetchone()
        cursor = await c.execute(
            "SELECT cuenta, objeto FROM copia WHERE archivo_id = %s", (archivo_id,)
        )
        actuales = {(str(f[0]), str(f[1])) for f in await cursor.fetchall()}
        if fila is None or not actuales <= objetos:
            return False
        await c.execute(
            "UPDATE uso_de_cuenta u SET usado = greatest(u.usado - d.total, 0) FROM"
            " (SELECT cuenta, sum(tamano) AS total FROM copia WHERE archivo_id = %s"
            " GROUP BY cuenta) d WHERE u.cuenta = d.cuenta",
            (archivo_id,),
        )
        for tabla in ("copia", "ajuste_copia"):
            await c.execute(
                sql.SQL("DELETE FROM {} WHERE archivo_id = %s").format(sql.Identifier(tabla)),
                (archivo_id,),
            )
        await c.execute(
            "UPDATE archivo SET depurado_en = now(), depurar_pedido = NULL WHERE id = %s",
            (archivo_id,),
        )
        await c.execute(
            "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo,"
            " objetivo_id, antes, operacion)"
            " SELECT %s, %s, now(), %s, 'depurar', 'archivo', %s, jsonb_build_object("
            "'huella', %s::text, 'bytes', %s::bigint, 'nombre', (SELECT adjunto ->> 'nombre'"
            " FROM tarea WHERE archivo_id = %s LIMIT 1)), %s",
            (
                uuid7(), espacio_id, f"usuario:{fila[0]}", archivo_id, fila[1], fila[2],
                archivo_id, f"depurar:{uuid7()}",
            ),
        )  # fmt: skip
    return True


async def copias_por_verificar(url: str, antes: datetime) -> list[tuple[Any, ...]]:
    """Las que más llevan sin mirarse; por vez, la sexagésima parte (todas en dos meses)."""
    return await _todas(
        url,
        "SELECT espacio_id, archivo_id, cuenta, objeto, huella_cifrada, tamano FROM copia"
        " WHERE verificada_en < %s ORDER BY verificada_en"
        " LIMIT greatest((SELECT count(*) / 60 + 1 FROM copia), 1)",
        (antes,),
    )


async def marcar_verificada(url: str, archivo_id: UUID, cuenta: str, cuando: datetime) -> None:
    await _una(
        url,
        "UPDATE copia SET verificada_en = %s WHERE archivo_id = %s AND cuenta = %s",
        (cuando, archivo_id, cuenta),
    )


async def proxima_depuracion(url: str) -> datetime | None:
    fila = await _una(
        url,
        "SELECT min(cuando) FROM (SELECT borrar_en AS cuando FROM espacio"
        " WHERE estado = 'en_papelera' UNION ALL SELECT 'epoch'::timestamptz FROM espacio"
        " WHERE estado = 'activo' AND vaciar_pendiente"
        " UNION ALL SELECT no_antes_de FROM ajuste_copia WHERE estado = 'pendiente'"
        " UNION ALL SELECT depurar_pedido FROM archivo WHERE depurar_pedido IS NOT NULL"
        " UNION ALL SELECT borrar_en FROM archivo WHERE borrar_en IS NOT NULL) x",
        (),
    )
    return fila[0] if fila else None


async def activar_espacio(url: str, usuario_id: UUID, espacio_id: UUID) -> str | None:
    """El rol de la persona en ese espacio, o None si no es miembro; lo deja como activo."""
    fila = await _una(
        url,
        "WITH miembro AS (SELECT m.rol FROM membresia m JOIN usuario u ON u.id = m.usuario_id"  # noqa: S608 - DUENO y ACCESO son constantes, sin datos
        " JOIN espacio e ON e.id = m.espacio_id"
        + DUENO
        + " WHERE m.usuario_id = %s AND m.espacio_id = %s AND m.baja IS NULL"
        + ACCESO
        + " AND u.estado = 'activo'),"
        " activo AS (INSERT INTO sesion (usuario_id, espacio_activo)"
        " SELECT %s, %s WHERE EXISTS (SELECT 1 FROM miembro)"
        " ON CONFLICT (usuario_id) DO UPDATE SET espacio_activo = EXCLUDED.espacio_activo"
        " RETURNING 1) SELECT rol FROM miembro",
        (usuario_id, espacio_id, usuario_id, espacio_id),
    )
    return str(fila[0]) if fila else None


async def anotar_pendiente(url: str, usuario_id: UUID, pendiente: str | None) -> None:
    await _una(
        url,
        "INSERT INTO sesion (usuario_id, pendiente) VALUES (%s, %s)"
        " ON CONFLICT (usuario_id) DO UPDATE SET pendiente = EXCLUDED.pendiente",
        (usuario_id, pendiente),
    )


async def teclear_codigo(
    url: str, usuario_id: UUID, tecla: str, prefijo: str, largo: int
) -> str | None:
    """Una sola sentencia: dos toques a la vez no pasan del largo. `b` borra el último."""
    corte = len(prefijo) + 2  # donde empiezan los dígitos tras «codigo:»
    fila = await _una(
        url,
        "UPDATE sesion SET pendiente = %s || ':' || CASE WHEN %s = 'b'"
        " THEN left(substr(pendiente, %s), -1) ELSE substr(pendiente, %s) || %s END"
        " WHERE usuario_id = %s AND (pendiente = %s OR starts_with(pendiente, %s || ':'))"
        " AND (%s = 'b' OR length(substr(pendiente, %s)) < %s)"
        " RETURNING substr(pendiente, %s)",
        (
            prefijo,
            tecla,
            corte,
            corte,
            tecla,
            usuario_id,
            prefijo,
            prefijo,
            tecla,
            corte,
            largo,
            corte,
        ),
    )
    return fila[0] if fila else None


async def leer_pendiente(url: str, usuario_id: UUID) -> str | None:
    fila = await _una(url, "SELECT pendiente FROM sesion WHERE usuario_id = %s", (usuario_id,))
    return fila[0] if fila else None


async def etiqueta_de(url: str, usuario_id: UUID, espacio_id: UUID) -> str:
    """«📂 Nombre\n» si el usuario tiene más de un espacio activo; si no, vacío."""
    fila = await _una(
        url,
        "SELECT e.nombre, (SELECT count(*) FROM membresia m"
        " WHERE m.usuario_id = %s AND m.baja IS NULL) FROM espacio e WHERE e.id = %s",
        (usuario_id, espacio_id),
    )
    return f"📂 {fila[0]}\n" if fila and fila[1] > 1 else ""


# --- Segundo factor y sesiones de la administración (tablas del sistema, sin grants a rag_app).


async def usuario_de(url: str, canal: str, remitente: str) -> UUID | None:
    fila = await _una(
        url, "SELECT id FROM usuario WHERE canal = %s AND id_en_canal = %s", (canal, remitente)
    )
    return fila[0] if fila else None


async def leer_factor(url: str, usuario_id: UUID) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "SELECT secreto, ultimo_paso, respaldo, bloqueado_hasta FROM segundo_factor"
        " WHERE usuario_id = %s",
        (usuario_id,),
    )


async def guardar_factor(url: str, usuario_id: UUID, sellado: bytes, respaldo: list[str]) -> None:
    await _una(
        url,
        "INSERT INTO segundo_factor (usuario_id, secreto, respaldo) VALUES (%s, %s, %s)"
        " ON CONFLICT (usuario_id) DO UPDATE SET secreto = EXCLUDED.secreto,"
        " respaldo = EXCLUDED.respaldo, ultimo_paso = 0, fallos = 0, bloqueado_hasta = NULL",
        (usuario_id, sellado, respaldo),
    )


async def aceptar_paso(url: str, usuario_id: UUID, paso: int, ahora: datetime) -> bool:
    """Atómico: de dos intentos con el mismo paso, solo uno entra."""
    fila = await _una(
        url,
        "UPDATE segundo_factor SET ultimo_paso = %s, fallos = 0, bloqueado_hasta = NULL"
        " WHERE usuario_id = %s AND ultimo_paso < %s"
        " AND (bloqueado_hasta IS NULL OR bloqueado_hasta <= %s) RETURNING 1",
        (paso, usuario_id, paso, ahora),
    )
    return fila is not None


async def gastar_respaldo(url: str, usuario_id: UUID, huella: str, ahora: datetime) -> bool:
    fila = await _una(
        url,
        "UPDATE segundo_factor SET respaldo = array_remove(respaldo, %s), fallos = 0,"
        " bloqueado_hasta = NULL WHERE usuario_id = %s AND %s = ANY(respaldo)"
        " AND (bloqueado_hasta IS NULL OR bloqueado_hasta <= %s) RETURNING 1",
        (huella, usuario_id, huella, ahora),
    )
    return fila is not None


async def fallar_factor(url: str, usuario_id: UUID, ahora: datetime) -> bool:
    """Cuenta el fallo; al quinto bloquea 24 horas y vuelve a contar desde cero."""
    fila = await _una(
        url,
        "UPDATE segundo_factor SET"
        " bloqueado_hasta = CASE WHEN fallos >= 4 THEN %s::timestamptz + interval '24 hours'"
        " ELSE bloqueado_hasta END,"
        " fallos = CASE WHEN fallos >= 4 THEN 0 ELSE fallos + 1 END"
        " WHERE usuario_id = %s AND (bloqueado_hasta IS NULL OR bloqueado_hasta <= %s)"
        " RETURNING fallos = 0",
        (ahora, usuario_id, ahora),
    )
    return bool(fila and fila[0])


async def leer_modo(url: str, usuario_id: UUID) -> tuple[str, datetime | None]:
    fila = await _una(
        url, "SELECT modo, control_hasta FROM sesion WHERE usuario_id = %s", (usuario_id,)
    )
    return (str(fila[0]), fila[1]) if fila else ("mi_espacio", None)


async def entrar_control(url: str, usuario_id: UUID, hasta: datetime) -> None:
    await _una(
        url,
        "INSERT INTO sesion (usuario_id, modo, control_hasta) VALUES (%s, 'control', %s)"
        " ON CONFLICT (usuario_id) DO UPDATE SET modo = 'control',"
        " control_hasta = EXCLUDED.control_hasta, pendiente = NULL",
        (usuario_id, hasta),
    )


async def tocar_control(url: str, usuario_id: UUID, ahora: datetime, hasta: datetime) -> bool:
    """Renueva la sesión vigente; si venció, la cierra y devuelve falso."""
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "UPDATE sesion SET control_hasta = %s WHERE usuario_id = %s AND modo = 'control'"
            " AND control_hasta > %s",
            (hasta, usuario_id, ahora),
        )
        if cursor.rowcount:
            return True
        await c.execute(
            "UPDATE sesion SET modo = 'mi_espacio', control_hasta = NULL WHERE usuario_id = %s",
            (usuario_id,),
        )
        return False


async def salir_de_control(url: str, usuario_id: UUID) -> None:
    await _una(
        url,
        "UPDATE sesion SET modo = 'mi_espacio', control_hasta = NULL WHERE usuario_id = %s",
        (usuario_id,),
    )


# --- Administración del sistema: solo cifras de los demás (RNF-45).

LIMITES = ("asignacion_bytes", "max_espacios", "max_personas", "tamano_max", "permite_2_copias")


async def usuarios_resumen(url: str) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        usuarios = await (
            await c.execute(
                "SELECT u.id, coalesce(u.nombre, ''), u.estado, u.asignacion_bytes,"
                " u.max_espacios, u.max_personas, u.tamano_max, u.permite_2_copias"
                " FROM usuario u ORDER BY u.creado_en"
            )
        ).fetchall()
        espacios = await (
            await c.execute(
                "SELECT e.dueno_id, e.nombre, e.tipo, e.tamano_bytes, " + OCUPADO + ","  # noqa: S608
                " (SELECT count(*) FROM membresia m WHERE m.espacio_id = e.id AND m.baja IS NULL),"
                " e.id, e.parte_ia"
                " FROM espacio e WHERE e.dueno_id IS NOT NULL ORDER BY e.creado_en"
            )
        ).fetchall()
    return usuarios, espacios


async def fijar_parte_ia(url: str, espacio_id: UUID, parte: int | None, por: UUID) -> None:
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        cursor = await c.execute(
            "UPDATE espacio SET parte_ia = %s WHERE id = %s", (parte, espacio_id)
        )
        if cursor.rowcount:
            await c.execute(
                "INSERT INTO evento (id, espacio_id, fecha, actor, accion, objetivo_tipo,"
                " objetivo_id, operacion) VALUES (%s, %s, now(), %s, 'parte_ia', 'espacio',"
                " %s, %s)",
                (uuid7(), espacio_id, f"usuario:{por}", espacio_id, uuid7()),
            )


async def ia_frenada(url: str, espacio_id: UUID) -> bool:
    fila = await _una(url, "SELECT rag_ia_frenada(%s)", (espacio_id,))
    return bool(fila and fila[0])


async def fijar_limites(url: str, usuario_id: UUID, por: UUID, cambios: dict[str, Any]) -> None:
    """Solo columnas de la lista fija; los valores van como parámetros."""
    columnas = [nombre for nombre in LIMITES if nombre in cambios]
    if not columnas:
        return
    asignaciones = ", ".join(f"{nombre} = %s" for nombre in columnas)
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        cursor = await c.execute(
            f"UPDATE usuario SET {asignaciones} WHERE id = %s",  # noqa: S608
            (*[cambios[nombre] for nombre in columnas], usuario_id),
        )
        if not cursor.rowcount:
            return
        # El evento queda en el primer espacio del usuario: él puede ver que cambió.
        fila = await (
            await c.execute(
                "SELECT id FROM espacio WHERE dueno_id = %s ORDER BY creado_en LIMIT 1",
                (usuario_id,),
            )
        ).fetchone()
        if fila is not None:
            await anotar_evento(c, fila[0], por, "limites", usuario_id)


ACCION_DE_ESTADO = {"suspendido": "suspender", "activo": "reactivar", "revocado": "revocar"}


async def cambiar_estado_usuario(url: str, usuario_id: UUID, estado: str, por: UUID) -> bool:
    """Cambia el estado si la transición vale y corta su sesión de inmediato (RQF-63)."""
    if usuario_id == por:
        return False
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        fila = await (
            await c.execute("SELECT estado FROM usuario WHERE id = %s FOR UPDATE", (usuario_id,))
        ).fetchone()
        if fila is None or not transicion_valida(str(fila[0]), estado):
            return False
        await c.execute("UPDATE usuario SET estado = %s WHERE id = %s", (estado, usuario_id))
        await c.execute(
            "UPDATE sesion SET modo = 'mi_espacio', control_hasta = NULL, pendiente = NULL,"
            " espacio_activo = NULL WHERE usuario_id = %s",
            (usuario_id,),
        )
        primero = await (
            await c.execute(
                "SELECT id FROM espacio WHERE dueno_id = %s ORDER BY creado_en LIMIT 1",
                (usuario_id,),
            )
        ).fetchone()
        if primero is not None:
            await anotar_evento(c, primero[0], por, ACCION_DE_ESTADO[estado], usuario_id)
    return True


async def uso_de_nube(url: str) -> tuple[int, int]:
    fila = await _una(
        url,
        "SELECT (SELECT coalesce(sum(asignacion_bytes), 0) FROM usuario WHERE estado = 'activo'),"
        " (SELECT coalesce(sum(tamano), 0) FROM copia)",
        (),
    )
    assert fila is not None  # noqa: S101 - un SUM siempre devuelve fila
    return int(fila[0]), int(fila[1])


async def invitar_persona(url: str, huella: str, emitida_por: UUID, vence: datetime) -> None:
    await _una(
        url,
        "INSERT INTO invitacion_persona (huella, emitida_por, vence) VALUES (%s, %s, %s)",
        (huella, emitida_por, vence),
    )


async def gastar_invitacion_persona(url: str, huella: str, ahora: datetime) -> bool:
    fila = await _una(
        url,
        "UPDATE invitacion_persona SET usada = true WHERE huella = %s AND NOT usada"
        " AND vence > %s RETURNING 1",
        (huella, ahora),
    )
    return fila is not None


# Borrar un archivo (ADR-042). Todo aquí: la aplicación ya no ve lo borrado y no podría devolverlo.
_ENVIADO_POR = (
    "EXISTS (SELECT 1 FROM tarea t JOIN recepcion r ON r.id = t.recepcion_id"
    " WHERE t.archivo_id = a.id AND r.usuario_id = %(quien)s)"
)
_SUYO = " AND a.espacio_id = %(espacio)s AND (%(todos)s OR " + _ENVIADO_POR + ")"
_SUS_ELEMENTOS = (
    "UPDATE elemento SET borrar_en = %s WHERE espacio_id = %s"
    " AND id IN (SELECT elemento_id FROM version WHERE archivo_id = %s)"
)


# Qué datos valen sin contar lo borrado. Se recalcula entero, así el orden de borrar o recuperar no
# importa: lo que reemplazó o contradijo un dato deja de pesar mientras su archivo esté borrado.
_REVISAR_VIGENCIA = """
WITH RECURSIVE datos AS (
  SELECT a.id, coalesce(a.antes_de_borrar, a.vigencia) AS original, a.frente_a,
         e.borrar_en IS NOT NULL AS oculta
  FROM afirmacion a JOIN elemento e ON e.id = a.elemento_id WHERE a.espacio_id = %s
), cadena (id, sigue) AS (
  SELECT id, frente_a FROM datos WHERE frente_a IS NOT NULL
  UNION
  SELECT c.id, d.frente_a FROM cadena c JOIN datos d ON d.id = c.sigue AND d.oculta
), con_rival AS (
  SELECT c.id FROM cadena c JOIN datos d ON d.id = c.sigue AND NOT d.oculta
), efectiva AS (
  SELECT d.id, d.original, CASE
    WHEN d.oculta OR d.original NOT IN ('sustituida', 'en_contradiccion') THEN d.original
    WHEN d.frente_a IS NOT NULL THEN
      CASE WHEN d.id IN (SELECT id FROM con_rival) THEN d.original ELSE 'vigente' END
    WHEN d.original = 'en_contradiccion'
      AND NOT EXISTS (SELECT 1 FROM datos o WHERE o.frente_a = d.id AND NOT o.oculta)
      THEN 'vigente'
    ELSE d.original END AS nueva
  FROM datos d
)
UPDATE afirmacion a SET vigencia = f.nueva,
  antes_de_borrar = CASE WHEN f.nueva = f.original THEN NULL ELSE f.original END
FROM efectiva f
WHERE a.id = f.id
  AND (a.vigencia <> f.nueva OR (f.nueva = f.original AND a.antes_de_borrar IS NOT NULL))
"""


async def _marcar(
    url: str,
    persona: Persona,
    archivo_id: UUID,
    purgar_en: datetime | None,
    de_todos: bool,
) -> bool:
    accion = "borrar_archivo" if purgar_en else "restaurar_archivo"
    estaba = "a.borrar_en IS NULL" if purgar_en else "a.borrar_en IS NOT NULL"
    datos = {
        "cuando": purgar_en,
        "archivo": archivo_id,
        "espacio": persona.espacio_id,
        "quien": persona.usuario_id,
        "todos": de_todos,
    }
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        cursor = await c.execute(
            "UPDATE archivo a SET borrar_en = %(cuando)s WHERE a.id = %(archivo)s"  # noqa: S608
            " AND " + estaba + _SUYO + " RETURNING a.id",
            datos,
        )
        if not await cursor.fetchone():
            return False
        await c.execute(_SUS_ELEMENTOS, (purgar_en, persona.espacio_id, archivo_id))
        await c.execute(_REVISAR_VIGENCIA, (persona.espacio_id,))
        await anotar_evento(
            c, persona.espacio_id, persona.usuario_id, accion, archivo_id, "archivo"
        )
    return True


async def borrar_archivo(
    url: str, persona: Persona, archivo_id: UUID, purgar_en: datetime, de_todos: bool
) -> bool:
    return await _marcar(url, persona, archivo_id, purgar_en, de_todos)


async def restaurar_archivo(url: str, persona: Persona, archivo_id: UUID, de_todos: bool) -> bool:
    return await _marcar(url, persona, archivo_id, None, de_todos)


async def rescatar_por_huella(url: str, espacio_id: UUID, huella: str) -> None:
    """Volver a enviar lo borrado lo saca de la papelera: quien lo manda lo quiere."""
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        cursor = await c.execute(
            "UPDATE archivo SET borrar_en = NULL WHERE espacio_id = %s AND huella = %s"
            " AND borrar_en IS NOT NULL RETURNING id",
            (espacio_id, huella),
        )
        if fila := await cursor.fetchone():
            await c.execute(_SUS_ELEMENTOS, (None, espacio_id, fila[0]))
            await c.execute(_REVISAR_VIGENCIA, (espacio_id,))


async def archivos_en_papelera(
    url: str, persona: Persona, de_todos: bool
) -> list[tuple[UUID, str, datetime]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT a.id, coalesce((SELECT t.adjunto ->> 'nombre' FROM tarea t"  # noqa: S608
            " WHERE t.archivo_id = a.id ORDER BY t.id LIMIT 1), 'archivo'), a.borrar_en"
            " FROM archivo a WHERE a.borrar_en IS NOT NULL" + _SUYO + " ORDER BY a.borrar_en",
            {"espacio": persona.espacio_id, "quien": persona.usuario_id, "todos": de_todos},
        )
        return await cursor.fetchall()


async def archivos_vencidos(url: str, ahora: datetime) -> list[tuple[Any, ...]]:
    async with await psycopg.AsyncConnection.connect(url) as c:
        cursor = await c.execute(
            "SELECT a.espacio_id, a.id, coalesce(json_agg(json_build_array(k.cuenta, k.objeto))"
            " FILTER (WHERE k.cuenta IS NOT NULL), '[]') FROM archivo a"
            " LEFT JOIN copia k ON k.archivo_id = a.id WHERE a.borrar_en <= %s"
            " GROUP BY a.espacio_id, a.id",
            (ahora,),
        )
        return [(f[0], f[1], tuple((c_, o) for c_, o in f[2])) for f in await cursor.fetchall()]


async def purgar_archivo(url: str, espacio_id: UUID, archivo_id: UUID) -> None:
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        vencido = await c.execute(
            "SELECT 1 FROM archivo WHERE id = %s AND espacio_id = %s AND borrar_en IS NOT NULL"
            " FOR UPDATE",
            (archivo_id, espacio_id),
        )
        if not await vencido.fetchone():
            return  # lo recuperaron entretanto
        # El texto que acompañaba el envío, si no queda ningún otro archivo suyo.
        await c.execute(
            "UPDATE recepcion r SET texto = '' WHERE r.id IN (SELECT recepcion_id FROM tarea"
            " WHERE archivo_id = %(a)s) AND NOT EXISTS (SELECT 1 FROM tarea t"
            " WHERE t.recepcion_id = r.id AND t.archivo_id IS DISTINCT FROM %(a)s)",
            {"a": archivo_id},
        )
        cursor = await c.execute(
            "SELECT elemento_id FROM version WHERE archivo_id = %s", (archivo_id,)
        )
        elementos = [f[0] for f in await cursor.fetchall()]
        # Lo que apuntaba a un dato que se va queda apuntando a lo que ese apuntaba.
        await c.execute(
            "UPDATE afirmacion a SET frente_a = h.frente_a,"
            " antes_de_borrar = CASE WHEN h.frente_a IS NULL THEN NULL ELSE a.antes_de_borrar END"
            " FROM afirmacion h WHERE a.frente_a = h.id AND h.elemento_id = ANY (%s)",
            (elementos,),
        )
        for sentencia in (
            "DELETE FROM pregunta WHERE elementos && %s::uuid[]",
            "DELETE FROM relacion WHERE origen_id = ANY (%s)",
            "DELETE FROM relacion WHERE destino_id = ANY (%s)",
            "DELETE FROM elemento WHERE id = ANY (%s)",
        ):
            await c.execute(sentencia, (elementos,))
        cursor = await c.execute(
            "DELETE FROM copia WHERE archivo_id = %s RETURNING cuenta, tamano", (archivo_id,)
        )
        for cuenta, tamano in await cursor.fetchall():
            await c.execute(
                "UPDATE uso_de_cuenta SET usado = greatest(usado - %s, 0) WHERE cuenta = %s",
                (tamano, cuenta),
            )
        for tabla in ("tarea", "ajuste_copia", "version"):
            await c.execute(
                sql.SQL("DELETE FROM {} WHERE archivo_id = %s").format(sql.Identifier(tabla)),
                (archivo_id,),
            )
        await c.execute("DELETE FROM archivo WHERE id = %s", (archivo_id,))


# Temas (ADR-043). Aquí porque unir también mueve lo de archivos que están en la papelera, que la
# aplicación no ve. Cada sentencia va acotada a su espacio.
_RECORDAR = (
    "UPDATE entidad SET alias = array_append(alias, %(nombre)s),"
    " llano_alias = llano_alias || ' | ' || %(llano)s"
    " WHERE id = %(tema)s AND espacio_id = %(espacio)s AND NOT %(nombre)s = ANY (alias)"
)


async def tema_llamado(
    url: str, espacio_id: UUID, tema: UUID, llano: str
) -> tuple[UUID, str] | None:
    fila = await _una(
        url,
        "SELECT id, nombre FROM entidad WHERE espacio_id = %s AND id <> %s AND llano = %s LIMIT 1",
        (espacio_id, tema, llano),
    )
    return (fila[0], str(fila[1])) if fila else None


async def renombrar_tema(url: str, persona: Persona, tema: UUID, nombre: str, llano: str) -> bool:
    espacio = persona.espacio_id
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        antes = await (
            await c.execute(
                "SELECT nombre, llano FROM entidad WHERE id = %s AND espacio_id = %s FOR UPDATE",
                (tema, espacio),
            )
        ).fetchone()
        if antes is None:
            return False
        await c.execute(
            "UPDATE entidad SET nombre = %s, llano = %s WHERE id = %s", (nombre, llano, tema)
        )
        # Lo que llegue con el nombre de antes sigue cayendo aquí.
        datos = {"tema": tema, "espacio": espacio, "nombre": antes[0], "llano": antes[1]}
        await c.execute(_RECORDAR, datos)
        await anotar_evento(c, espacio, persona.usuario_id, "renombrar_tema", tema, "entidad")
    return True


async def unir_temas(url: str, persona: Persona, tema: UUID, destino: UUID) -> bool:
    datos = {"tema": tema, "destino": destino, "espacio": persona.espacio_id}
    async with await psycopg.AsyncConnection.connect(url) as c, c.transaction():
        cursor = await c.execute(
            "SELECT id, nombre, llano, alias FROM entidad WHERE espacio_id = %(espacio)s"
            " AND id IN (%(tema)s, %(destino)s) ORDER BY id FOR UPDATE",
            datos,
        )
        hallados = {f[0]: (f[1], f[2], f[3]) for f in await cursor.fetchall()}
        if tema == destino or len(hallados) != 2:
            return False
        nombre, llano, alias = hallados[tema]
        for sentencia in (
            # Lo que solo estaba quitado en el destino vuelve si en el otro seguía puesto.
            "UPDATE relacion t SET estado = s.estado, autor = s.autor FROM relacion s"
            " WHERE t.espacio_id = %(espacio)s AND s.espacio_id = t.espacio_id"
            " AND t.destino_id = %(destino)s AND s.destino_id = %(tema)s"
            " AND t.origen_id = s.origen_id AND t.tipo = s.tipo"
            " AND t.estado = 'rechazada' AND s.estado <> 'rechazada'",
            "DELETE FROM relacion s WHERE s.espacio_id = %(espacio)s AND s.destino_id = %(tema)s"
            " AND EXISTS (SELECT 1 FROM relacion t WHERE t.espacio_id = s.espacio_id"
            " AND t.destino_id = %(destino)s AND t.origen_id = s.origen_id AND t.tipo = s.tipo)",
            "UPDATE relacion SET destino_id = %(destino)s"
            " WHERE espacio_id = %(espacio)s AND destino_id = %(tema)s",
            "UPDATE pregunta SET estado = 'descartada' WHERE espacio_id = %(espacio)s"
            " AND estado = 'abierta' AND objetivo = %(tema)s",
            "DELETE FROM entidad WHERE espacio_id = %(espacio)s AND id = %(tema)s",
        ):
            await c.execute(sentencia, datos)
        for otro in (nombre, *alias):
            await c.execute(
                _RECORDAR,
                {
                    "tema": destino,
                    "espacio": persona.espacio_id,
                    "nombre": otro,
                    "llano": llano if otro == nombre else otro.lower(),
                },
            )
        await anotar_evento(
            c, persona.espacio_id, persona.usuario_id, "unir_temas", destino, "entidad"
        )
    return True


# Propuestas de un chat de IA: se contestan desde el bot, que puede estar en otro espacio.
async def cerrar_sugerencia(
    url: str, usuario_id: UUID, sugerencia_id: UUID, estado: str
) -> tuple[Any, ...] | None:
    return await _una(
        url,
        "UPDATE sugerencia SET estado = %s WHERE id = %s AND usuario_id = %s"
        " AND estado = 'pendiente' AND creada > now() - interval '7 days'"
        " RETURNING id, espacio_id, usuario_id, tipo, objetivo, valor",
        (estado, sugerencia_id, usuario_id),
    )


async def conversacion_de(url: str, usuario_id: UUID) -> str | None:
    fila = await _una(url, "SELECT id_en_canal FROM usuario WHERE id = %s", (usuario_id,))
    return str(fila[0]) if fila and fila[0] else None


async def al_conectar_nube(url: str, copias: int) -> None:
    """Lo que esperaba una nube: se reintenta ya y se completan las segundas copias (ADR-052)."""
    async with await psycopg.AsyncConnection.connect(url) as c:
        await c.execute("UPDATE tarea SET no_antes_de = now() WHERE estado = 'reintentar'")
        await c.execute(
            "INSERT INTO ajuste_copia (id, espacio_id, archivo_id, accion)"
            " SELECT gen_random_uuid(), a.espacio_id, a.id, 'reponer' FROM archivo a"
            " JOIN espacio e ON e.id = a.espacio_id"
            " WHERE coalesce(e.copias, %s) = 2"
            " AND (SELECT count(*) FROM copia k WHERE k.archivo_id = a.id) = 1"
            " ON CONFLICT (archivo_id, accion) DO UPDATE SET estado = 'pendiente', intentos = 0,"
            " error = NULL, no_antes_de = now()",
            (copias,),
        )
