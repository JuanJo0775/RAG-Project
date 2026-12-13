"""RQF-25, RQF-48: indexar lo analizado y encontrar por significado, sin salir lo sensible."""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

from rag.aplicacion.pantallas_archivos import PantallasDeArchivos
from rag.aplicacion.significado import Significado
from rag.dominio.archivo import Guardado
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.dominio.significado import cercanos, fragmentos
from rag.puertos.ia import ErrorDeIA
from rag.puertos.significado import PorIndexar
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")


def test_rqf25_se_indexa_el_documento_entero_con_su_lugar() -> None:
    texto = "\n".join(f"[página {n}]\n" + f"párrafo {n} " * 90 for n in range(1, 41))
    trozos = fragmentos("acta.pdf", "De qué va", texto)
    assert trozos[0] == "acta.pdf\nDe qué va"
    assert trozos[-1].startswith("acta.pdf · página 40\n") and "párrafo 40" in trozos[-1]
    assert len(trozos) == 41 and all(len(t) <= 1600 for t in trozos)
    assert fragmentos("a.jpg", "", "") == ["a.jpg"]
    assert len(fragmentos("x.txt", "", "palabra " * 60_000)) == 200  # tope


def test_solo_vale_lo_cercano_y_parecido_al_mejor() -> None:
    uno, dos, tres = uuid7(), uuid7(), uuid7()
    assert cercanos([(uno, 0.76), (dos, 0.72), (tres, 0.66)]) == [uno, dos]
    assert cercanos([(uno, 0.63)]) == [] and cercanos([]) == []


class Indice:
    def __init__(self, *pendientes: PorIndexar, hay: bool = True, puede: bool = True) -> None:
        self.pendientes = list(pendientes)
        self.hay = hay
        self.puede = puede
        self.guardados: dict[UUID, int] = {}
        self.fallidos: list[UUID] = []

    async def disponible(self) -> bool:
        return self.hay

    async def siguiente(self) -> PorIndexar | None:
        return self.pendientes[0] if self.pendientes else None

    async def guardar(
        self, espacio_id: UUID, archivo_id: UUID, vectores: Sequence[list[float]]
    ) -> None:
        self.guardados[archivo_id] = len(vectores)
        self.pendientes.pop(0)

    async def fallar(self, espacio_id: UUID, archivo_id: UUID) -> None:
        self.fallidos.append(archivo_id)
        self.pendientes.pop(0)

    async def permitido(self, espacio_id: UUID) -> bool:
        return self.puede

    async def parecidos(self, persona: Persona, vector: list[float]) -> list[tuple[UUID, float]]:
        return [(UUID(int=1), 0.8)]


class Vectores:
    def __init__(self, *fallos: ErrorDeIA) -> None:
        self.fallos = list(fallos)
        self.pedidos: list[tuple[str, str]] = []

    async def vectorizar_varios(self, textos: Sequence[str], tarea: str) -> list[list[float]]:
        return [await self.vectorizar(t, tarea) for t in textos]

    async def vectorizar(self, texto: str, tarea: str) -> list[float]:
        self.pedidos.append((texto, tarea))
        if self.fallos:
            raise self.fallos.pop(0)
        return [0.1, 0.2]


def _pendiente() -> PorIndexar:
    return PorIndexar(uuid7(), uuid7(), "a.pdf", "resumen", "texto")


def test_rqf48_se_indexa_todo_lo_pendiente() -> None:
    una, otra = _pendiente(), _pendiente()
    indice, ia = Indice(una, otra), Vectores()
    significado = Significado(indice, ia, RelojFalso())
    asyncio.run(significado.procesar_pendientes())
    assert set(indice.guardados) == {una.archivo_id, otra.archivo_id}
    assert {t for _, t in ia.pedidos} == {"documento"}
    assert asyncio.run(significado.proxima()) is None


def test_sin_cupo_se_reintenta_luego_y_lo_imposible_se_aparta() -> None:
    reloj, indice = RelojFalso(), Indice(_pendiente())
    significado = Significado(indice, Vectores(ErrorDeIA("429", temporal=True)), reloj)
    asyncio.run(significado.procesar_pendientes())
    assert indice.guardados == {} and indice.fallidos == []
    assert asyncio.run(significado.proxima()) == reloj.ahora() + timedelta(minutes=15)
    malo = Indice(_pendiente())
    imposible = Vectores(ErrorDeIA("400", temporal=False))
    asyncio.run(Significado(malo, imposible, reloj).procesar_pendientes())
    assert len(malo.fallidos) == 1


def test_ds10_sin_permiso_o_sin_pgvector_no_sale_nada() -> None:
    for indice in (Indice(puede=False), Indice(hay=False)):
        ia = Vectores()
        significado = Significado(indice, ia, RelojFalso())
        assert asyncio.run(significado.parecidos(PERSONA, "algo")) == [] and ia.pedidos == []


def test_la_consulta_se_vectoriza_como_tal_y_un_fallo_no_rompe_la_busqueda() -> None:
    ia = Vectores()
    significado = Significado(Indice(), ia, RelojFalso())
    assert asyncio.run(significado.parecidos(PERSONA, "x")) == [UUID(int=1)]
    assert ia.pedidos == [("x", "consulta")]
    caida = Significado(Indice(), Vectores(ErrorDeIA("503", temporal=True)), RelojFalso())
    assert asyncio.run(caida.parecidos(PERSONA, "x")) == []


def test_si_nadie_lo_dice_asi_se_muestra_lo_parecido_y_se_avisa() -> None:
    plan = Guardado(uuid7(), "plan.pdf", "documento", datetime(2026, 7, 1, tzinfo=UTC), "Ana")

    class Parecidos:
        async def parecidos(self, persona: Persona, texto: str) -> list[UUID]:
            return [plan.archivo_id]

    catalogo, canal = CatalogoFalso(), CanalFalso()
    catalogo.guardados[PERSONA.espacio_id] = [plan]
    pantallas = PantallasDeArchivos(catalogo, canal, RelojFalso(), significado=Parecidos())
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "cronograma", datetime.now(UTC))
    asyncio.run(pantallas.buscar(PERSONA, mensaje, "cronograma"))
    assert "lo más parecido" in canal.nuevos[0][1]
    assert f"ver:{plan.archivo_id.hex}" in canal.botones["100"]
