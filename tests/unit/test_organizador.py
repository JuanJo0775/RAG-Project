"""RQF-14, RQF-16 a RQF-18, ADR-015: organizar un contexto y avisar cómo quedó."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid7

import pytest

from rag.aplicacion.organizacion import INTENTOS_MAXIMOS, Organizador, _descripciones
from rag.dominio.evolucion import DatoPrevio, DocumentoPrevio
from rag.dominio.organizacion import Catalogo, Dimension, Entidad
from rag.puertos.ia import ErrorDeIA, Respuesta
from rag.puertos.organizacion import Contexto, Material, Pieza, Previos, Registro
from tests.unit.dobles_canal import CanalFalso, RelojFalso

ENVIADO = date(2026, 12, 12)
FOTO = Pieza(uuid7(), "foto", "IMG_001.jpg", "Niños leyendo en el aula", "", ENVIADO)
ACTA = Pieza(uuid7(), "documento", "acta v2.pdf", "Acta del taller", "texto del acta", ENVIADO)
ASIGNATURA = Dimension(uuid7(), "Asignatura")
CASTELLANO = Entidad(uuid7(), "Castellano", ASIGNATURA.id, "valor")


class Repositorio:
    def __init__(self, *piezas: Pieza, sensible: bool = False, intentos: int = 1) -> None:
        self.material_ = Material("Clases del colegio", ("12 de julio, castellano",), piezas)
        self.pendientes = [Contexto(uuid7(), uuid7(), "100", intentos, sensible)]
        self.del_espacio = Catalogo((ASIGNATURA,), (CASTELLANO,))
        self.registro: Registro | None = None
        self.cerrados: list[tuple[str, str]] = []
        self.reintentos: list[str] = []
        self.usos: list[tuple[str, str, int]] = []
        self.puede = True
        self.previos = Previos()
        self.puede_avisarse = True

    async def tomar(self, ahora: datetime) -> Contexto | None:
        return self.pendientes.pop(0) if self.pendientes else None

    async def permitido(self, espacio_id: UUID) -> bool:
        return self.puede

    async def puede_recibir(self, contexto: Contexto) -> bool:
        return self.puede_avisarse

    async def material(self, contexto: Contexto) -> Material:
        return self.material_

    async def catalogo(self, espacio_id: UUID) -> Catalogo:
        return self.del_espacio

    async def registrar(
        self, contexto: Contexto, aplicar: Callable[[Catalogo, Previos], Registro]
    ) -> Registro | None:
        self.registro = aplicar(self.del_espacio, self.previos)
        return self.registro

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None:
        self.usos.append((modelo, tarea, fichas))

    async def cerrar(self, contexto: Contexto, estado: str, motivo: str) -> None:
        self.cerrados.append((estado, motivo))

    async def reintentar(self, contexto: Contexto, cuando: datetime, motivo: str) -> None:
        self.reintentos.append(motivo)

    async def terminar_envio(self, espacio_id: UUID, conversacion: str) -> None: ...

    async def proxima(self) -> datetime | None:
        return None


class IAFalsa:
    def __init__(self, *respuestas: Any) -> None:
        self.respuestas = list(respuestas)
        self.pedidos: list[str] = []

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes = b"", mime: str = ""
    ) -> Respuesta:
        self.pedidos.append(instruccion)
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return Respuesta(respuesta, True, 7)


def _valor(nombre: str, **campos: Any) -> dict[str, Any]:
    return {"nombre": nombre, "clase": "valor", "origen": "usuario", "confianza": 0.9} | campos


def _propuesta(n: str, titulo: str, *valores: dict[str, Any], **campos: Any) -> dict[str, Any]:
    return {"id": n, "titulo": titulo, "valores": list(valores)} | campos


def _organizar(repo: Repositorio, ia: IAFalsa) -> CanalFalso:
    canal = CanalFalso()
    organizador = Organizador(repo, ia, canal, RelojFalso(), "modelo-x")
    asyncio.run(organizador.procesar_pendientes())
    return canal


def test_rqf16_cada_archivo_queda_con_titulo_fecha_y_temas_y_se_avisa() -> None:
    julio = {"valor": "2026-07-12", "precision": "dia", "origen": "usuario"}
    ia = IAFalsa(
        {
            "elementos": [
                _propuesta("n1", "Taller de lectura", _valor("castellano"), fecha=julio),
                _propuesta("n2", "Acta del taller", _valor("castellano"), fecha=julio),
            ]
        }
    )
    repo = Repositorio(FOTO, ACTA)
    canal = _organizar(repo, ia)
    assert repo.registro is not None
    foto, acta = repo.registro.fichas
    assert (foto.titulo, foto.titulo_origen) == ("Taller de lectura", "ia")
    assert (foto.fecha, foto.precision, foto.fecha_origen) == (date(2026, 7, 12), "dia", "usuario")
    assert "img_001" in foto.llano and "taller de lectura" in foto.llano
    assert repo.registro.entidades == ()  # RQF-17: «castellano» ya existía
    assert [a.entidad for a, _ in foto.valores] == [CASTELLANO]
    assert [t for _, t in acta.valores] == ["pertenece_a"]
    assert repo.usos == [("modelo-x", "organizar", 7)]
    [aviso] = [texto for _, texto in canal.nuevos]
    assert "Organizado" in aviso and "Taller de lectura" in aviso
    assert "Asignatura: Castellano" in aviso and "12 jul 2026" in aviso


def test_el_pedido_lleva_el_proposito_lo_dicho_y_el_catalogo() -> None:
    ia = IAFalsa({"elementos": [_propuesta("n1", "Foto")]})
    _organizar(Repositorio(FOTO), ia)
    [pedido] = ia.pedidos
    for parte in ("Clases del colegio", "12 de julio, castellano", "Castellano", "Asignatura"):
        assert parte in pedido
    assert "Niños leyendo en el aula" in pedido and str(CASTELLANO.id) not in pedido


def test_adr015_un_origen_que_no_se_puede_comprobar_queda_como_inferido() -> None:
    mentira = _valor("Urgente", dimension="Prioridad")  # dice «usuario», pero nadie lo dijo
    repo = Repositorio(ACTA)
    _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Acta", mentira)]}))
    assert repo.registro is not None
    [(asignado, _)] = repo.registro.fichas[0].valores
    assert asignado.estado == "propuesta" and repo.registro.dimensiones == ()


def test_lo_que_la_ia_no_menciona_queda_con_su_nombre_y_la_fecha_de_envio() -> None:
    repo = Repositorio(FOTO, ACTA)
    _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Lectura")]}))
    assert repo.registro is not None
    acta = repo.registro.fichas[1]
    assert (acta.titulo, acta.titulo_origen) == ("acta v2.pdf", "nombre")
    assert (acta.fecha, acta.precision, acta.fecha_origen) == (ENVIADO, "dia", "envio")


def test_ds10_en_un_espacio_sensible_nada_sale_y_queda_por_su_nombre() -> None:
    repo, ia = Repositorio(FOTO, sensible=True), IAFalsa()
    canal = _organizar(repo, ia)
    assert ia.pedidos == [] and canal.nuevos == []
    assert repo.registro is not None and repo.registro.fichas[0].titulo == "IMG_001.jpg"


def test_si_el_espacio_se_vuelve_sensible_antes_de_enviar_no_se_envia() -> None:
    repo, ia = Repositorio(FOTO), IAFalsa()
    repo.puede = False
    _organizar(repo, ia)
    assert ia.pedidos == [] and repo.registro is not None


def test_un_fallo_temporal_se_reintenta() -> None:
    repo = Repositorio(FOTO)
    _organizar(repo, IAFalsa(ErrorDeIA("cupo", temporal=True)))
    assert repo.reintentos == ["cupo"] and repo.registro is None


def test_una_respuesta_inservible_se_reintenta_y_al_final_queda_por_su_nombre() -> None:
    repo = Repositorio(FOTO)
    _organizar(repo, IAFalsa({"otra": "cosa"}))
    assert repo.reintentos == ["respuesta incompleta"]
    repo = Repositorio(FOTO, intentos=3)
    _organizar(repo, IAFalsa({"otra": "cosa"}))
    assert repo.registro is not None and repo.registro.fichas[0].titulo == "IMG_001.jpg"


def test_un_contexto_que_tumba_todo_no_se_reintenta_para_siempre() -> None:
    repo = Repositorio(FOTO, intentos=INTENTOS_MAXIMOS + 1)
    _organizar(repo, IAFalsa())
    assert repo.cerrados == [("fallida", "demasiados intentos")]


def test_muchos_archivos_van_por_tandas_sin_repetir_entidades() -> None:
    piezas = tuple(Pieza(uuid7(), "foto", f"f{n}.jpg", "aula", "", ENVIADO) for n in range(30))
    taller = _valor("Taller", clase="acontecimiento")
    respuestas = [
        {"elementos": [_propuesta(f"n{n}", "Foto", taller) for n in tanda]}
        for tanda in (range(1, 26), range(26, 31))
    ]
    repo, ia = Repositorio(*piezas), IAFalsa(*respuestas)
    repo.material_ = Material("x", ("el taller",), piezas)
    _organizar(repo, ia)
    assert len(ia.pedidos) == 2 and repo.registro is not None
    assert len(repo.registro.fichas) == 30 and len(repo.registro.entidades) == 1
    assert {t for f in repo.registro.fichas for _, t in f.valores} == {"es_evidencia_de"}


def test_un_contexto_sin_archivos_se_da_por_hecho_sin_avisar() -> None:
    repo, ia = Repositorio(), IAFalsa()
    canal = _organizar(repo, ia)
    assert ia.pedidos == [] and canal.nuevos == []
    assert repo.registro is not None and repo.registro.fichas == ()


def test_el_catalogo_grande_se_recorta_a_lo_que_toca() -> None:
    otras = tuple(Entidad(uuid7(), f"Tema {n}", None, "valor") for n in range(400))
    ana = Entidad(uuid7(), "Ana Ficticia", None, "persona")
    repo = Repositorio(FOTO)
    repo.del_espacio = Catalogo((), (*otras, ana))
    repo.material_ = Material("x", ("con Ana Ficticia",), (FOTO,))
    ia = IAFalsa({"elementos": []})
    _organizar(repo, ia)
    enviado = json.loads(ia.pedidos[0].split("\n<material>\n")[1].split("\n</material>")[0])
    nombres = [e["nombre"] for e in enviado["entidades"]]
    assert len(nombres) == 150 and nombres[0] == "Ana Ficticia"


def test_la_espera_entre_reintentos_crece() -> None:
    from rag.aplicacion.organizacion import ESPERAS

    assert list(ESPERAS) == sorted(ESPERAS) and ESPERAS[0] >= timedelta(minutes=1)


def test_un_nombre_de_archivo_no_se_vuelve_un_tema() -> None:
    repo = Repositorio(ACTA)
    basura = _valor("acta v2.pdf", clase="documento", origen="documento")
    _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Acta", basura)]}))
    assert repo.registro is not None and repo.registro.entidades == ()


def test_un_tema_que_ya_existia_solo_se_asigna_si_el_envio_lo_menciona() -> None:
    copiado = _valor("Castellano", origen="usuario")  # el modelo lo copió del catálogo
    repo = Repositorio(FOTO)
    repo.material_ = Material("x", ("salida al museo",), (FOTO,))
    nuevo = _valor("Salida al museo", clase="acontecimiento")
    _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Museo", copiado, nuevo)]}))
    assert repo.registro is not None
    assert [a.entidad.nombre for a, _ in repo.registro.fichas[0].valores] == ["Salida al museo"]


def test_mencionarlo_con_otra_terminacion_tambien_cuenta() -> None:
    repo = Repositorio(FOTO)
    repo.material_ = Material("x", ("clase de lengua castellana",), (FOTO,))
    _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Clase", _valor("Castellano"))]}))
    assert repo.registro is not None
    assert [a.entidad for a, _ in repo.registro.fichas[0].valores] == [CASTELLANO]


def test_lo_de_otro_archivo_del_envio_no_se_hereda_si_el_propio_dice_otra_cosa() -> None:
    choco = Entidad(uuid7(), "Torta de chocolate", None, "valor")
    uno = Pieza(uuid7(), "documento", "a.docx", "Receta", "torta de chocolate", ENVIADO)
    dos = Pieza(uuid7(), "documento", "b.docx", "Receta", "torta de vainilla", ENVIADO)
    repo = Repositorio(uno, dos)
    repo.del_espacio = Catalogo((), (choco,))
    repo.material_ = Material("x", (), (uno, dos))
    valor = _valor("Torta de chocolate", origen="documento")
    _organizar(
        repo,
        IAFalsa({"elementos": [_propuesta("n1", "A", valor), _propuesta("n2", "B", valor)]}),
    )
    assert repo.registro is not None
    assert [len(f.valores) for f in repo.registro.fichas] == [1, 0]


def test_rqf18_solo_una_pregunta_va_con_el_aviso() -> None:
    otro = Entidad(uuid7(), "Ana Ficticia", None, "persona")
    repo = Repositorio(FOTO, ACTA)
    repo.del_espacio = Catalogo((ASIGNATURA,), (CASTELLANO, otro))
    repo.material_ = Material("x", ("lengua castellana con Ana",), (FOTO, ACTA))
    valores = (_valor("Lengua castellana"), _valor("Ana", clase="persona"))
    propuestas = [_propuesta(n, "T", *valores) for n in ("n1", "n2")]
    canal = _organizar(repo, IAFalsa({"elementos": propuestas}))
    assert repo.registro is not None
    assert [p.dicho for p in repo.registro.preguntas] == ["Lengua castellana", "Ana"]
    assert repo.registro.preguntas[0].elementos == (FOTO.archivo_id, ACTA.archivo_id)
    [(_, aviso)] = canal.nuevos
    assert aviso.count("❓") == 1 and "1 más en /pendientes" in aviso
    assert any(b.startswith("preg:s:") for b in canal.botones["100"])


def test_rnf31_a_quien_ya_no_esta_en_el_espacio_no_se_le_avisa() -> None:
    repo = Repositorio(FOTO)
    repo.puede_avisarse = False
    canal = _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Foto")]}))
    assert repo.registro is not None and canal.nuevos == []


PLAN = DocumentoPrevio(uuid7(), "Plan de la unidad 2", "plan_u2.pdf", frozenset({CASTELLANO.id}))
PREVIO = DatoPrevio(
    uuid7(),
    PLAN.elemento,
    "evaluación unidad 2",
    "fecha",
    "2026-08-15",
    "documento",
    frozenset({CASTELLANO.id}),
)
EVALUACION = {"asunto": "Evaluación unidad 2", "atributo": "fecha", "valor": "2026-08-22"}


def _con_previos(pieza: Pieza, titulo: str, *dicho: str) -> tuple[Repositorio, CanalFalso]:
    repo = Repositorio(pieza)
    repo.material_ = Material("x", ("castellano", *dicho), (pieza,))  # el tema, mencionado
    repo.previos = Previos((PLAN,), (PREVIO,))
    propuesta = _propuesta("n1", titulo, _valor("Castellano"), datos=[EVALUACION])
    return repo, _organizar(repo, IAFalsa({"elementos": [propuesta]}))


def test_rqf20_un_dato_distinto_de_otra_fuente_queda_en_contradiccion_y_se_pregunta() -> None:
    repo, canal = _con_previos(ACTA, "Circular de evaluación")
    assert repo.registro is not None
    [nuevo] = repo.registro.fichas[0].datos
    assert (nuevo.vigencia, nuevo.contradice, nuevo.origen) == (
        "en_contradiccion",
        (PREVIO.id,),
        "documento",
    )
    [pregunta] = repo.registro.preguntas
    assert (pregunta.tipo, pregunta.antes, pregunta.dicho, pregunta.objetivo, pregunta.nuevo) == (
        "contradiccion",
        "2026-08-15",
        "2026-08-22",
        PREVIO.id,
        nuevo.id,
    )
    [(_, aviso)] = canal.nuevos
    assert "15 ago 2026" in aviso and "22 ago 2026" in aviso and "¿Cuál vale?" in aviso


def test_rqf19_una_version_probable_se_pregunta_antes_que_nada() -> None:
    repo, canal = _con_previos(ACTA, "Plan corregido de la unidad 2")
    assert repo.registro is not None
    version, contradiccion = repo.registro.preguntas
    assert (version.tipo, version.objetivo, contradiccion.tipo) == (
        "version",
        PLAN.elemento,
        "contradiccion",
    )
    assert repo.registro.fichas[0].version_de is None
    assert "versión nueva de «Plan de la unidad 2»" in canal.nuevos[0][1]


def test_rqf19_si_la_persona_lo_dice_se_registra_y_el_dato_cambia_sin_preguntar() -> None:
    repo, canal = _con_previos(ACTA, "Plan de la unidad 2", "esta es la versión corregida")
    assert repo.registro is not None
    [ficha] = repo.registro.fichas
    [nuevo] = ficha.datos
    assert ficha.version_de == PLAN.elemento and repo.registro.preguntas == ()
    assert (nuevo.vigencia, nuevo.sustituye) == ("vigente", (PREVIO.id,))
    [(_, aviso)] = canal.nuevos
    assert "versión nueva" in aviso and "15 ago 2026 → 22 ago 2026" in aviso


def test_ac11_lo_dicho_en_una_nota_sustituye_sin_preguntar() -> None:
    nota = Pieza(uuid7(), "nota", "nota.txt", "", "la evaluación quedó para el 22", ENVIADO)
    repo, _ = _con_previos(nota, "Cambio de fecha")
    assert repo.registro is not None
    [nuevo] = repo.registro.fichas[0].datos
    assert (nuevo.origen, nuevo.sustituye) == ("usuario", (PREVIO.id,))
    assert repo.registro.preguntas == ()


def test_el_pedido_pide_los_datos_que_pueden_cambiar() -> None:
    ia = IAFalsa({"elementos": [_propuesta("n1", "Foto")]})
    _organizar(Repositorio(FOTO), ia)
    assert '"datos"' in ia.pedidos[0] and "plazo" in ia.pedidos[0]


class ComoLaBase(Repositorio):
    """La base solo da por dichas las notas de los archivos que de verdad son nuevos."""

    async def registrar(
        self, contexto: Contexto, aplicar: Callable[[Catalogo, Previos], Registro]
    ) -> Registro | None:
        hecho = await super().registrar(contexto, aplicar)
        assert hecho is not None
        return replace(hecho, notas=tuple(n for f in hecho.fichas for n in f.notas))


def test_rqf22_se_avisa_la_vez_que_algo_pasa_a_preguntarse() -> None:
    repo = ComoLaBase(Pieza(uuid7(), "documento", "plan.docx", "", "", ENVIADO))
    repo.previos = Previos(recien=("fecha",))
    canal = _organizar(repo, IAFalsa({"elementos": [_propuesta("n1", "Plan")]}))
    assert "desde ahora te las pregunto" in canal.textos("100")[-1]


def test_rqf84_una_nota_solo_describe_archivos_que_llegaron_antes() -> None:
    piezas = tuple(
        Pieza(uuid7(), tipo, nombre, "", texto, date(2026, 12, 14))
        for tipo, nombre, texto in (
            ("foto", "a.jpg", ""),
            ("nota", "n.txt", "riego"),
            ("foto", "b.jpg", ""),
        )
    )
    material = Material("", (), piezas, ())
    respuesta = {"elementos": [{"id": "n2", "describe": ["n1", "n2", "n3", "n9", 4]}]}
    assert _descripciones(respuesta, material) == {"n2": ("n1",)}
    ajena = {"elementos": [{"id": "n1", "describe": ["n2"]}, "x", {"id": "n2", "describe": "n1"}]}
    assert _descripciones(ajena, material) == {} and _descripciones([], material) == {}


def test_rqf14_un_aviso_que_no_se_entrega_queda_anotado(caplog: pytest.LogCaptureFixture) -> None:
    repo, canal = Repositorio(FOTO), CanalFalso()
    canal.sin_entrega = {"100"}
    ia = IAFalsa({"elementos": [_propuesta("n1", "Taller de lectura")]})
    organizador = Organizador(repo, ia, canal, RelojFalso(), "modelo-x")
    asyncio.run(organizador.procesar_pendientes())
    [anotado] = [r for r in caplog.records if r.message == "aviso_no_entregado"]
    assert anotado.__dict__["motivo"] == "sin entrega"
    assert repo.registro is not None and repo.reintentos == []  # lo organizado queda
