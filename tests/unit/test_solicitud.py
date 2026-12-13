"""RQF-24, RQF-29: la frase como consulta validada, filtrada y aflojada si hace falta."""

import asyncio
from datetime import UTC, date, datetime
from uuid import UUID, uuid7

from rag.aplicacion.interprete import Interprete
from rag.aplicacion.pantallas_archivos import PantallasDeArchivos
from rag.dominio.archivo import Guardado
from rag.dominio.mensaje import Mensaje
from rag.dominio.organizacion import Catalogo, Dimension, Entidad
from rag.dominio.persona import Persona
from rag.dominio.solicitud import Solicitud, filtrar, leer_solicitud
from rag.puertos.ia import ErrorDeIA
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso
from tests.unit.test_organizador import IAFalsa

GRUPO = Dimension(uuid7(), "Grupo")
NOVENO = Entidad(uuid7(), "9B", GRUPO.id, "valor", ("noveno B",))
TALLER = Entidad(uuid7(), "Taller de lectura", None, "acontecimiento")
CATALOGO = Catalogo((GRUPO,), (NOVENO, TALLER))
PERSONA = Persona(uuid7(), uuid7(), "administrador")


def _guardado(nombre: str, dia: date, **campos: object) -> Guardado:
    llegada = datetime(2026, 8, 1, 12, tzinfo=UTC)
    return Guardado(uuid7(), nombre, "documento", llegada, "Ana", nombre, dia, "dia", **campos)  # type: ignore[arg-type]


ACTA = _guardado("acta.pdf", date(2026, 7, 12))
PLAN = _guardado("plan.pdf", date(2026, 7, 20))
VIEJO = _guardado("viejo.pdf", date(2026, 7, 12), anterior=True)
TEMAS = {
    ACTA.archivo_id: {NOVENO.id, TALLER.id},
    PLAN.archivo_id: {NOVENO.id},
    VIEJO.archivo_id: {NOVENO.id},
}
JULIO = (date(2026, 7, 1), date(2026, 7, 31))


def _nombres(hallados: list[Guardado]) -> list[str]:
    return [g.nombre for g in hallados]


def test_rqf24_solo_quedan_los_nombres_que_existen() -> None:
    datos: dict[str, object] = {
        "tipo_de_archivo": "documento",
        "entidades": ["noveno b", "Taller de Lectura", "Inventada"],
        "desde": "2026-07-01",
        "hasta": "2026-07-31",
        "texto": "acta",
    }
    solicitud = leer_solicitud(datos, CATALOGO)
    assert solicitud is not None
    assert solicitud.entidades == (NOVENO.id, TALLER.id) and solicitud.categoria == "documento"
    assert (solicitud.desde, solicitud.hasta) == JULIO
    assert set(solicitud.palabras) == {"acta", "inventada"}


def test_adr015_una_respuesta_sin_forma_no_es_una_consulta() -> None:
    sin_forma: tuple[object, ...] = (
        {},
        "x",
        {"elementos": []},
        {"desde": "ayer", "entidades": "9B"},
    )
    for datos in sin_forma:
        assert leer_solicitud(datos, CATALOGO) is None, datos


def test_dr02_filtra_exacto_y_el_texto_solo_ordena() -> None:
    solicitud = Solicitud(entidades=(NOVENO.id,), desde=JULIO[0], hasta=JULIO[1])
    hallados, aflojado = filtrar([VIEJO, ACTA, PLAN], solicitud, TEMAS, {})
    assert _nombres(hallados) == ["acta.pdf", "plan.pdf", "viejo.pdf"] and aflojado == []
    con_texto = Solicitud(entidades=(NOVENO.id,), palabras=("plan",))
    assert _nombres(filtrar([ACTA, PLAN], con_texto, TEMAS, {})[0]) == ["plan.pdf"]


