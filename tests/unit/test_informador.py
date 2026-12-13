"""RQF-31, RQF-33, RQF-34: el informe sale verificado, citado y abre."""

import asyncio
import json
import re
import struct
import zlib
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID, uuid7

from docx import Document

from rag.adaptadores.documentos import Word
from rag.aplicacion.informador import Informador
from rag.aplicacion.pantallas_informes import PantallasDeInformes
from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.plantillas import Plantillas
from rag.dominio.archivo import Guardado
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.informe import Fuente
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.puertos.ia import ErrorDeIA, Respuesta
from rag.puertos.informes import Encargo, Material
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")
PLAN = Fuente("f1", uuid7(), "Plan", date(2026, 7, 12), "plan.pdf", "Evaluación el 22 de agosto.")
FOTO = Fuente("f2", uuid7(), "Foto", date(2026, 7, 12), "a.png", "Estudiantes leyendo.")
CHOQUE = Afirmacion("evaluación", "fecha", "2026-08-22", "en_contradiccion", PLAN.archivo_id, "")


def _trozo(tipo: bytes, datos: bytes) -> bytes:
    cuerpo = tipo + datos
    return struct.pack(">I", len(datos)) + cuerpo + struct.pack(">I", zlib.crc32(cuerpo))


# Un PNG de 1x1.
PNG = (
    b"\x89PNG\r\n\x1a\n"
    + _trozo(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    + _trozo(b"IDAT", zlib.compress(b"\x00\x00\x00\x00"))
    + _trozo(b"IEND", b"")
)


def _borrador(*parrafos: tuple[str, str]) -> Respuesta:
    cuerpo = [{"texto": t, "fuentes": [f]} for t, f in parrafos]
    datos = {"titulo": "Informe de julio", "secciones": [{"titulo": "A", "parrafos": cuerpo}]}
    return Respuesta(datos, True, 10)


class IA:
    def __init__(self, *respuestas: Respuesta | ErrorDeIA) -> None:
        self.respuestas = list(respuestas)
        self.pedidos: list[str] = []

    async def generar(
        self, instruccion: str, modelo: str, datos: bytes = b"", mime: str = ""
    ) -> Respuesta:
        self.pedidos.append(instruccion)
        dada = self.respuestas.pop(0)
        if isinstance(dada, ErrorDeIA):
            raise dada
        return dada


class Repo:
    def __init__(self, material: Material, intentos: int = 1) -> None:
        self.pendiente: Encargo | None = Encargo(
            uuid7(), PERSONA.espacio_id, "100", "informe de julio", (), intentos
        )
        self.dado = material
        self.sensible = False
        self.dentro = True
        self.fallado = False
        self.reintentos: list[datetime] = []
        self.hecho: tuple[str, list[UUID]] | None = None
        self.encargos: list[tuple[str, list[UUID]]] = []
        self.registrados: list[dict[str, Any]] = []

    async def permitido(self, espacio_id: UUID) -> bool:
        return not self.sensible

    async def frenada(self, espacio_id: UUID) -> bool:
        return False

    async def encargar(
        self, persona: Persona, conversacion: str, pedido: str, archivos: Sequence[UUID]
    ) -> None:
        self.encargos.append((pedido, list(archivos)))

    async def tomar(self, ahora: datetime) -> Encargo | None:
        dado, self.pendiente = self.pendiente, None
        return dado

    async def puede_recibir(self, encargo: Encargo) -> bool:
        return self.dentro

    async def material(self, encargo: Encargo) -> Material:
        return self.dado

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def terminar(
        self, encargo: Encargo, titulo: str, modelo: str, citados: Sequence[UUID], contenido: str
    ) -> None:
        self.hecho = titulo, list(citados)
        self.registrados.append(json.loads(contenido))

    async def fallar(self, encargo: Encargo) -> None:
        self.fallado = True

    async def reintentar(self, encargo: Encargo, cuando: datetime) -> None:
        self.reintentos.append(cuando)

    async def proxima(self) -> datetime | None:
        return None

    async def citados(self, persona: Persona, resultado_id: UUID) -> list[UUID]:
        return [PLAN.archivo_id]


class Originales:
    async def recuperar(self, espacio_id: UUID, archivo_id: UUID, destino: Path) -> None:
        destino.write_bytes(PNG)


def _texto_del_pdf(contenido: bytes) -> str:
    """Lo escrito en las páginas, sin más lector que la biblioteca estándar."""
    trozos = []
    for flujo in re.findall(rb"stream\n(.*?)\nendstream", contenido, re.DOTALL):
        with suppress(zlib.error):
            trozos.append(zlib.decompress(flujo).decode("cp1252", "replace"))
    return "\n".join(trozos)


async def _sin_fuentes(persona: Persona, ids: Sequence[UUID]) -> list[Fuente]:
    return []


class SinArchivos:
    async def listar(self, persona: Persona) -> list[Guardado]:
        return []


PLANTILLAS = Plantillas(SinArchivos(), _sin_fuentes)  # type: ignore[arg-type]


def _hacer(
    repo: Repo, ia: IA, pedido: str = "", plantillas: Plantillas | None = None
) -> CanalFalso:
    canal = CanalFalso()
    if pedido and repo.pendiente:
        repo.pendiente = replace(repo.pendiente, pedido=pedido)
    informador = Informador(repo, ia, Word(), Originales(), canal, RelojFalso(), "m", plantillas)
    asyncio.run(informador.procesar_pendientes())
    return canal


def _texto_de(contenido: bytes) -> str:
    return "\n".join(p.text for p in Document(BytesIO(contenido)).paragraphs)


def test_rqf33_el_word_cita_sus_fuentes_con_fotos_y_advertencias() -> None:
    repo = Repo(Material((PLAN, FOTO), (CHOQUE,)))
    ia = IA(
        _borrador(("Los estudiantes leen.", "f2"), ("La evaluación es el 22 de agosto.", "f1")),
        Respuesta({"sin_apoyo": []}, True, 5),
    )
    canal = _hacer(repo, ia)
    (_, nombre, contenido), _ = canal.entregados
    texto = _texto_de(contenido)
    assert nombre == "Informe-de-julio.docx"
    assert "Los estudiantes leen. [1]" in texto and "22 de agosto. [2]" in texto
    assert "[2] Plan · 12 jul 2026 · plan.pdf" in texto and "no coinciden" in texto
    assert len(Document(BytesIO(contenido)).inline_shapes) == 1
    assert repo.hecho == ("Informe de julio", [FOTO.archivo_id, PLAN.archivo_id])
    assert any(b.startswith("inf:") for b in canal.botones["100"])


def test_rqf34_lo_que_el_verificador_no_apoya_no_sale_y_se_dice() -> None:
    repo = Repo(Material((PLAN, FOTO), ()))
    ia = IA(
        _borrador(("Los estudiantes leen.", "f2"), ("Fue un éxito.", "f1")),
        Respuesta({"sin_apoyo": [2]}, True, 5),
    )
    canal = _hacer(repo, ia)
    (_, _, contenido), _ = canal.entregados
    assert "éxito" not in _texto_de(contenido)
    assert repo.hecho is not None and repo.hecho[1] == [FOTO.archivo_id]


def test_sin_cupo_se_reintenta_y_al_final_se_avisa() -> None:
    error = ErrorDeIA("429", temporal=True)
    repo = Repo(Material((PLAN,), ()))
    assert _hacer(repo, IA(error)).entregados == [] and repo.reintentos and not repo.fallado
    agotado = Repo(Material((PLAN,), ()), intentos=5)
    canal = _hacer(agotado, IA(error))
    assert agotado.fallado and "No hice el informe" in canal.nuevos[0][1]


def test_sin_verificacion_no_se_entrega() -> None:
    repo = Repo(Material((PLAN,), ()))
    ia = IA(_borrador(("La evaluación es el 22 de agosto.", "f1")), Respuesta({}, True, 1))
    assert _hacer(repo, ia).entregados == [] and repo.reintentos


def test_ds10_en_sensible_nada_va_a_la_ia_y_a_quien_salio_no_se_le_habla() -> None:
    repo, ia = Repo(Material((PLAN,), ())), IA()
    repo.sensible = True
    assert "sensible" in _hacer(repo, ia).nuevos[0][1] and ia.pedidos == []
    fuera = Repo(Material((PLAN,), ()))
    fuera.dentro = False
    assert _hacer(fuera, ia).nuevos == [] and fuera.fallado


def _pedir(texto: str, cuantos: int, sensible: bool = False) -> tuple[Repo, CanalFalso, bool]:
    repo, canal = Repo(Material((), ())), CanalFalso()
    repo.sensible = sensible
    hallados = [
        Guardado(uuid7(), f"{n}.pdf", "documento", datetime(2026, 7, 1, tzinfo=UTC), "Ana")
        for n in range(cuantos)
    ]

    async def hallar(persona: Persona, tema: str) -> list[Guardado]:
        return hallados

    paquete = PantallasDePaquete(CatalogoFalso(), Originales(), canal)
    pantallas = PantallasDeInformes(repo, hallar, paquete, canal, CatalogoFalso(), Word())
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, texto, datetime.now(UTC))
    atendido = asyncio.run(pantallas.pedir(PERSONA, mensaje, texto))
    return repo, canal, atendido


