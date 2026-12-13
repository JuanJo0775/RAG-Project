"""RQF-31, RQF-35, RQF-36: paquete con índice, tabla en Excel y aviso de fuentes cambiadas."""

import asyncio
import csv
import hashlib
import zipfile
from datetime import UTC, date, datetime
from io import BytesIO, StringIO
from uuid import uuid7

from openpyxl import load_workbook  # type: ignore[import-untyped]

from rag.adaptadores.documentos import Word
from rag.aplicacion.pantallas_informes import PantallasDeInformes
from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.paquete_de_informe import celda
from rag.dominio.archivo import Guardado
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.informe import pide_tabla
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.puertos.ia import Respuesta
from rag.puertos.informes import Material
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso
from tests.unit.test_informador import FOTO, IA, PLAN, PNG, Originales, Repo, _borrador, _hacer

PERSONA = Persona(uuid7(), uuid7(), "administrador")


def test_rqf35_con_evidencias_va_un_paquete_con_indice_y_huellas() -> None:
    repo = Repo(Material((PLAN, FOTO), ()))
    assert repo.pendiente is not None
    repo.pendiente = type(repo.pendiente)(
        **{**repo.pendiente.__dict__, "pedido": "informe de julio con evidencias"}
    )
    ia = IA(
        _borrador(("Los estudiantes leen.", "f2"), ("La evaluación es el 22 de agosto.", "f1")),
        Respuesta({"sin_apoyo": []}, True, 5),
    )
    canal = _hacer(repo, ia)
    _, _, (_, nombre, contenido) = canal.entregados
    assert nombre.endswith(".zip")
    with zipfile.ZipFile(BytesIO(contenido)) as z:
        dentro = z.namelist()
        filas = list(csv.DictReader(StringIO(z.read("indice.csv").decode("utf-8-sig"))))
    assert "Informe-de-julio.docx" in dentro and "Informe-de-julio.pdf" in dentro
    assert "evidencias/2026-07-12_a.png" in dentro and "fuentes/2026-07-12_plan.pdf" in dentro
    assert [f["citado_como"] for f in filas] == ["[1]", "[2]"]
    assert filas[0]["huella"] == hashlib.sha256(PNG).hexdigest()


def test_se_reconoce_el_encargo_de_una_tabla() -> None:
    assert pide_tabla("hazme la tabla de julio") == "de julio"
    assert pide_tabla("genera un excel del taller") == "del taller"
    assert pide_tabla("necesito un consolidado en excel de castellano") == "de castellano"
    for no in ("la tabla de julio", "excel de notas", "busca la tabla"):
        assert pide_tabla(no) is None, no


def _guardado(nombre: str, anterior: bool = False) -> Guardado:
    return Guardado(
        uuid7(), nombre, "documento", datetime(2026, 7, 1, 12, tzinfo=UTC), "Ana",
        acontecio=date(2026, 7, 12), precision="dia", anterior=anterior,
    )  # fmt: skip


def _pantallas(
    *guardados: Guardado,
) -> tuple[PantallasDeInformes, CatalogoFalso, CanalFalso, Repo]:
    catalogo, canal, repo = CatalogoFalso(), CanalFalso(), Repo(Material((), ()))
    catalogo.guardados[PERSONA.espacio_id] = list(guardados)

    async def hallar(persona: Persona, tema: str) -> list[Guardado]:
        return list(guardados)

    paquete = PantallasDePaquete(catalogo, Originales(), canal)
    pantallas = PantallasDeInformes(repo, hallar, paquete, canal, catalogo, Word())
    return pantallas, catalogo, canal, repo


def _mensaje(texto: str = "") -> Mensaje:
    return Mensaje("telegram", "100", "1", "100", "Ana", True, texto, datetime.now(UTC))


def test_rqf31_la_tabla_sale_en_excel_sin_formulas() -> None:
    archivo = _guardado("=HYPERLINK(1).pdf")
    pantallas, catalogo, canal, _ = _pantallas(archivo)
    catalogo.datos = [
        Afirmacion("evaluación", "fecha", "2026-08-22", "vigente", archivo.archivo_id, "Plan")
    ]
    assert asyncio.run(pantallas.pedir(PERSONA, _mensaje(), "hazme la tabla de julio"))
    [(_, nombre, contenido)] = canal.entregados
    libro = load_workbook(BytesIO(contenido))
    assert nombre.endswith(".xlsx") and libro.sheetnames == ["Archivos", "Datos"]
    celda = libro["Archivos"]["B2"]
    assert celda.value == "=HYPERLINK(1).pdf" and celda.data_type == "s"
    assert libro["Datos"]["C2"].value == "22 ago 2026"


def test_rqf36_al_pedir_los_originales_se_avisa_si_algo_cambio() -> None:
    viejo = _guardado("plan.pdf", anterior=True)
    pantallas, catalogo, canal, repo = _pantallas(viejo)

    async def citados(persona: Persona, resultado_id: object) -> list[object]:
        return [viejo.archivo_id]

    repo.citados = citados  # type: ignore[method-assign, assignment]
    assert asyncio.run(pantallas.toque(PERSONA, _mensaje(), "inf", uuid7().hex))
    assert any("cambi" in texto for _, texto in canal.nuevos)


def test_nada_del_indice_puede_abrirse_como_formula() -> None:
    for titulo in ("=1+1", "  =1+1", "\t@SUMA(A1)", "\r\n-2", "acta;=1+1"):
        limpia = celda(titulo)
        assert not limpia.startswith(("=", "+", "-", "@", " ", "\t", "\r")), repr(titulo)
        assert ";" not in limpia and "\n" not in limpia
    assert celda("Acta de julio") == "Acta de julio"
