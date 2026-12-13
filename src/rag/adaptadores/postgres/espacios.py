"""Espacios de una persona sobre PostgreSQL (AMP-002 §3, ADR-020)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from psycopg import AsyncConnection

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.comunes import PERMISOS, ajustar_tipo, anotar_evento
from rag.adaptadores.postgres.conexion import en_espacio
from rag.dominio.espacios import Reparto
from rag.dominio.persona import ADMINISTRADOR, MIEMBRO, Cupo, Persona, Resumen
from rag.puertos.espacios import LimiteExcedido

RENOMBRE = "renombrar:"
PRIMER_NOMBRE = "primer_nombre"
PREFIJO_NUEVO = "nuevo:"
PREFIJO_CREAR = "crear:"
PREFIJO_GUARDAR = "guardar:"


class EspaciosPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def listar(self, persona: Persona) -> list[Resumen]:
        filas = await sistema.espacios_de(self._url, persona.usuario_id)
        return [Resumen(*fila) for fila in filas]

    async def cupo(self, persona: Persona) -> Cupo:
        return Cupo(*await sistema.cupo_de(self._url, persona.usuario_id))

    async def crear(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        return await sistema.crear_espacio(self._url, persona.usuario_id, nombre, tamano_bytes)

    async def vista_previa(self, persona: Persona, tamano_bytes: int) -> Reparto | None:
        return await sistema.vista_de_reparto(self._url, persona.usuario_id, tamano_bytes)

    async def crear_con_reparto(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        return await sistema.crear_espacio_con_reparto(
            self._url, persona.usuario_id, nombre, tamano_bytes
        )

    async def pedir_visto_bueno(self, persona: Persona, nombre: str, tamano_bytes: int) -> None:
        pendiente = f"{PREFIJO_CREAR}{tamano_bytes}:{nombre}"
        await sistema.anotar_pendiente(self._url, persona.usuario_id, pendiente)

    async def por_confirmar(self, persona: Persona) -> tuple[str, int] | None:
        valor = await sistema.leer_pendiente(self._url, persona.usuario_id) or ""
        if not valor.startswith(PREFIJO_CREAR):
            return None
        tamano, _, nombre = valor.removeprefix(PREFIJO_CREAR).partition(":")
        return nombre, int(tamano)

    async def redimensionar(self, persona: Persona, tamano_bytes: int) -> None:
        await sistema.redimensionar_espacio(
            self._url, persona.usuario_id, persona.espacio_id, tamano_bytes
        )

    async def activar(self, persona: Persona, espacio_id: UUID) -> Persona | None:
        rol = await sistema.activar_espacio(self._url, persona.usuario_id, espacio_id)
        if rol is None:
            return None
        return Persona(persona.usuario_id, espacio_id, rol, persona.sistema)

    async def pedir_nombre(self, persona: Persona, tamano_bytes: int | None) -> None:
        pendiente = None if tamano_bytes is None else f"{PREFIJO_NUEVO}{tamano_bytes}"
        await sistema.anotar_pendiente(self._url, persona.usuario_id, pendiente)

    async def pendiente(self, persona: Persona) -> int | None:
        valor = await sistema.leer_pendiente(self._url, persona.usuario_id)
        if valor is None or not valor.startswith(PREFIJO_NUEVO):
            return None
        return int(valor.removeprefix(PREFIJO_NUEVO))

    async def guardar_hasta(self, persona: Persona, hasta: datetime | None) -> None:
        pendiente = None
        if hasta is not None:
            pendiente = f"{PREFIJO_GUARDAR}{persona.espacio_id.hex}:{hasta.isoformat()}"
        await sistema.anotar_pendiente(self._url, persona.usuario_id, pendiente)

    async def guardando_hasta(self, persona: Persona) -> datetime | None:
        valor = await sistema.leer_pendiente(self._url, persona.usuario_id) or ""
        if not valor.startswith(f"{PREFIJO_GUARDAR}{persona.espacio_id.hex}:"):
            return None
        return datetime.fromisoformat(valor.split(":", 2)[2])

    async def pedir_confirmacion(
        self, persona: Persona, accion: Literal["borrar", "vaciar"] | None
    ) -> None:
        pendiente = None if accion is None else f"{accion}:{persona.espacio_id.hex}"
        await sistema.anotar_pendiente(self._url, persona.usuario_id, pendiente)

    async def confirmacion(
        self, persona: Persona
    ) -> tuple[Literal["borrar", "vaciar"], UUID] | None:
        valor = await sistema.leer_pendiente(self._url, persona.usuario_id)
        accion, _, hexa = (valor or "").partition(":")
        if accion == "borrar" and hexa:
            return "borrar", UUID(hex=hexa)
        if accion == "vaciar" and hexa:
            return "vaciar", UUID(hex=hexa)
        return None

    async def borrar(self, persona: Persona, escrito: str, ahora: datetime) -> None:
        motivo = await sistema.borrar_espacio(
            self._url, persona.usuario_id, persona.espacio_id, escrito, ahora
        )
        if motivo:
            raise LimiteExcedido(motivo)

    async def recuperar(self, persona: Persona, espacio_id: UUID, ahora: datetime) -> bool:
        return await sistema.recuperar_espacio(self._url, persona.usuario_id, espacio_id, ahora)

    async def papelera(self, persona: Persona) -> list[Resumen]:
        return [Resumen(*fila) for fila in await sistema.papelera_de(self._url, persona.usuario_id)]

    async def vaciar(self, persona: Persona, escrito: str) -> None:
        motivo = await sistema.vaciar_espacio(
            self._url, persona.usuario_id, persona.espacio_id, escrito
        )
        if motivo:
            raise LimiteExcedido(motivo)

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None:
        if persona.rol != ADMINISTRADOR:
            raise LimiteExcedido("dueno")
        async with en_espacio(self._url, persona.espacio_id) as c:
            if await _personas(c, persona.espacio_id) >= await _maximo_de_personas(
                c, persona.espacio_id
            ):
                raise LimiteExcedido("personas")
            await c.execute(
                "INSERT INTO invitacion (huella, espacio_id, vence) VALUES (%s, %s, %s)",
                (huella, persona.espacio_id, vence),
            )
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, "invitar", persona.espacio_id, "espacio"
            )

    async def renombrar(self, persona: Persona, nombre: str) -> None:
        async with en_espacio(self._url, persona.espacio_id) as c:
            cambio = await c.execute(
                "UPDATE espacio SET nombre = %s WHERE id = %s AND dueno_id = %s",
                (nombre, persona.espacio_id, persona.usuario_id),
            )
            if cambio.rowcount:
                await anotar_evento(
                    c,
                    persona.espacio_id,
                    persona.usuario_id,
                    "renombrar",
                    persona.espacio_id,
                    "espacio",
                )

    async def introduccion_vista(self, usuario_id: UUID) -> bool:
        return await sistema.introduccion_vista(self._url, usuario_id)

    async def marcar_introduccion(self, usuario_id: UUID) -> None:
        await sistema.marcar_introduccion(self._url, usuario_id)

    async def pedir_renombre(self, persona: Persona, esperando: bool) -> None:
        anotado = f"{RENOMBRE}{persona.espacio_id.hex}" if esperando else None
        await sistema.anotar_pendiente(self._url, persona.usuario_id, anotado)

    async def esperando_renombre(self, persona: Persona) -> bool:
        # Solo vale para el espacio en que se pidió: si cambió, ese texto es otra cosa.
        anotado = await sistema.leer_pendiente(self._url, persona.usuario_id)
        return anotado == f"{RENOMBRE}{persona.espacio_id.hex}"

    async def pedir_primer_nombre(self, persona: Persona, esperando: bool) -> None:
        pendiente = PRIMER_NOMBRE if esperando else None
        await sistema.anotar_pendiente(self._url, persona.usuario_id, pendiente)

    async def esperando_primer_nombre(self, persona: Persona) -> bool:
        return await sistema.leer_pendiente(self._url, persona.usuario_id) == PRIMER_NOMBRE

    async def dueno_de(self, espacio_id: UUID) -> tuple[str, str] | None:
        return await sistema.dueno_de(self._url, espacio_id)

    async def canjear(self, usuario_id: UUID, huella: str, ahora: datetime) -> UUID | None:
        espacio_id = await sistema.espacio_de_invitacion(self._url, huella)
        if espacio_id is None:
            return None
        async with en_espacio(self._url, espacio_id) as c:
            # Se bloquea el espacio: dos personas a la vez no pasan del máximo.
            await c.execute("SELECT 1 FROM espacio WHERE id = %s FOR UPDATE", (espacio_id,))
            activo = await (
                await c.execute(
                    "SELECT 1 FROM usuario WHERE id = %s AND estado = 'activo'", (usuario_id,)
                )
            ).fetchone()
            if activo is None or await _personas(c, espacio_id) >= await _maximo_de_personas(
                c, espacio_id
            ):
                return None  # el código no se gasta
            gastada = await c.execute(
                "UPDATE invitacion SET usada_en = %s WHERE huella = %s AND usada_en IS NULL"
                " AND vence > %s",
                (ahora, huella, ahora),
            )
            if not gastada.rowcount:
                return None
            await c.execute(
                "INSERT INTO membresia (espacio_id, usuario_id, rol, permisos)"
                " VALUES (%s, %s, %s, %s) ON CONFLICT (espacio_id, usuario_id)"
                " DO UPDATE SET baja = NULL, alta = now() WHERE membresia.baja IS NOT NULL",
                (espacio_id, usuario_id, MIEMBRO, PERMISOS[MIEMBRO]),
            )
            await ajustar_tipo(c, espacio_id)
            await anotar_evento(c, espacio_id, usuario_id, "unirse", usuario_id)
        return espacio_id

    async def salir(self, persona: Persona) -> bool:
        if persona.rol == ADMINISTRADOR:
            return False
        async with en_espacio(self._url, persona.espacio_id) as c:
            cursor = await c.execute(
                "UPDATE membresia SET baja = now() WHERE espacio_id = %s AND usuario_id = %s"
                " AND baja IS NULL AND rol = 'miembro'",
                (persona.espacio_id, persona.usuario_id),
            )
            if not cursor.rowcount:
                return False
            await ajustar_tipo(c, persona.espacio_id)
            await anotar_evento(
                c, persona.espacio_id, persona.usuario_id, "salir", persona.usuario_id
            )
        return True


async def _personas(c: AsyncConnection, espacio_id: UUID) -> int:
    fila = await (
        await c.execute(
            "SELECT count(*) FROM membresia WHERE espacio_id = %s AND baja IS NULL", (espacio_id,)
        )
    ).fetchone()
    return int(fila[0]) if fila else 0


async def _maximo_de_personas(c: AsyncConnection, espacio_id: UUID) -> int:
    fila = await (
        await c.execute(
            "SELECT u.max_personas FROM espacio e JOIN usuario u ON u.id = e.dueno_id"
            " WHERE e.id = %s",
            (espacio_id,),
        )
    ).fetchone()
    return int(fila[0]) if fila else 1
