"""RQF-53, RQF-65, RNF-47: elegir, crear y cambiar de tamaño los espacios desde el bot."""

from dataclasses import replace
from uuid import UUID, uuid7

from rag.dominio.persona import Persona, Resumen
from tests.unit.test_recepcion import ADMIN, Escena, foto

GB = 10**9


def _admin() -> Escena:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    return escena


def _persona(escena: Escena) -> Persona:
    return escena.directorio.personas[ADMIN]


def _lista(escena: Escena) -> list[Resumen]:
    return escena.espacios._de(_persona(escena))


def _crear(escena: Escena, nombre: str, tamano: int) -> None:
    escena.tocar(ADMIN, f"esp:n:{tamano}")
    escena.enviar(ADMIN, nombre)


def test_rqf53_espacio_lista_los_espacios_con_el_activo_marcado() -> None:
    escena = _admin()
    escena.enviar(ADMIN, "/espacio")
    assert "Mi espacio" in escena.ultimo(ADMIN) and "●" in escena.ultimo(ADMIN)
    botones = escena.canal.botones[ADMIN]
    assert "esp:nuevo" in botones and "aj" in botones
    escena.tocar(ADMIN, "aj")
    assert "esp:tam" in escena.canal.botones[ADMIN]


def test_rqf66_con_toda_la_nube_en_un_espacio_igual_se_ofrecen_tamanos() -> None:
    escena = _admin()
    escena.tocar(ADMIN, "esp:nuevo")
    assert "ya está repartida" in escena.ultimo(ADMIN)
    assert f"esp:n:{GB}" in escena.canal.botones[ADMIN]


def test_rqf65_crear_pide_el_nombre_y_el_nuevo_espacio_queda_activo() -> None:
    escena = _admin()
    escena.tocar(ADMIN, f"esp:t:{3 * GB}")
    escena.tocar(ADMIN, f"esp:n:{2 * GB}")
    assert "cómo se llamará" in escena.ultimo(ADMIN).lower()
    escena.enviar(ADMIN, "Estudio")
    assert "Estudio" in escena.canal.pantalla(ADMIN)[-2]  # después pide su propósito
    nombres = [r.nombre for r in _lista(escena)]
    assert nombres == ["Mi espacio", "Estudio"]
    assert _persona(escena).espacio_id == _lista(escena)[1].espacio_id  # trabaja en el nuevo
    assert escena.espacios.nombre_pendiente[_persona(escena).usuario_id] is None


def test_rqf65_no_se_crean_mas_espacios_que_el_maximo() -> None:
    escena = _admin()
    escena.tocar(ADMIN, f"esp:t:{2 * GB}")
    _crear(escena, "Uno", GB)
    escena.tocar(ADMIN, "esp:nuevo")
    assert "máximo" in escena.ultimo(ADMIN)
    assert len(_lista(escena)) == 2


def test_rqf65_un_tamano_que_no_cabe_se_explica_y_no_cambia_nada() -> None:
    escena = _admin()
    escena.tocar(ADMIN, f"esp:t:{3 * GB}")
    escena.tocar(ADMIN, f"esp:n:{5 * GB}")  # un botón viejo: ni reduciendo cabe
    assert "no cabe" in escena.ultimo(ADMIN)
    assert len(_lista(escena)) == 1


def test_rqf65_no_se_baja_por_debajo_de_lo_ocupado() -> None:
    escena = _admin()
    _lista(escena)[0] = replace(_lista(escena)[0], ocupado_bytes=2 * GB)
    escena.tocar(ADMIN, f"esp:t:{GB}")
    assert "ocupa" in escena.ultimo(ADMIN)
    assert _lista(escena)[0].tamano_bytes == 5 * GB


def test_rqf53_cambiar_de_espacio_lo_dice_y_lo_que_llega_va_al_nuevo() -> None:
    escena = _admin()
    escena.tocar(ADMIN, f"esp:t:{3 * GB}")
    _crear(escena, "Estudio", 2 * GB)
    primero = _lista(escena)[0].espacio_id
    escena.tocar(ADMIN, f"esp:act:{primero.hex}")
    assert "Mi espacio" in escena.ultimo(ADMIN) and _persona(escena).espacio_id == primero
    escena.tocar(ADMIN, f"esp:act:{_lista(escena)[1].espacio_id.hex}")
    assert "Estudio" in escena.ultimo(ADMIN)
    assert _persona(escena).espacio_id == _lista(escena)[1].espacio_id


