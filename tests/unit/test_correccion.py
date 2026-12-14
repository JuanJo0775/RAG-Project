"""RQF-05, RQF-21, RQF-41, RQF-42: corregir respondiendo y contestar por escrito."""

import asyncio
from collections.abc import Callable, Sequence
from datetime import date, datetime
from uuid import UUID, uuid7

from rag.aplicacion.pantallas_correccion import PantallasDeCorreccion
from rag.dominio.correccion import Correccion, leer_correccion, leer_directa, leer_si_no
from rag.dominio.mensaje import Mensaje
from rag.dominio.organizacion import Catalogo, Dimension, Entidad, Resolucion
from rag.dominio.persona import Persona
from rag.puertos.correccion import Elemento, Referido
from rag.puertos.ia import ErrorDeIA
from rag.puertos.organizacion import Pregunta
from tests.unit.dobles_canal import CanalFalso
from tests.unit.test_organizador import IAFalsa
from tests.unit.test_preguntas import Preguntas

PERSONA = Persona(uuid7(), uuid7(), "administrador")
ASIGNATURA = Dimension(uuid7(), "Asignatura")
CASTELLANO = Entidad(uuid7(), "Castellano", ASIGNATURA.id, "valor")
ELEMENTO = Elemento(uuid7(), "Taller", date(2026, 7, 12), "dia", "IMG.jpg", (CASTELLANO,))


class Correcciones:
    def __init__(self, referido: Referido | None) -> None:
        self.dado = referido
        self.hechas: list[tuple[tuple[UUID, ...], Correccion, str]] = []
        self.dichos: list[str] = []
        self.hay_archivos = False

    async def con_archivos(self, persona: Persona, conversacion: str, mensaje: str) -> bool:
        return self.hay_archivos

    async def describir(
        self, persona: Persona, conversacion: str, mensaje: str, texto: str
    ) -> bool:
        if self.hay_archivos:
            self.dichos.append(texto)
        return self.hay_archivos

    async def referido(self, persona: Persona, conversacion: str, mensaje: str) -> Referido | None:
        return self.dado

    async def catalogo(self, persona: Persona) -> Catalogo:
        return Catalogo((ASIGNATURA,), (CASTELLANO,))

    async def corregir(
        self,
        persona: Persona,
        elementos: Sequence[UUID],
        correccion: Correccion,
        texto: str,
        resolver: Callable[[Catalogo], Resolucion],
    ) -> None:
        resolucion: Resolucion = resolver(Catalogo((), (CASTELLANO,)))
        assert all(a.estado for a in resolucion.valores)
        self.hechas.append((tuple(elementos), correccion, texto))

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def ligar(self, *_: object) -> None: ...


def _mensaje(texto: str, responde_a: str = "7") -> Mensaje:
    return Mensaje(
        "telegram", "100", "9", "100", "Ana", True, texto, datetime.now(), responde_a=responde_a
    )


def _atender(
    texto: str,
    referido: Referido | None,
    ia: IAFalsa | None = None,
    responde_a: str = "7",
    archivos: bool = False,
) -> tuple[bool, Correcciones, CanalFalso]:
    repo, canal = Correcciones(referido), CanalFalso()
    repo.hay_archivos = archivos
    pantallas = PantallasDeCorreccion(repo, Preguntas(), canal, ia, "modelo-x")
    atendido = asyncio.run(pantallas.atender(PERSONA, _mensaje(texto, responde_a)))
    return atendido, repo, canal


def test_rqf42_la_correccion_se_aplica_al_elemento_citado() -> None:
    cambios = {
        "titulo": "Salida al museo",
        "fecha": {"valor": "2026-07-10", "precision": "dia"},
        "quitar": ["Castellano"],
        "poner": [{"nombre": "Ciencias", "dimension": "Asignatura", "clase": "valor"}],
    }
    ia = IAFalsa(cambios)
    atendido, repo, canal = _atender("era el 10, de ciencias", Referido((ELEMENTO,)), ia)
    [(ids, hecha, texto)] = repo.hechas
    assert atendido and ids == (ELEMENTO.id,) and texto == "era el 10, de ciencias"
    assert (hecha.titulo, hecha.fecha, hecha.quitar) == (
        "Salida al museo",
        date(2026, 7, 10),
        ("Castellano",),
    )
    assert [v.nombre for v in hecha.poner] == ["Ciencias"]
    assert "Taller" in ia.pedidos[0] and "Castellano" in ia.pedidos[0]
    [(_, aviso)] = canal.nuevos
    for parte in ("Corregido", "Salida al museo", "10 jul 2026", "Ciencias", "Castellano"):
        assert parte in aviso, parte


