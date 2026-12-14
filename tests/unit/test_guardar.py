"""RQF-02, RQF-53: el modo «Guardar en mi espacio», donde lo escrito se guarda y no se busca."""

import asyncio
from pathlib import Path

from rag.dominio.archivo import Detalle
from rag.dominio.mensaje import Adjunto
from rag.dominio.notas import nombre_de_nota
from tests.unit.test_recepcion import ADMIN, Escena, _guardado

NOTA = "La reunión es el jueves\ncon Ana y Luis"
MENU_DE_GUARDAR = ["✅ Terminar"]


def _adjuntos(escena: Escena) -> list[Adjunto]:
    return [a for _, adjuntos in escena.bandeja.recibidos.values() for a in adjuntos]


def _abierta(analiza: bool = False) -> Escena:
    escena = Escena(analiza)
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "📥 Guardar")
    return escena


def test_en_modo_guardar_lo_escrito_queda_como_nota() -> None:
    escena = _abierta()
    assert "Guardando en «Mi espacio»" in escena.ultimo(ADMIN)
    assert escena.canal.menus[ADMIN] == MENU_DE_GUARDAR
    assert escena.enviar(ADMIN, NOTA) is True
    [nota] = _adjuntos(escena)
    assert (nota.tipo, nota.referencia) == ("nota", NOTA)
    assert nota.nombre == "La reunión es el jueves.txt" and nota.tamano == len(NOTA.encode())
    assert escena.espacio().borrador == ""  # type: ignore[attr-defined]
    [recibido] = [m for m, adjuntos in escena.bandeja.recibidos.values() if adjuntos]
    assert recibido.texto == ""  # la nota se cifra: no queda otra copia en claro


def test_al_terminar_lo_escrito_vuelve_a_ser_busqueda() -> None:
    escena = _abierta()
    escena.enviar(ADMIN, "✅ Terminar")
    assert "quedó en «Mi espacio»" in escena.ultimo(ADMIN)
    assert "📥 Guardar" in escena.canal.menus[ADMIN]
    escena.tocar(ADMIN, "prop_luego")
    assert escena.enviar(ADMIN, "reunión") is False
    assert "No encontré nada" in escena.ultimo(ADMIN) and _adjuntos(escena) == []


def test_terminar_sin_haber_abierto_solo_devuelve_el_menu() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "✅ Terminar")
    assert "No estabas guardando" in escena.ultimo(ADMIN)
    assert "📥 Guardar" in escena.canal.menus[ADMIN]


def test_una_orden_o_el_menu_cierran_el_modo_y_no_se_guardan() -> None:
    escena = _abierta()
    escena.enviar(ADMIN, "/archivos")
    assert "Mis archivos" in escena.ultimo(ADMIN) and _adjuntos(escena) == []
    assert "📥 Guardar" in escena.canal.menus[ADMIN]
    escena.enviar(ADMIN, "algo")
    assert _adjuntos(escena) == []


def test_un_modo_olvidado_se_cierra_solo_y_avisa() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    escena.enviar(ADMIN, "📥 Guardar")
    escena.reloj.avanzar(minutes=31)
    assert escena.enviar(ADMIN, "reunión") is False
    assert _adjuntos(escena) == []
    pantalla = " ".join(escena.canal.pantalla(ADMIN)[-2:])
    assert "sin actividad" in pantalla and "No encontré nada" in pantalla


def test_cada_envio_renueva_el_plazo() -> None:
    escena = _abierta()
    escena.reloj.avanzar(minutes=20)
    escena.enviar(ADMIN, "", Adjunto("foto", "ref", "f.jpg", 10))
    escena.reloj.avanzar(minutes=20)
    escena.enviar(ADMIN, NOTA)
    assert [a.tipo for a in _adjuntos(escena)] == ["foto", "nota"]


def test_con_varios_espacios_primero_se_elige_en_cual() -> None:
    escena = Escena().con_miembro()
    persona = escena.directorio.personas["200"]
    propio = next(r for r in escena.espacios._de(persona) if r.espacio_id != persona.espacio_id)
    escena.enviar("200", "📥 Guardar")
    assert "¿En qué espacio" in escena.ultimo("200")
    assert f"gua:{propio.espacio_id.hex}" in escena.canal.botones["200"]
    assert escena.canal.menus["200"] != MENU_DE_GUARDAR
    escena.tocar("200", f"gua:{propio.espacio_id.hex}")
    assert escena.canal.menus["200"] == MENU_DE_GUARDAR
    assert escena.directorio.personas["200"].espacio_id == propio.espacio_id
    escena.enviar("200", NOTA)
    assert [a.tipo for a in _adjuntos(escena)] == ["nota"]


def test_un_espacio_ajeno_o_un_dato_roto_no_abren_nada() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    for dato in ("gua:no-es-un-id", "gua:" + "0" * 32):
        escena.tocar(ADMIN, dato)
    assert escena.canal.menus[ADMIN] != MENU_DE_GUARDAR


def test_cambiar_de_espacio_cierra_el_modo() -> None:
    escena = Escena().con_miembro()
    persona = escena.directorio.personas["200"]
    compartido = persona.espacio_id
    escena.enviar("200", "📥 Guardar")
    escena.tocar("200", f"gua:{compartido.hex}")
    propio = next(r for r in escena.espacios._de(persona) if r.espacio_id != compartido)
    escena.tocar("200", f"esp:act:{propio.espacio_id.hex}")
    escena.tocar("200", f"esp:act:{compartido.hex}")  # vuelve: el modo no revive
    escena.enviar("200", "algo")
    assert _adjuntos(escena) == []


def test_una_nota_guardada_se_lee_en_el_chat() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    persona = escena.directorio.personas[ADMIN]
    nota = _guardado("Reunión.txt", "nota")
    escena.catalogo.guardados[persona.espacio_id] = [nota]
    escena.catalogo.contenido[nota.archivo_id] = Detalle(
        "Reunión", "La <reunión> del jueves", False
    )
    escena.tocar(ADMIN, f"orig:{nota.archivo_id.hex}")
    assert "La &lt;reunión&gt; del jueves" in escena.ultimo(ADMIN)
    assert escena.canal.entregados == []


def test_una_nota_de_un_espacio_sensible_tambien_se_lee(tmp_path: Path) -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    persona = escena.directorio.personas[ADMIN]
    (tmp_path / "n").write_bytes(b"solo local")
    archivo = asyncio.run(escena.almacen.conservar(persona.espacio_id, tmp_path / "n", "x"))
    nota = _guardado("solo local.txt", "nota")
    escena.catalogo.guardados[persona.espacio_id] = [
        nota.__class__(archivo.id, nota.nombre, nota.tipo, nota.fecha, nota.quien)
    ]
    escena.tocar(ADMIN, f"orig:{archivo.id.hex}")  # sin análisis: se recupera y se muestra
    assert "solo local" in escena.ultimo(ADMIN) and escena.canal.entregados == []


def test_la_ayuda_explica_como_guardar_notas() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/ayuda")
    assert "📥 Guardar" in escena.ultimo(ADMIN)


def test_el_nombre_de_una_nota_sale_de_su_primera_linea() -> None:
    assert nombre_de_nota("  Acta: 12/07 <final>?\notra") == "Acta 1207 final.txt"
    assert nombre_de_nota("x" * 100) == "x" * 40 + ".txt"
    assert nombre_de_nota("...\n///") == "nota.txt"