def test_rnf47_un_boton_con_el_id_de_un_espacio_ajeno_no_cambia_nada() -> None:
    escena = _admin()
    antes = _persona(escena).espacio_id
    for dato in (f"esp:act:{uuid7().hex}", "esp:act:no-es-un-id", f"esp:t:{-5}", "esp:n:abc"):
        escena.tocar(ADMIN, dato)
    assert _persona(escena).espacio_id == antes
    assert len(_lista(escena)) == 1


def test_rqf53_con_dos_espacios_los_avisos_de_rechazo_dicen_cual() -> None:
    escena = _admin()
    escena.enviar(ADMIN, "", foto(tamano=30 * 1024 * 1024))
    assert not ultimo_con_etiqueta(escena)  # con un solo espacio, sin etiqueta
    escena.tocar(ADMIN, f"esp:t:{3 * GB}")
    _crear(escena, "Estudio", 2 * GB)
    escena.enviar(ADMIN, "", foto(tamano=30 * 1024 * 1024))
    assert ultimo_con_etiqueta(escena)


def ultimo_con_etiqueta(escena: Escena) -> bool:
    return escena.ultimo(ADMIN).startswith("📂 ")


def test_rqf53_un_invitado_no_cambia_el_tamano_de_un_espacio_ajeno() -> None:
    escena = Escena().con_miembro()
    invitado = escena.directorio.personas["200"]
    escena.espacios.todos[invitado.usuario_id] = [_resumen(invitado.espacio_id, rol="miembro")]
    escena.tocar("200", f"esp:t:{GB}")
    assert "dueño" in escena.ultimo("200")


def _resumen(espacio_id: UUID, rol: str) -> Resumen:
    return Resumen(espacio_id, "Compartido", "compartido", rol, 5 * GB, 0, 2)


def _otro_usuario(escena: Escena, remitente: str = "200") -> Persona:
    """Alguien que ya usa el sistema, con su propio espacio."""
    escena.directorio.personas[remitente] = Persona(uuid7(), uuid7(), "administrador")
    return escena.directorio.personas[remitente]


def _codigo_de_invitacion(escena: Escena) -> str:
    escena.tocar(ADMIN, "esp:inv")
    escena.tocar(ADMIN, "esp:inv_si")
    return escena.ultimo(ADMIN).split("start=")[1].split()[0]


AVISO = (
    "Quien entre verá TODO lo que ya hay en este espacio, también lo anterior. "
    "Lo recomendado es crear otro espacio para compartir. ¿Continuar?"
)


def test_rqf66_invitar_pide_confirmacion_y_avisa_que_vera_todo() -> None:
    escena = _admin()
    escena.tocar(ADMIN, "esp:inv")
    assert escena.ultimo(ADMIN) == AVISO
    assert escena.canal.botones[ADMIN] == ["esp:inv_si", "esp:ver"]
    assert escena.espacios.invitaciones == {}  # todavía no se emitió nada
    escena.tocar(ADMIN, "esp:inv_si")
    assert "start=" in escena.ultimo(ADMIN) and len(escena.espacios.invitaciones) == 1


def test_rqf66_un_usuario_activo_entra_con_el_codigo_y_queda_trabajando_ahi() -> None:
    escena = _admin()
    beto = _otro_usuario(escena)
    escena.enviar("200", f"/start {_codigo_de_invitacion(escena)}")
    assert "Entraste a" in escena.ultimo("200")
    assert escena.directorio.personas["200"].espacio_id == _persona(escena).espacio_id
    assert escena.directorio.personas["200"].rol == "miembro"
    assert beto.usuario_id in escena.espacios.todos


def test_rqf66_solo_un_usuario_activo_entra_a_un_espacio() -> None:
    escena = _admin()
    codigo = _codigo_de_invitacion(escena)
    escena.enviar("999", f"/start {codigo}")  # no es nadie en el sistema
    assert "999" not in escena.directorio.personas
    assert escena.ultimo("999") == "Invitación no válida o vencida."


