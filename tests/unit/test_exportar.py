"""RQF-47: exportar los datos estructurados del espacio en JSON Lines."""

import asyncio
import io
import json
import zipfile
from datetime import UTC, datetime
from uuid import uuid7

from rag.aplicacion.pantallas_exportar import PantallasDeExportacion
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from tests.unit.dobles_canal import CanalFalso

ADMIN = Persona(uuid7(), uuid7(), "administrador")
INVITADO = Persona(uuid7(), ADMIN.espacio_id, "miembro")


class Datos:
    async def filas(self, persona: Persona) -> dict[str, list[str]]:
        return {"elemento": ['{"titulo": "Acta"}', '{"titulo": "Plan"}'], "entidad": []}


def _pedir(persona: Persona) -> CanalFalso:
    canal = CanalFalso()
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "/exportar", datetime.now(UTC))
    assert asyncio.run(PantallasDeExportacion(Datos(), canal).orden(persona, mensaje, "/exportar"))
    return canal


def test_rqf47_un_zip_con_un_jsonl_por_tabla() -> None:
    [(_, nombre, contenido)] = _pedir(ADMIN).entregados
    assert nombre == "datos-del-espacio.zip"
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        assert z.namelist() == ["elemento.jsonl", "entidad.jsonl"]
        lineas = z.read("elemento.jsonl").decode().splitlines()
    assert [json.loads(x)["titulo"] for x in lineas] == ["Acta", "Plan"]


def test_rqf47_solo_la_administracion_del_espacio_exporta() -> None:
    canal = _pedir(INVITADO)
    assert canal.entregados == [] and "administración" in canal.textos("100")[0]