def test_sin_entender_no_se_cambia_nada() -> None:
    for ia in (IAFalsa({"titulo": ""}), IAFalsa(ErrorDeIA("sin cupo", temporal=True))):
        _, repo, canal = _atender("eso", Referido((ELEMENTO,)), ia)
        assert repo.hechas == [] and "No " in canal.nuevos[0][1]


def test_ds10_en_un_espacio_sensible_solo_vale_lo_explicito() -> None:
    ia = IAFalsa()
    _, repo, canal = _atender("era de julio", Referido((ELEMENTO,), sensible=True), ia)
    assert ia.pedidos == [] and repo.hechas == [] and "título:" in canal.nuevos[0][1]
    _, repo, _ = _atender("título: Acta final", Referido((ELEMENTO,), sensible=True), ia)
    assert repo.hechas[0][1].titulo == "Acta final"


def test_con_varios_el_titulo_no_se_toca() -> None:
    otro = Elemento(uuid7(), "Otro", None, None, "a.pdf", ())
    ia = IAFalsa({"titulo": "Uno solo", "fecha": {"valor": "2026-07-10", "precision": "dia"}})
    _, repo, canal = _atender("fueron el 10", Referido((ELEMENTO, otro)), ia)
    assert repo.hechas[0][1].titulo == "" and "archivo concreto" in canal.nuevos[0][1]


def test_rqf41_contestar_por_escrito_a_la_pregunta() -> None:
    pregunta = Pregunta(uuid7(), "Lengua", CASTELLANO, ())
    repo, canal, preguntas = Correcciones(Referido((), pregunta)), CanalFalso(), Preguntas(pregunta)
    pantallas = PantallasDeCorreccion(repo, preguntas, canal, None, "m")
    assert asyncio.run(pantallas.atender(PERSONA, _mensaje("Sí"))) is True
    assert preguntas.respuestas == [(pregunta.id, True)] and repo.hechas == []
    assert "es lo mismo" in canal.nuevos[0][1]


def test_lo_que_no_cita_algo_guardado_sigue_siendo_una_consulta() -> None:
    assert _atender("acta", None)[0] is False
    assert _atender("acta", Referido((ELEMENTO,)), responde_a="")[0] is False


def test_si_no_solo_cuando_es_solo_eso() -> None:
    assert leer_si_no(" Sí. ") is True and leer_si_no("no") is False
    assert leer_si_no("no, era de julio") is None and leer_si_no("siempre") is None


def test_adr015_la_correccion_se_valida() -> None:
    mala = leer_correccion({"titulo": 7, "fecha": {"valor": "ayer"}, "quitar": "x", "poner": [1]})
    assert mala.vacia and leer_correccion("x").vacia
    directa = leer_directa("Fecha: 10/07/2026")
    assert (directa.fecha, directa.precision) == (date(2026, 7, 10), "dia")


def test_rqf84_lo_que_no_es_correccion_describe_el_archivo() -> None:
    casos = (
        (Referido((ELEMENTO,)), IAFalsa({})),
        (Referido((ELEMENTO,)), IAFalsa(ErrorDeIA("sin cupo", temporal=True))),
        (Referido((ELEMENTO,), sensible=True), IAFalsa()),
        (None, IAFalsa()),  # aún sin organizar
    )
    for referido, ia in casos:
        atendido, repo, canal = _atender("la siembra", referido, ia, archivos=True)
        assert atendido and repo.dichos == ["la siembra"] and repo.hechas == []
        assert "como descripción" in canal.nuevos[0][1]


def test_rqf84_una_correccion_solo_describe_si_ademas_cuenta_algo() -> None:
    fecha = {"fecha": {"valor": "2026-07-10", "precision": "dia"}}
    for cambios, dichos in ((fecha, []), (fecha | {"describe": True}, ["la siembra del 10"])):
        _, repo, _ = _atender(
            "la siembra del 10", Referido((ELEMENTO,)), IAFalsa(cambios), archivos=True
        )
        assert len(repo.hechas) == 1 and repo.dichos == dichos