def test_rqf29_se_afloja_la_fecha_y_luego_los_temas_y_se_dice() -> None:
    enero = Solicitud(entidades=(TALLER.id,), desde=date(2026, 1, 1), hasta=date(2026, 1, 31))
    hallados, aflojado = filtrar([ACTA, PLAN], enero, TEMAS, {})
    assert _nombres(hallados) == ["acta.pdf"] and aflojado == ["la fecha"]
    sin_tema = Solicitud(entidades=(uuid7(),), palabras=("plan",))
    hallados, aflojado = filtrar([ACTA, PLAN], sin_tema, TEMAS, {})
    assert _nombres(hallados) == ["plan.pdf"] and aflojado == ["el tema"]
    assert filtrar([ACTA], Solicitud(entidades=(uuid7(),)), TEMAS, {}) == ([], [])


class Repo:
    def __init__(self, permitido: bool = True) -> None:
        self.puede = permitido

    async def permitido(self, espacio_id: UUID) -> bool:
        return self.puede

    async def catalogo(self, espacio_id: UUID) -> Catalogo:
        return CATALOGO

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...


def _interpretar(ia: IAFalsa, repo: Repo) -> Solicitud | None:
    interprete = Interprete(repo, ia, "m")
    return asyncio.run(interprete.entender(PERSONA, "lo de 9B en julio", date(2026, 12, 13)))


def test_dr01_la_ia_recibe_la_frase_hoy_y_los_nombres_no_el_contenido() -> None:
    ia = IAFalsa({"entidades": ["9B"]})
    solicitud = _interpretar(ia, Repo())
    assert solicitud is not None and solicitud.entidades == (NOVENO.id,)
    [pedido] = ia.pedidos
    for parte in ("lo de 9B en julio", "2026-12-13", "Taller de lectura", "noveno B", "Grupo"):
        assert parte in pedido


def test_ds10_en_un_espacio_sensible_o_con_la_ia_caida_no_hay_interpretacion() -> None:
    sensible = IAFalsa()
    assert _interpretar(sensible, Repo(False)) is None and sensible.pedidos == []
    assert _interpretar(IAFalsa(ErrorDeIA("sin cupo", temporal=True)), Repo()) is None


def _buscar(frase: str, ia: IAFalsa) -> str:
    catalogo, canal = CatalogoFalso(), CanalFalso()
    catalogo.guardados[PERSONA.espacio_id] = [ACTA, PLAN]
    catalogo.temas_ = TEMAS
    pantallas = PantallasDeArchivos(catalogo, canal, RelojFalso(), Interprete(Repo(), ia, "m"))
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, frase, datetime.now(UTC))
    asyncio.run(pantallas.buscar(PERSONA, mensaje, frase))
    botones = canal.botones["100"]
    return f"{canal.nuevos[0][1]}\n{[b for b in botones if b.startswith('ver:')]}"


def test_c07_se_entrega_diciendo_con_que_se_busco() -> None:
    ia = IAFalsa({"entidades": ["Taller de lectura"], "desde": "2026-07-01", "hasta": "2026-07-31"})
    salida = _buscar("lo del taller de julio", ia)
    assert "1 resultado" in salida and f"ver:{ACTA.archivo_id.hex}" in salida
    assert "Taller de lectura · 1 jul 2026 – 31 jul 2026" in salida


def test_rqf29_se_avisa_lo_que_se_aflojo() -> None:
    ia = IAFalsa({"entidades": ["Taller de lectura"], "desde": "2026-01-01", "hasta": "2026-01-31"})
    assert "aflojé la fecha" in _buscar("taller en enero pasado", ia)


def test_si_la_consulta_no_da_nada_se_busca_por_palabras() -> None:
    for respuesta in ({"tipo_de_archivo": "audio"}, {}, ErrorDeIA("caída", temporal=True)):
        salida = _buscar("plan", IAFalsa(respuesta))
        assert "1 resultado" in salida and f"ver:{PLAN.archivo_id.hex}" in salida


def test_lo_que_ya_se_entiende_sin_ia_no_la_gasta() -> None:
    ia = IAFalsa()
    assert "resultados" in _buscar("documentos de julio", ia) and ia.pedidos == []