def test_un_encargo_queda_en_cola_con_lo_hallado() -> None:
    repo, canal, atendido = _pedir("hazme el informe de julio", 3)
    assert atendido and len(repo.encargos[0][1]) == 3 and "Preparo" in canal.nuevos[0][1]


def test_lo_que_no_se_puede_encargar_se_explica() -> None:
    for texto, cuantos, sensible, dicho in (
        ("hazme un informe", 3, False, "¿De qué?"),
        ("informe de julio", 0, False, "No encontré"),
        ("informe de julio", 31, False, "demasiados"),
        ("informe de julio", 2, True, "sensible"),
    ):
        repo, canal, atendido = _pedir(texto, cuantos, sensible)
        assert atendido and repo.encargos == [] and dicho in canal.nuevos[0][1], texto
    assert _pedir("las fotos de julio", 3)[2] is False


def test_rqf31_tambien_sale_en_pdf_con_las_mismas_citas() -> None:
    repo = Repo(Material((PLAN, FOTO), (CHOQUE,)))
    ia = IA(
        _borrador(("Los niños leen «el río» — y preguntan 😀.", "f2")),
        Respuesta({"sin_apoyo": []}, True, 5),
    )
    canal = _hacer(repo, ia)
    _, (_, nombre, contenido) = canal.entregados
    assert nombre == "Informe-de-julio.pdf" and contenido.startswith(b"%PDF")
    texto = _texto_del_pdf(contenido)
    assert "Los niños leen «el río» —" in texto and "[1]" in texto
    assert "Fuentes" in texto and "a.png" in texto


def test_rqf32_el_redactor_sigue_la_plantilla_y_queda_su_version() -> None:
    repo = Repo(Material((PLAN, FOTO), ()))
    ia = IA(_borrador(("Hubo tres talleres.", "f1")), Respuesta({"sin_apoyo": []}, True, 5))
    _hacer(repo, ia, "informe de julio con la plantilla resumen", PLANTILLAS)
    assert "Resumen ejecutivo" in ia.pedidos[0] and "«formato»" in ia.pedidos[0]
    assert "Resumen ejecutivo" not in ia.pedidos[1]  # la verificación no cambia
    [registrado] = repo.registrados
    assert registrado["plantilla"] == {"nombre": "resumen", "version": "1"}
