"""Borrar un archivo: desaparece de todo, se recupera y a los 7 días se purga (ADR-042)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import psycopg

from rag.adaptadores.postgres.acceso_externo import AccesoExternoPostgres
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.papelera import PapeleraPostgres
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _persona
from tests.integracion.test_evolucion_pg import _dato, _envio


def test_rqf70_lo_borrado_no_se_ve_en_nada_se_recupera_y_luego_se_purga(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        with psycopg.connect(base) as c:
            fila = c.execute("SELECT id, huella, tamano, clave FROM archivo").fetchone()
        assert fila is not None
        archivo, huella, tamano, clave = fila
        catalogo, papelera = CatalogoPostgres(base), PapeleraPostgres(base)
        fuentes = AccesoExternoPostgres(base).fuentes

        async def visto() -> tuple[int, int, int]:
            return (
                len(await catalogo.listar(persona)),
                len(await catalogo.afirmaciones(persona)),
                len(await fuentes(persona, [archivo])),
            )

        ahora = datetime.now(UTC)
        assert await visto() == (1, 1, 1)
        assert await papelera.borrar(persona, archivo, ahora + timedelta(days=7), True)
        assert await visto() == (0, 0, 0) and await catalogo.detalle(persona, archivo) is None
        [(borrado, nombre, _)] = await papelera.listar(persona, True)
        assert (borrado, nombre) == (archivo, "plan.docx")
        assert await papelera.restaurar(persona, archivo, True)
        assert await visto() == (1, 1, 1)

        # Volver a enviar lo mismo lo saca de la papelera.
        await papelera.borrar(persona, archivo, ahora + timedelta(days=7), True)
        await RepositorioPostgres(base).registrar(persona.espacio_id, huella, tamano, clave)
        assert await visto() == (1, 1, 1)

        await papelera.borrar(persona, archivo, ahora - timedelta(seconds=1), True)
        [vencido] = await papelera.vencidos(ahora)
        assert vencido.archivo_id == archivo
        await papelera.purgar(vencido)
        with psycopg.connect(base) as c:
            for tabla in ("archivo", "analisis", "elemento", "version", "afirmacion", "tarea"):
                cuenta = f"SELECT count(*) FROM {tabla}"  # noqa: S608 - nombres fijos
                assert c.execute(cuenta).fetchone() == (0,), tabla

    ejecutar(caso())


def test_rqf70_un_invitado_solo_borra_lo_que_envio(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        with psycopg.connect(base) as c:
            fila = c.execute("SELECT id FROM archivo").fetchone()
        assert fila is not None
        archivo: UUID = fila[0]
        papelera = PapeleraPostgres(base)
        otro = type(persona)(await _otro_usuario(base), persona.espacio_id, "miembro")
        cuando = datetime.now(UTC) + timedelta(days=7)
        assert not await papelera.borrar(otro, archivo, cuando, False)
        assert await papelera.borrar(persona, archivo, cuando, False)  # quien lo envió sí
        assert await papelera.listar(otro, False) == []

    ejecutar(caso())


async def _otro_usuario(base: str) -> UUID:
    with psycopg.connect(base) as c:
        fila = c.execute(
            "INSERT INTO usuario (id, canal, id_en_canal, nombre)"
            " VALUES (gen_random_uuid(), 'telegram', '200', 'Otro') RETURNING id"
        ).fetchone()
    assert fila is not None
    return UUID(str(fila[0]))


def test_rqf70_al_borrar_lo_que_cambio_un_dato_el_anterior_vuelve_a_valer(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        viejo = _dato("2026-08-10")
        await _envio(base, persona, "antes.docx", viejo)
        nuevo = _dato("2026-08-17", "en_contradiccion", (viejo.id,))
        await _envio(base, persona, "despues.docx", nuevo, "contradiccion")
        catalogo, papelera = CatalogoPostgres(base), PapeleraPostgres(base)
        ids = {g.nombre: g.archivo_id for g in await catalogo.listar(persona)}
        cuando = datetime.now(UTC) + timedelta(days=7)

        async def vigencias() -> list[tuple[str, str]]:
            return sorted((a.valor, a.vigencia) for a in await catalogo.afirmaciones(persona))

        chocan = await vigencias()
        assert [v for _, v in chocan] == ["en_contradiccion", "en_contradiccion"]
        for borrado, queda in (("despues.docx", "2026-08-10"), ("antes.docx", "2026-08-17")):
            await papelera.borrar(persona, ids[borrado], cuando, True)
            assert await vigencias() == [(queda, "vigente")], borrado
            await papelera.restaurar(persona, ids[borrado], True)
            assert await vigencias() == chocan, borrado

        with psycopg.connect(base) as c:  # ahora el segundo reemplazó al primero
            c.execute(
                "UPDATE afirmacion SET vigencia = 'vigente' WHERE valor = '2026-08-17';"
                "UPDATE afirmacion SET vigencia = 'sustituida', frente_a ="
                " (SELECT id FROM afirmacion WHERE valor = '2026-08-17') WHERE valor = '2026-08-10'"
            )
        await papelera.borrar(persona, ids["despues.docx"], datetime.now(UTC), True)
        assert await vigencias() == [("2026-08-10", "vigente")]
        [vencido] = await papelera.vencidos(datetime.now(UTC))
        await papelera.purgar(vencido)
        assert await vigencias() == [("2026-08-10", "vigente")]

    ejecutar(caso())


def test_rqf73_lo_marcado_sensible_no_se_ofrece_fuera(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        catalogo = CatalogoPostgres(base)
        [guardado] = await catalogo.listar(persona)
        archivo = guardado.archivo_id
        fuentes = AccesoExternoPostgres(base).fuentes
        assert len(await fuentes(persona, [archivo])) == 1
        assert await catalogo.marcar_sensible(persona, archivo, True)
        assert await fuentes(persona, [archivo]) == []
        detalle = await catalogo.detalle(persona, archivo)
        assert detalle is not None and detalle.sensible
        assert await catalogo.marcar_sensible(persona, archivo, False)
        assert len(await fuentes(persona, [archivo])) == 1

    ejecutar(caso())


def test_rqf74_el_original_sabe_como_volver_a_pedirse(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
        catalogo = CatalogoPostgres(base)
        [guardado] = await catalogo.listar(persona)
        original = await catalogo.original(persona, guardado.archivo_id)
        assert original is not None
        adjunto, _ = original
        assert (adjunto.tipo, adjunto.nombre) == ("documento", "plan.docx")

    ejecutar(caso())
