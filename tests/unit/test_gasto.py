"""RNF-43, RNF-44, DO-07: tope mensual de IA con avisos, sin dejar de recibir."""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rag.aplicacion.presupuesto import IAContada, Presupuesto
from rag.dominio.gasto import microdolares, umbral
from rag.puertos.ia import ErrorDeIA, Respuesta, Subido
from rag.trabajadores.cola import TrabajadorDeCola
from tests.unit.dobles_canal import RelojFalso


class Registro:
    def __init__(self) -> None:
        self.meses: dict[str, int] = {}
        self.avisados: dict[str, int] = {}

    async def sumar(self, mes: str, micro: int) -> int:
        self.meses[mes] = self.meses.get(mes, 0) + micro
        return self.meses[mes]

    async def total(self, mes: str) -> int:
        return self.meses.get(mes, 0)

    async def estrenar_aviso(self, mes: str, porcentaje: int) -> bool:
        if self.avisados.get(mes, 0) >= porcentaje:
            return False
        self.avisados[mes] = porcentaje
        return True


class IAFalsa:
    def __init__(self) -> None:
        self.llamadas = 0

    async def subir(self, ruta: Path, mime: str) -> Subido:
        return Subido("files/x", "u")

    async def olvidar(self, subido: Subido) -> None:
        return None

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes | Subido = b"", mime: str = ""
    ) -> Respuesta:
        self.llamadas += 1
        return Respuesta({}, True, 200_000)

    async def vectorizar(self, texto: str, tarea: str) -> list[float]:
        return [1.0]

    async def vectorizar_varios(self, textos: Sequence[str], tarea: str) -> list[list[float]]:
        return [[1.0] for _ in textos]


def _montar(tope: float = 1.0) -> tuple[Presupuesto, list[str], Registro]:
    avisos: list[str] = []

    async def avisar(texto: str) -> None:
        avisos.append(texto)

    registro = Registro()
    return Presupuesto(registro, RelojFalso(), tope, avisar), avisos, registro


def test_rnf43_el_gasto_se_estima_por_lo_alto() -> None:
    assert microdolares("gemini-flash-lite-latest", 1_000_000) == 1_500_000
    assert microdolares("gemini-flash-latest", 1_000_000) == 4_500_000


def test_rnf43_avisa_una_vez_al_cruzar_cada_umbral() -> None:
    assert [umbral(p * 10_000, 1_000_000) for p in (49, 50, 85, 130)] == [0, 50, 80, 100]
    presupuesto, avisos, _ = _montar()
    ia = IAContada(IAFalsa(), presupuesto, detiene=False)
    for _ in range(4):  # cada una cuesta 0,3 de un tope de 1
        asyncio.run(ia.generar("x", "gemini-flash-lite-latest"))
    assert [a.split("%")[0].split()[-1] for a in avisos] == ["50", "80", "100"]


def test_rnf43_al_tope_lo_de_fondo_no_gasta_y_las_consultas_siguen() -> None:
    presupuesto, _, _ = _montar(tope=0.1)
    modelo = IAFalsa()
    fondo = IAContada(modelo, presupuesto, detiene=True)
    consulta = IAContada(modelo, presupuesto, detiene=False)
    asyncio.run(fondo.generar("x", "gemini-flash-lite-latest"))
    with pytest.raises(ErrorDeIA) as error:
        asyncio.run(fondo.generar("x", "gemini-flash-lite-latest"))
    assert error.value.temporal  # queda en cola
    with pytest.raises(ErrorDeIA):
        asyncio.run(fondo.vectorizar_varios(["a"], "documento"))
    asyncio.run(consulta.generar("x", "gemini-flash-lite-latest"))
    assert modelo.llamadas == 2


def test_rnf43_el_mes_nuevo_empieza_de_cero() -> None:
    presupuesto, _, registro = _montar(tope=0.1)
    registro.meses["1999-01"] = 10**9
    assert not asyncio.run(presupuesto.agotado())
    assert "de 0,10" in asyncio.run(presupuesto.resumen())


def test_rnf44_al_tope_la_cola_espera_sin_intentar_nada() -> None:
    class Cola:
        hechas = 0

        async def procesar_pendientes(self) -> None:
            self.hechas += 1

        async def proxima(self) -> datetime | None:
            return datetime.now(UTC)

    async def caso(agotado: bool) -> int:
        async def frenada() -> bool:
            return agotado

        cola = Cola()
        tarea = asyncio.create_task(
            TrabajadorDeCola(cola, RelojFalso(), "x", frenada=frenada).ejecutar()
        )
        await asyncio.sleep(0.05)
        tarea.cancel()
        return cola.hechas

    assert asyncio.run(caso(True)) == 0 and asyncio.run(caso(False)) >= 1
