"""RQF-63, RQF-65: el estado del usuario y del espacio decide quién puede entrar a un espacio."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import psycopg

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from tests.integracion.conftest import ejecutar

AHORA = datetime(2026, 12, 11, 12, tzinfo=UTC)


async def _persona(base: str, remitente: str, nombre: str) -> Persona:
    return await DirectorioPostgres(base).crear_administrador("telegram", remitente, nombre)


async def _mundo(base: str) -> tuple[Persona, Persona, EspaciosPostgres]:
    """Ana es dueña de A; Alba, dueña de B, es invitada en A y tiene A como espacio activo."""
    ana, alba = await _persona(base, "100", "Ana"), await _persona(base, "200", "Alba")
    espacios = EspaciosPostgres(base)
    await espacios.invitar(ana, "h1", AHORA + timedelta(hours=1))
    assert await espacios.canjear(alba.usuario_id, "h1", AHORA) == ana.espacio_id
    assert await sistema.activar_espacio(base, alba.usuario_id, ana.espacio_id) == "miembro"
    return ana, alba, espacios


async def _sql(base: str, consulta: str, *datos: object) -> None:
    async with await psycopg.AsyncConnection.connect(base) as c:
        await c.execute(consulta, datos)


async def _espacio_de_persona(base: str, canal_id: str) -> UUID | None:
    fila = await sistema.persona(base, "telegram", canal_id)
    return fila[1] if fila else None


def test_rqf63_un_invitado_pierde_el_acceso_si_el_dueno_es_revocado(base: str) -> None:
    async def caso() -> None:
        ana, alba, espacios = await _mundo(base)
        assert await _espacio_de_persona(base, "200") == ana.espacio_id
        await _sql(base, "UPDATE usuario SET estado = 'revocado' WHERE id = %s", ana.usuario_id)
        assert await _espacio_de_persona(base, "200") == alba.espacio_id  # vuelve al suyo
        assert await sistema.activar_espacio(base, alba.usuario_id, ana.espacio_id) is None
        assert ana.espacio_id not in {r.espacio_id for r in await espacios.listar(alba)}
        assert await _espacio_de_persona(base, "100") is None  # la revocada no entra

    ejecutar(caso())


def test_rqf63_un_suspendido_no_entra_pero_sus_invitados_si(base: str) -> None:
    async def caso() -> None:
        ana, alba, espacios = await _mundo(base)
        await _sql(base, "UPDATE usuario SET estado = 'suspendido' WHERE id = %s", ana.usuario_id)
        assert await _espacio_de_persona(base, "100") is None
        assert await _espacio_de_persona(base, "200") == ana.espacio_id
        assert ana.espacio_id in {r.espacio_id for r in await espacios.listar(alba)}
        assert await sistema.activar_espacio(base, alba.usuario_id, ana.espacio_id) == "miembro"

    ejecutar(caso())


def test_rqf65_un_espacio_en_papelera_no_se_activa_ni_se_lista(base: str) -> None:
    async def caso() -> None:
        ana, alba, espacios = await _mundo(base)
        await _sql(
            base,
            "UPDATE espacio SET estado = 'en_papelera', borrar_en = %s WHERE id = %s",
            AHORA + timedelta(days=7),
            ana.espacio_id,
        )
        assert await _espacio_de_persona(base, "200") == alba.espacio_id
        assert await sistema.activar_espacio(base, alba.usuario_id, ana.espacio_id) is None
        assert ana.espacio_id not in {r.espacio_id for r in await espacios.listar(alba)}
        assert ana.espacio_id not in {r.espacio_id for r in await espacios.listar(ana)}
        # La dueña, sin otro espacio, queda sin ninguno al que entrar hasta recuperarlo.
        assert await _espacio_de_persona(base, "100") is None

    ejecutar(caso())


def test_rqf65_mientras_se_vacia_la_bandeja_rechaza_lo_que_llega(base: str) -> None:
    async def caso() -> None:
        ana = await _persona(base, "100", "Ana")
        bandeja = BandejaPostgres(base)
        foto = Adjunto("foto", "r1", "f1.jpg", 10, True)
        mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", AHORA, (foto,))
        await _sql(base, "UPDATE espacio SET vaciar_pendiente = true WHERE id = %s", ana.espacio_id)
        admision = await bandeja.registrar(ana, mensaje, (foto,))
        assert admision.admitidos == () and [r.motivo for r in admision.rechazos] == ["vaciando"]
        await _sql(
            base, "UPDATE espacio SET vaciar_pendiente = false WHERE id = %s", ana.espacio_id
        )
        otro = Mensaje("telegram", "100", "2", "100", "Ana", True, "", AHORA, (foto,))
        assert len((await bandeja.registrar(ana, otro, (foto,))).admitidos) == 1

    ejecutar(caso())