def test_rqf66_un_codigo_invalido_o_vencido_se_dice_a_quien_ya_usa_el_sistema() -> None:
    escena = _admin()
    _otro_usuario(escena)
    codigo = _codigo_de_invitacion(escena)
    escena.reloj.avanzar(hours=25)
    escena.enviar("200", f"/start {codigo}")
    assert "no es válida" in escena.ultimo("200")
    escena.enviar("200", "/start inventado")
    assert "no es válida" in escena.ultimo("200")


def test_rqf66_maximo_de_personas() -> None:
    escena = _admin()
    escena.espacios.max_personas = 1
    escena.tocar(ADMIN, "esp:inv")
    escena.tocar(ADMIN, "esp:inv_si")
    assert "máximo de personas" in escena.ultimo(ADMIN)
    assert escena.espacios.invitaciones == {}


def test_rqf66_un_miembro_puede_salir_y_el_dueno_no() -> None:
    escena = _admin()
    _otro_usuario(escena)
    escena.enviar("200", f"/start {_codigo_de_invitacion(escena)}")
    escena.tocar("200", "esp:salir")
    assert "Lo que subiste se queda" in escena.ultimo("200")
    escena.tocar("200", "esp:salir_si")
    assert "saliste" in escena.ultimo("200").lower()
    assert escena.directorio.personas["200"].rol == "administrador"  # vuelve a su espacio
    escena.tocar(ADMIN, "esp:salir_si")
    assert "dueño" in escena.ultimo(ADMIN)


def test_rqf66_un_invitado_no_ve_el_boton_de_invitar() -> None:
    escena = _admin()
    _otro_usuario(escena)
    escena.enviar("200", f"/start {_codigo_de_invitacion(escena)}")
    escena.enviar("200", "/espacio")
    escena.tocar("200", "aj")
    assert "esp:inv" not in escena.canal.botones["200"]
    assert "esp:salir" in escena.canal.botones["200"]
    escena.tocar("200", "esp:inv_si")
    assert escena.espacios.invitaciones == {}


def _con_estudio() -> Escena:
    """Ana con «Mi espacio» (2 GB) y «Estudio» (3 GB), trabajando en Estudio."""
    escena = _admin()
    escena.tocar(ADMIN, f"esp:t:{2 * GB}")
    _crear(escena, "Estudio", 3 * GB)
    return escena


def _estado(escena: Escena, nombre: str) -> str:
    return next(
        r.estado for r in escena.espacios.todos[_persona(escena).usuario_id] if r.nombre == nombre
    )


def test_rqf65_borrar_pide_escribir_el_nombre_y_lo_manda_a_la_papelera() -> None:
    escena = _con_estudio()
    escena.tocar(ADMIN, "aj")
    assert "esp:borrar" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "esp:borrar")
    assert "Estudio" in escena.ultimo(ADMIN) and "escribe" in escena.ultimo(ADMIN).lower()
    escena.enviar(ADMIN, "estudio")
    assert "papelera" in escena.ultimo(ADMIN) and "7 días" in escena.ultimo(ADMIN)
    assert _estado(escena, "Estudio") == "en_papelera"
    assert _persona(escena).espacio_id == _lista(escena)[0].espacio_id  # vuelve a su otro espacio
    assert [r.nombre for r in _lista(escena) if r.estado == "activo"] == ["Mi espacio"]


def test_rqf65_con_otro_nombre_no_se_borra() -> None:
    escena = _con_estudio()
    escena.tocar(ADMIN, "esp:borrar")
    escena.enviar(ADMIN, "Otro")
    assert "no coincide" in escena.ultimo(ADMIN)
    assert _estado(escena, "Estudio") == "activo"
    escena.enviar(ADMIN, "Estudio")  # ya no hay nada pendiente: es texto suelto
    assert _estado(escena, "Estudio") == "activo"


