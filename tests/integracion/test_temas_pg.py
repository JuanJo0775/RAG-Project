"""Renombrar un tema y unir dos (ADR-043)."""

from uuid import uuid7

import psycopg

from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.temas import TemasPostgres
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _persona
from tests.integracion.test_evolucion_pg import _dato, _envio


def test_rqf71_renombrar_un_tema_y_unir_dos_deja_uno_con_sus_archivos(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        for nombre in ("a.docx", "b.docx"):
            await _envio(base, persona, nombre, _dato("2026-08-15"))
        uno, otro = uuid7(), uuid7()
        with psycopg.connect(base) as c:
            elementos = [f[0] for f in c.execute("SELECT id FROM elemento ORDER BY id").fetchall()]
            for tema, nombre, llano, elemento in (
                (uno, "Tayer", "tayer", elementos[0]),
                (otro, "Curso", "curso", elementos[1]),
            ):
                c.execute(
                    "INSERT INTO entidad (id, espacio_id, nombre, llano, clase)"
                    " VALUES (%s, %s, %s, %s, 'acontecimiento')",
                    (tema, persona.espacio_id, nombre, llano),
                )
                c.execute(
                    "INSERT INTO relacion (espacio_id, origen_tipo, origen_id, tipo,"
                    " destino_tipo, destino_id, estado, confianza) VALUES"
                    " (%s, 'elemento', %s, 'pertenece_a', 'entidad', %s, 'confirmada', 1)",
                    (persona.espacio_id, elemento, tema),
                )
        temas, catalogo = TemasPostgres(base), CatalogoPostgres(base)

        await temas.pedir(persona, uno)
        assert await temas.pendiente(persona) == (uno, None)
        assert await temas.mismo_nombre(persona, uno, "Taller") is None
        assert await temas.renombrar(persona, uno, "Taller")
        assert (await catalogo.nombres_de_temas(persona))[uno] == "Taller"
        assert await temas.mismo_nombre(persona, uno, "  CURSO ") == (otro, "Curso")

        assert await temas.unir(persona, uno, otro)
        nombres = await catalogo.nombres_de_temas(persona)  # hay además los que puso el envío
        assert uno not in nombres and nombres[otro] == "Curso"
        suyos = await catalogo.temas(persona)
        assert [otro in s and uno not in s for s in suyos.values()] == [True, True]
        with psycopg.connect(base) as c:  # lo que venga con el nombre viejo cae en el que quedó
            fila = c.execute("SELECT llano_alias FROM entidad WHERE id = %s", (otro,)).fetchone()
            alias = fila[0] if fila else ""
        assert "taller" in alias and "tayer" in alias
        assert not await temas.renombrar(persona, uno, "Nada")

    ejecutar(caso())
