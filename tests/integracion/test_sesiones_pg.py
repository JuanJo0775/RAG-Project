"""RNF-45: los dígitos del teclado se guardan en el servidor, de uno en uno y sin pasarse."""

import asyncio

from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.sesiones import SesionesPostgres
from tests.integracion.conftest import ejecutar


def test_rnf45_teclear_guarda_borra_y_nunca_pasa_de_seis(base: str) -> None:
    async def caso() -> None:
        ana = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana")
        sesiones = SesionesPostgres(base)
        assert await sesiones.teclear(ana.usuario_id, "1") is None  # no se esperaba nada
        await sesiones.esperar_codigo(ana.usuario_id, True)
        assert await sesiones.esperando_codigo(ana.usuario_id)
        assert await sesiones.teclear(ana.usuario_id, "b") == ""
        assert await sesiones.teclear(ana.usuario_id, "7") == "7"
        assert await sesiones.esperando_codigo(ana.usuario_id)  # a medias sigue esperando
        assert await sesiones.teclear(ana.usuario_id, "b") == ""
        resultados = await asyncio.gather(
            *(sesiones.teclear(ana.usuario_id, str(n)) for n in range(8))
        )
        completos = [r for r in resultados if r is not None and len(r) == 6]
        assert len(completos) == 1 and sum(r is None for r in resultados) == 2

    ejecutar(caso())