def test_rqf65_desde_la_papelera_se_recupera() -> None:
    escena = _con_estudio()
    escena.tocar(ADMIN, "esp:borrar")
    escena.enviar(ADMIN, "Estudio")
    escena.tocar(ADMIN, "esp:pap")
    assert "Estudio" in escena.ultimo(ADMIN)
    recuperar = next(b for b in escena.canal.botones[ADMIN] if b.startswith("esp:rec:"))
    escena.tocar(ADMIN, recuperar)
    assert _estado(escena, "Estudio") == "activo"
    assert "recuper" in escena.ultimo(ADMIN).lower()


def test_rqf65_el_unico_espacio_no_se_borra_pero_si_se_vacia() -> None:
    escena = _admin()
    escena.tocar(ADMIN, "aj")
    assert "esp:borrar" not in escena.canal.botones[ADMIN]
    assert "esp:vaciar" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "esp:borrar")  # aunque lo mande a mano
    assert "único" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "esp:vaciar")
    assert "Mi espacio" in escena.ultimo(ADMIN) and "escribe" in escena.ultimo(ADMIN).lower()
    escena.enviar(ADMIN, "Mi espacio")
    assert escena.espacios.vaciados == [_persona(escena).espacio_id]
    assert escena.despertares == ["mantenimiento"]  # el mantenimiento empieza ya
    assert "vac" in escena.ultimo(ADMIN).lower()


def test_rqf65_un_invitado_no_ve_borrar_ni_vaciar() -> None:
    escena = Escena().con_miembro()
    escena.tocar("200", "aj")
    botones = escena.canal.botones["200"]
    assert "esp:borrar" not in botones and "esp:vaciar" not in botones
    escena.tocar("200", "esp:vaciar")
    assert "dueño" in escena.ultimo("200")


def test_rqf66_el_dueno_recibe_un_aviso_cuando_alguien_entra_a_su_espacio() -> None:
    escena = _admin()
    _otro_usuario(escena)
    escena.enviar("200", f"/start {_codigo_de_invitacion(escena)}")
    assert any(c == ADMIN and "entró a" in t for c, t in escena.canal.enviados)


def test_un_aviso_que_falla_no_impide_la_entrada() -> None:
    escena = _admin()
    _otro_usuario(escena)
    codigo = _codigo_de_invitacion(escena)
    escena.canal.sin_entrega = {ADMIN}  # el aviso al dueño no se puede entregar
    escena.enviar("200", f"/start {codigo}")
    assert "Entraste a" in escena.ultimo("200")
    assert escena.directorio.personas["200"].espacio_id == _persona(escena).espacio_id


def test_rqf66_cada_espacio_de_la_lista_trae_su_barra() -> None:
    escena = _admin()
    escena.tocar(ADMIN, "esp:ver")
    texto = escena.ultimo(ADMIN)
    assert texto.count("⬜⬜⬜⬜⬜⬜⬜⬜⬜⬜") == len(
        escena.espacios.todos[_persona(escena).usuario_id]
    )


def _nueva(escena: Escena) -> Persona:
    """«300» entra como persona nueva, con su propia invitación."""
    escena.enviar("300", f"/start {escena.invitar()}")
    return escena.directorio.personas["300"]


def _espacio_de(escena: Escena, persona: Persona) -> Resumen:
    return next(
        r for r in escena.espacios.todos[persona.usuario_id] if r.espacio_id == persona.espacio_id
    )


def test_rqf62_la_persona_nueva_recibe_la_introduccion_en_pasos() -> None:
    escena = _admin()
    _nueva(escena)
    assert "Soy tu archivo" in escena.canal.pantalla("300")[-2]
    assert escena.canal.botones["300"] == ["intro:2", "intro:no"]
    escena.tocar("300", "intro:2")
    assert "5 GB" in escena.ultimo("300") and "intro:nombre" in escena.canal.botones["300"]


def test_rqf62_el_primer_espacio_se_renombra_y_conserva_toda_la_nube() -> None:
    escena = _admin()
    persona = _nueva(escena)
    antes = _espacio_de(escena, persona).tamano_bytes
    escena.tocar("300", "intro:2")
    escena.enviar("300", "Personal <b>x&y")
    espacio = _espacio_de(escena, persona)
    assert espacio.nombre == "Personal <b>x&y" and espacio.tamano_bytes == antes
    assert "Personal &lt;b&gt;x&amp;y" in escena.canal.pantalla("300")[-2]  # se ve literal
    assert len(escena.espacios.todos[persona.usuario_id]) == 1
    assert "📊 Estado" in escena.canal.menus["300"]


