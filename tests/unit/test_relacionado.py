"""RQF-20, RQF-24, RQF-27: desde un archivo, su historial (R5) y lo relacionado (R3)."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid7

import httpx
import pytest

from rag.adaptadores.telegram import CanalTelegram
from rag.aplicacion.pantallas_archivos import PantallasDeArchivos
from rag.aplicacion.pantallas_relacionado import PantallasDeRelacionado
from rag.dominio.archivo import Guardado
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.mensaje import Boton, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.relacionado import pide_relacion
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")
TALLER, ANA = uuid7(), uuid7()


def _guardado(nombre: str, dia: int, anterior: bool = False) -> Guardado:
    llego = datetime(2026, 7, dia, 12, tzinfo=UTC)
    return Guardado(uuid7(), nombre, "documento", llego, "Ana", anterior=anterior)


def _montar() -> tuple[CatalogoFalso, list[Guardado]]:
    catalogo = CatalogoFalso()
    viejo, nuevo = _guardado("plan-v1.pdf", 1, anterior=True), _guardado("plan-v2.pdf", 8)
    foto, otro = _guardado("foto.pdf", 9), _guardado("suelto.pdf", 10)
    todos = [otro, foto, nuevo, viejo]
    catalogo.guardados[PERSONA.espacio_id] = todos
    catalogo.cadenas = {viejo.archivo_id: [nuevo.archivo_id], nuevo.archivo_id: [viejo.archivo_id]}
    catalogo.temas_ = {nuevo.archivo_id: {TALLER, ANA}, foto.archivo_id: {TALLER}}
    catalogo.llamados = {TALLER: "Taller de cuento", ANA: "Ana"}
    catalogo.datos = [
        Afirmacion("unidad 2", "fecha", "10 de julio", "sustituida", viejo.archivo_id, "Plan v1"),
        Afirmacion("unidad 2", "fecha", "17 de julio", "vigente", nuevo.archivo_id, "Plan v2"),
        Afirmacion("taller", "lugar", "salón 3", "vigente", foto.archivo_id, "Foto"),
    ]
    return catalogo, todos


def _tocar(catalogo: CatalogoFalso, que: str, archivo: UUID) -> CanalFalso:
    canal = CanalFalso()
    pantallas = PantallasDeArchivos(catalogo, canal, RelojFalso())
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", datetime.now(UTC))
    asyncio.run(pantallas.toque(PERSONA, mensaje, "arc", f"{que}:{archivo.hex}"))
    return canal


def test_rqf27_el_historial_dice_que_cambio_y_cual_es_el_vigente() -> None:
    catalogo, (_, _, nuevo, viejo) = _montar()
    canal = _tocar(catalogo, "his", nuevo.archivo_id)
    texto = canal.pantalla("100")[0]
    assert "plan-v1.pdf" in texto and "plan-v2.pdf" in texto
    assert "unidad 2 · fecha: 10 de julio → 17 de julio" in texto
    assert "salón" not in texto
    assert canal.botones["100"][:2] == [
        f"ver:{nuevo.archivo_id.hex}",
        f"ver:{viejo.archivo_id.hex}",
    ]


def test_rqf24_lo_relacionado_se_agrupa_por_tipo_de_relacion() -> None:
    catalogo, (otro, foto, nuevo, viejo) = _montar()
    canal = _tocar(catalogo, "rel", nuevo.archivo_id)
    texto = canal.pantalla("100")[0]
    assert "Otras versiones" in texto and "Taller de cuento" in texto
    assert "suelto.pdf" not in texto and "Ana" not in texto  # sin nada que compartir
    assert canal.botones["100"][:2] == [f"ver:{viejo.archivo_id.hex}", f"ver:{foto.archivo_id.hex}"]


def test_los_botones_salen_solo_si_hay_algo_detras() -> None:
    catalogo, (otro, foto, nuevo, viejo) = _montar()
    pantallas = PantallasDeRelacionado(catalogo, CanalFalso())

    def botones(g: Guardado) -> list[str]:
        filas = asyncio.run(pantallas.botones(PERSONA, g.archivo_id))
        return [b.dato.split(":")[1] for fila in filas for b in fila]

    assert botones(nuevo) == ["his", "rel"] and botones(foto) == ["rel"] and botones(otro) == []


def test_un_identificador_ajeno_vuelve_al_resumen() -> None:
    catalogo, _ = _montar()
    for que in ("his", "rel"):
        assert "Mis archivos" in _tocar(catalogo, que, uuid7()).pantalla("100")[0]


def test_los_botones_viajan_con_el_archivo(tmp_path: Path) -> None:
    pedidos: list[bytes] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido.read())
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    ruta = tmp_path / "a.pdf"
    ruta.write_bytes(b"x")
    canal = CanalTelegram("t", httpx.AsyncClient(transport=httpx.MockTransport(responder)))
    filas = ((Boton("🕘 Historial", "arc:his:1"),),)
    assert asyncio.run(canal.enviar_archivo("100", ruta, "a.pdf", "pie", filas)) == "7"
    assert b'name="reply_markup"' in pedidos[0] and b'"callback_data": "arc:his:1"' in pedidos[0]


def test_rqf24_tambien_se_piden_escribiendo() -> None:
    catalogo, _ = _montar()

    def escribir(frase: str) -> str:
        canal = CanalFalso()
        pantallas = PantallasDeArchivos(catalogo, canal, RelojFalso())
        mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, frase, datetime.now(UTC))
        asyncio.run(pantallas.buscar(PERSONA, mensaje, frase))
        return canal.pantalla("100")[0]

    assert "unidad 2 · fecha" in escribir("¿Qué cambió en plan-v2?")
    assert "Historial" in escribir("historial de plan-v1")
    assert "Taller de cuento" in escribir("todo lo relacionado con plan-v2")
    assert "No encontré" in escribir("historial de zzz")


@pytest.mark.parametrize(
    ("dicho", "historial"),
    [("historial del plan del taller", True), ("¿qué cambió del plan del taller?", True)],
)
def test_rqf24_pedir_el_historial_con_del(dicho: str, historial: bool) -> None:
    assert pide_relacion(dicho) == (historial, "plan del taller")
