"""RQF-28: «Mis archivos» navega también por tema."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid7

from rag.aplicacion.pantallas_archivos import PantallasDeArchivos
from rag.dominio.archivo import Guardado
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")
CASTELLANO, TALLER = uuid7(), uuid7()


def _guardado(nombre: str) -> Guardado:
    return Guardado(uuid7(), nombre, "documento", datetime(2026, 7, 1, 12, tzinfo=UTC), "Ana")


def _tocar(dato: str, con_temas: bool = True) -> CanalFalso:
    catalogo, canal = CatalogoFalso(), CanalFalso()
    archivos = [_guardado(f"d{n}.pdf") for n in range(7)]
    catalogo.guardados[PERSONA.espacio_id] = archivos
    if con_temas:
        catalogo.temas_ = {a.archivo_id: {CASTELLANO} for a in archivos}
        catalogo.temas_[archivos[0].archivo_id] = {CASTELLANO, TALLER}
        catalogo.llamados = {CASTELLANO: "Castellano", TALLER: "Taller"}
    pantallas = PantallasDeArchivos(catalogo, canal, RelojFalso())
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", datetime.now(UTC))
    asyncio.run(pantallas.toque(PERSONA, mensaje, "arc", dato))
    return canal


def test_los_temas_salen_del_mas_usado_al_menos_con_su_cuenta() -> None:
    canal = _tocar("temas:0")
    assert canal.botones["100"][:2] == [f"arc:tema:{CASTELLANO.hex}:0", f"arc:tema:{TALLER.hex}:0"]


def test_un_tema_lista_lo_suyo_por_paginas() -> None:
    canal = _tocar(f"tema:{CASTELLANO.hex}:1")
    assert "Castellano" in canal.nuevos[0][1] and "7" in canal.nuevos[0][1]
    assert len([b for b in canal.botones["100"] if b.startswith("ver:")]) == 2


def test_sin_temas_o_con_un_dato_ajeno_se_vuelve_al_resumen() -> None:
    for dato, con in (("temas:0", False), ("tema:zz:0", True), (f"tema:{uuid7().hex}:0", True)):
        assert "Mis archivos" in _tocar(dato, con).nuevos[0][1], dato


def test_el_resumen_ofrece_navegar_por_tema() -> None:
    assert "arc:temas:0" in _tocar("res").botones["100"]