def test_rqf62_ahora_no_marca_la_introduccion_como_vista() -> None:
    escena = _admin()
    persona = _nueva(escena)
    escena.tocar("300", "intro:no")
    assert persona.usuario_id not in escena.espacios.sin_ver
    assert "📊 Estado" in escena.canal.menus["300"]


def test_rqf62_start_repetido_no_cambia_espacios_ni_tamanos() -> None:
    escena = _admin()
    persona = _nueva(escena)
    escena.tocar("300", "intro:2")
    escena.tocar("300", "intro:nombre")
    assert _espacio_de(escena, persona).nombre == "Mi espacio"
    antes = list(escena.espacios.todos[persona.usuario_id])
    escena.enviar("300", "/start")
    assert escena.espacios.todos[persona.usuario_id] == antes
    assert "intro:2" not in escena.canal.botones.get("300", [])


def test_rqf66_crear_otro_espacio_muestra_el_antes_y_el_despues_y_pide_confirmar() -> None:
    escena = _admin()
    _lista(escena)
    escena.tocar(ADMIN, "esp:nuevo")
    assert f"esp:n:{2 * GB}" in escena.canal.botones[ADMIN]  # aunque no quede nada libre
    _crear(escena, "Trabajo", 2 * GB)
    vista = escena.ultimo(ADMIN)
    assert "5 GB → 3 GB" in vista and "Trabajo" in vista and "(nuevo)" in vista
    assert escena.canal.botones[ADMIN] == ["esp:ok", "esp:no"]
    assert [r.tamano_bytes for r in _lista(escena)] == [5 * GB]  # nada cambia sin confirmar
    escena.tocar(ADMIN, "esp:ok")
    assert [(r.nombre, r.tamano_bytes) for r in _lista(escena)] == [
        ("Mi espacio", 3 * GB),
        ("Trabajo", 2 * GB),
    ]
    assert _persona(escena).espacio_id == _lista(escena)[1].espacio_id
    escena.tocar(ADMIN, "esp:ok")  # un botón viejo no crea otro
    assert len(_lista(escena)) == 2


def test_rqf66_cancelar_el_reparto_no_cambia_nada() -> None:
    escena = _admin()
    _crear(escena, "Trabajo", 2 * GB)
    escena.tocar(ADMIN, "esp:no")
    escena.tocar(ADMIN, "esp:ok")
    assert [r.tamano_bytes for r in _lista(escena)] == [5 * GB]


def test_rqf66_sin_holgura_ofrece_borrar_o_vaciar() -> None:
    escena = _admin()
    _lista(escena)[0] = replace(_lista(escena)[0], ocupado_bytes=5 * GB)
    escena.tocar(ADMIN, "esp:nuevo")
    assert "guardado" in escena.ultimo(ADMIN)
    assert escena.canal.botones[ADMIN] == ["esp:vaciar"]  # con uno solo no se puede borrar


def test_rqf66_start_con_un_enlace_ya_usado_deja_el_menu() -> None:
    """Quien borra el chat y vuelve por su enlace recupera el teclado de abajo."""
    escena = _admin()
    codigo = escena.invitar()
    escena.enviar("300", f"/start {codigo}")
    escena.canal.menus = {}
    escena.enviar("300", f"/start {codigo}")
    assert "📊 Estado" in escena.canal.menus["300"]
    escena.canal.menus = {}
    escena.enviar(ADMIN, "/start")
    assert "📊 Estado" in escena.canal.menus[ADMIN]


def test_rqf66_un_espacio_no_puede_tener_menos_de_500_mb() -> None:
    escena = _admin()
    escena.tocar(ADMIN, f"esp:t:{4 * 10**8}")
    assert "500 MB" in escena.ultimo(ADMIN)
    assert [r.tamano_bytes for r in _lista(escena)] == [5 * GB]
    escena.tocar(ADMIN, f"esp:n:{4 * 10**8}")
    assert "500 MB" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "esp:nuevo")
    assert f"esp:n:{5 * 10**8}" in escena.canal.botones[ADMIN]
