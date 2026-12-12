"""RQF-67, RNF-49, RNF-50: Control exige un código de app autenticadora y se cierra solo."""

import asyncio
from uuid import UUID, uuid7

from rag.dominio import totp
from rag.dominio.archivo import Guardado
from rag.dominio.persona import Persona
from rag.puertos.segundo_paso import Factor
from tests.unit.test_recepcion import ADMIN, CLAVE, Escena

GB = 10**9
SECRETO = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
RESPALDO = "abcde-fghij"


def _con_control() -> Escena:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    usuario = escena.directorio.personas[ADMIN].usuario_id
    escena.segundo_paso.factores[usuario] = Factor(
        SECRETO, 0, (totp.huella(RESPALDO, CLAVE), totp.huella("zzzzz-yyyyy", CLAVE)), None
    )
    return escena


def _usuario(escena: Escena) -> UUID:
    return escena.directorio.personas[ADMIN].usuario_id


def _codigo(escena: Escena, desplazamiento: int = 0) -> str:
    return totp.codigo(SECRETO, totp.paso_de(escena.reloj.ahora()) + desplazamiento)


def _modo(escena: Escena) -> str:
    return escena.sesiones.modos.get(_usuario(escena), ("mi_espacio", None))[0]


def _entrar(escena: Escena, codigo: str | None = None, id_: str = "") -> None:
    escena.enviar(ADMIN, "🛠 Control")
    escena.enviar(ADMIN, codigo or _codigo(escena), id_=id_)


def test_rqf67_control_exige_el_codigo_y_borra_el_mensaje() -> None:
    escena = _con_control()
    escena.enviar(ADMIN, "🛠 Control")
    assert "código" in escena.ultimo(ADMIN) and _modo(escena) == "mi_espacio"
    escena.enviar(ADMIN, _codigo(escena), id_="77")
    assert (ADMIN, "77") in escena.canal.borrados  # el código no se queda en el chat
    assert _modo(escena) == "control" and "Control" in escena.ultimo(ADMIN)


def test_rqf67_sin_el_factor_activado_se_dice_como_activarlo() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "🛠 Control")
    assert "totp-admin" in escena.ultimo(ADMIN) and _modo(escena) == "mi_espacio"


def test_rqf67_si_no_se_puede_borrar_el_codigo_no_se_abre_la_sesion() -> None:
    escena = _con_control()
    escena.canal.no_borra = True
    _entrar(escena)
    assert "borra" in escena.ultimo(ADMIN).lower() and _modo(escena) == "mi_espacio"


def test_rnf50_un_codigo_repetido_o_de_otro_paso_no_entra() -> None:
    escena = _con_control()
    codigo = _codigo(escena)
    _entrar(escena, codigo)
    assert _modo(escena) == "control"
    escena.tocar(ADMIN, "ctl:salir")
    assert _modo(escena) == "mi_espacio"
    _entrar(escena, codigo)  # el mismo, dentro de su ventana: ya se usó
    assert _modo(escena) == "mi_espacio" and "no es válido" in escena.ultimo(ADMIN)
    escena.enviar(ADMIN, "🛠 Control")
    escena.enviar(ADMIN, _codigo(escena, 2))  # de un paso fuera de la ventana
    assert _modo(escena) == "mi_espacio"
    escena.reloj.avanzar(seconds=30)
    escena.enviar(ADMIN, "🛠 Control")
    escena.enviar(ADMIN, _codigo(escena))  # uno nuevo sí
    assert _modo(escena) == "control"


def test_rqf67_cinco_fallos_bloquean_24h_y_avisan() -> None:
    escena = _con_control()
    escena.enviar(ADMIN, "🛠 Control")
    for n in range(5):
        escena.enviar(ADMIN, f"00000{n}")
    assert "bloque" in escena.ultimo(ADMIN).lower() and "24 horas" in escena.ultimo(ADMIN)
    _entrar(escena)  # ni con el código bueno
    assert _modo(escena) == "mi_espacio" and "bloque" in escena.ultimo(ADMIN).lower()
    escena.reloj.avanzar(hours=25)
    _entrar(escena)
    assert _modo(escena) == "control"


def test_rqf67_la_sesion_vence_a_los_15_min_y_una_accion_a_medias_pide_el_codigo() -> None:
    escena = _con_control()
    _entrar(escena)
    escena.reloj.avanzar(minutes=10)
    escena.tocar(ADMIN, "ctl:inicio")  # cualquier acción renueva
    escena.reloj.avanzar(minutes=10)
    escena.tocar(ADMIN, "ctl:inicio")
    assert _modo(escena) == "control"
    escena.reloj.avanzar(minutes=16)
    escena.tocar(ADMIN, "ctl:inicio")
    assert "venció" in escena.ultimo(ADMIN) and _modo(escena) == "mi_espacio"
    escena.reloj.avanzar(seconds=30)
    escena.enviar(ADMIN, _codigo(escena))  # lo que sigue es el código: ya se estaba pidiendo
    assert _modo(escena) == "control"


def test_rqf67_un_codigo_de_respaldo_sirve_una_vez() -> None:
    escena = _con_control()
    _entrar(escena, RESPALDO)
    assert _modo(escena) == "control"
    escena.tocar(ADMIN, "ctl:salir")
    _entrar(escena, RESPALDO)
    assert _modo(escena) == "mi_espacio" and "no es válido" in escena.ultimo(ADMIN)
    assert len(escena.segundo_paso.factores[_usuario(escena)].respaldo) == 1


def test_rnf50_quien_no_es_administracion_no_recibe_respuesta_a_ctl() -> None:
    escena = Escena().con_miembro()
    dueno = Persona(uuid7(), uuid7(), "administrador")  # alguien con su propio espacio
    escena.directorio.personas["300"] = dueno
    antes = {quien: len(escena.canal.textos(quien)) for quien in ("200", "300")}
    for quien in ("200", "300"):
        escena.tocar(quien, "ctl:inicio")
        escena.tocar(quien, "ctl:salir")
        escena.enviar(quien, "/control")
        escena.enviar(quien, "🛠 Control")
    assert {quien: len(escena.canal.textos(quien)) for quien in ("200", "300")} == antes


def test_rnf50_un_toque_de_control_sin_sesion_pide_el_codigo_a_la_administracion() -> None:
    escena = _con_control()
    escena.tocar(ADMIN, "ctl:inicio")
    assert "código" in escena.ultimo(ADMIN) and _modo(escena) == "mi_espacio"


def test_rnf49_el_secreto_y_los_codigos_nunca_salen_en_un_mensaje_ni_se_guardan() -> None:
    escena = _con_control()
    _entrar(escena, _codigo(escena))
    escena.tocar(ADMIN, "ctl:salir")
    escena.enviar(ADMIN, "🛠 Control")
    escena.enviar(ADMIN, "123456", id_="88")
    _entrar(escena, RESPALDO, id_="99")
    todo = " ".join(texto for _, texto in escena.canal.enviados)
    assert SECRETO not in todo and RESPALDO not in todo
    assert SECRETO not in repr(escena.segundo_paso.factores[_usuario(escena)])
    # La recepción guarda cada mensaje; el que trae un código se guarda sin su texto.
    guardado = [
        m for (_, id_), (m, _) in escena.bandeja.recibidos.items() if id_ in ("77", "88", "99")
    ]
    assert all(m.texto == "" for m in guardado)


def test_rqf67_pasar_a_mi_espacio_cierra_control() -> None:
    escena = _con_control()
    _entrar(escena)
    escena.tocar(ADMIN, "ctl:salir")
    assert _modo(escena) == "mi_espacio"
    escena.tocar(ADMIN, "ctl:inicio")  # ya sin sesión
    assert "código" in escena.ultimo(ADMIN)


def _alba(escena: Escena) -> Persona:
    """Una persona nueva que entra con un enlace pedido desde Control."""
    escena.abrir_control()
    escena.enviar("400", f"/start {escena.invitar()}")
    return escena.directorio.personas["400"]


def _hexa(escena: Escena, quien: Persona) -> str:
    return quien.usuario_id.hex


def test_rqf62_invitar_persona_crea_usuario_y_su_privado_con_toda_la_asignacion() -> None:
    escena = Escena()
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:inv")
    assert "propio espacio privado" in escena.ultimo(ADMIN)
    assert escena.administracion.invitaciones == {}  # nada hasta confirmar
    alba = _alba(escena)
    assert alba.rol == "administrador" and alba.usuario_id != _usuario(escena)
    espacios = asyncio.run(escena.espacios.listar(alba))
    assert [(e.tipo, e.tamano_bytes) for e in espacios] == [("privado", 5 * GB)]
    escena.enviar("400", f"/start {escena.invitar()}")  # un código nuevo, usado por quien ya está
    assert escena.directorio.personas["400"] == alba


def test_rqf62_un_enlace_de_persona_sirve_una_vez() -> None:
    escena = Escena()
    codigo = escena.invitar()
    escena.enviar("400", f"/start {codigo}")
    escena.enviar("500", f"/start {codigo}")
    assert "500" not in escena.directorio.personas
    assert "no válida" in escena.ultimo("500")


def test_rnf50_quien_entra_por_invitacion_no_ve_control() -> None:
    escena = Escena()
    alba = _alba(escena)
    antes = len(escena.canal.textos("400"))
    for orden in ("/control", "🛠 Control"):
        escena.enviar("400", orden)
    for dato in ("ctl:inicio", "ctl:usr", f"ctl:u:{_hexa(escena, alba)}", "ctl:inv", "ctl:nub"):
        escena.tocar("400", dato)
    assert len(escena.canal.textos("400")) == antes
    assert "ctl" not in " ".join(escena.canal.botones["400"])


def test_rqf69_la_administracion_ve_asignado_frente_a_nube_real() -> None:
    escena = Escena()
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:nub")
    assert "Asignado a usuarios: 5 GB" in escena.ultimo(ADMIN)
    assert "Capacidad real: 35 GB" in escena.ultimo(ADMIN)
    assert "⚠️" not in escena.ultimo(ADMIN)
    alba = _alba(escena)
    for quien in (escena.directorio.personas[ADMIN], alba):
        escena.tocar(ADMIN, f"ctl:a:{_hexa(escena, quien)}:{20 * GB}")
    escena.tocar(ADMIN, "ctl:nub")
    assert "Asignado a usuarios: 40 GB" in escena.ultimo(ADMIN)
    assert "⚠️" in escena.ultimo(ADMIN)


def test_rnf45_la_administracion_no_ve_contenido_ni_nombres_ajenos() -> None:
    escena = Escena().con_miembro()  # «persona 200» comparte el espacio de ADMIN
    otra = _alba(escena)
    escena.catalogo.guardados[otra.espacio_id] = [
        Guardado(uuid7(), "secreto.pdf", "documento", escena.reloj.ahora(), "persona 200")
    ]
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:usr")
    escena.tocar(ADMIN, f"ctl:u:{_hexa(escena, otra)}")
    pantalla = escena.ultimo(ADMIN)
    assert "secreto.pdf" not in pantalla and "persona 200" not in pantalla
    escena.tocar(ADMIN, f"ctl:u:{_hexa(escena, escena.directorio.personas[ADMIN])}")
    assert "2 personas" in escena.ultimo(ADMIN)  # cuántas, no quiénes
    assert "persona 200" not in escena.ultimo(ADMIN)


def test_rqf64_fijar_limites_y_confirmar_los_delicados() -> None:
    escena = Escena()
    alba = _alba(escena)
    h = _hexa(escena, alba)
    escena.abrir_control()
    escena.tocar(ADMIN, f"ctl:e:{h}:3")
    assert escena.administracion.limites[alba.usuario_id]["max_espacios"] == 3
    escena.tocar(ADMIN, f"ctl:e:{h}:99")  # un valor que no se ofreció
    escena.tocar(ADMIN, f"ctl:si:e:{h}:99")
    assert escena.administracion.limites[alba.usuario_id]["max_espacios"] == 3
    escena.tocar(ADMIN, f"ctl:a:{h}:{GB}")  # bajar pide confirmar
    assert "No se borra nada" in escena.ultimo(ADMIN)
    assert escena.administracion.limites[alba.usuario_id]["asignacion_bytes"] == 5 * GB
    escena.tocar(ADMIN, f"ctl:si:a:{h}:{GB}")
    assert escena.administracion.limites[alba.usuario_id]["asignacion_bytes"] == GB
    escena.tocar(ADMIN, f"ctl:a:{h}:{10 * GB}")  # subir no pide nada
    assert escena.administracion.limites[alba.usuario_id]["asignacion_bytes"] == 10 * GB
    escena.tocar(ADMIN, f"ctl:c:{h}:0")  # una sola copia es menos seguro: confirmar
    assert escena.administracion.limites[alba.usuario_id]["permite_2_copias"] is True
    escena.tocar(ADMIN, f"ctl:si:c:{h}:0")
    assert escena.administracion.limites[alba.usuario_id]["permite_2_copias"] is False
    escena.tocar(ADMIN, f"ctl:m:{h}:{10 * 1024 * 1024}")
    assert escena.administracion.limites[alba.usuario_id]["tamano_max"] == 10 * 1024 * 1024


def test_rqf60_cada_cambio_de_limites_queda_como_evento() -> None:
    escena = Escena()
    alba = _alba(escena)
    escena.abrir_control()
    escena.tocar(ADMIN, f"ctl:p:{_hexa(escena, alba)}:5")
    quien = escena.directorio.personas[ADMIN].usuario_id
    assert escena.administracion.eventos == [(quien, alba.usuario_id, {"max_personas": 5})]


def test_rnf50_un_toque_de_control_con_la_sesion_vencida_no_cambia_nada() -> None:
    escena = Escena()
    alba = _alba(escena)
    escena.reloj.avanzar(minutes=20)
    escena.tocar(ADMIN, f"ctl:e:{_hexa(escena, alba)}:5")
    assert escena.administracion.eventos == []


def _botones(escena: Escena) -> list[str]:
    return escena.canal.botones[ADMIN]


def test_rqf63_la_ficha_ofrece_suspender_y_revocar_con_confirmacion() -> None:
    escena = Escena()
    alba = _alba(escena)
    h = _hexa(escena, alba)
    escena.abrir_control()
    escena.tocar(ADMIN, f"ctl:u:{h}")
    assert f"ctl:x:{h}:s" in _botones(escena) and f"ctl:x:{h}:r" in _botones(escena)
    escena.tocar(ADMIN, f"ctl:x:{h}:s")  # pide confirmar y no cambia nada
    assert "¿" in escena.ultimo(ADMIN)
    assert escena.administracion.estados.get(alba.usuario_id, "activo") == "activo"
    escena.tocar(ADMIN, f"ctl:si:x:{h}:s")
    assert escena.administracion.estados[alba.usuario_id] == "suspendido"
    escena.tocar(ADMIN, f"ctl:x:{h}:r")
    assert "sin acceso para nadie" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, f"ctl:si:x:{h}:r")
    assert escena.administracion.estados[alba.usuario_id] == "revocado"


def test_rqf63_a_un_suspendido_se_le_ofrece_reactivar_y_a_un_revocado_nada() -> None:
    escena = Escena()
    alba = _alba(escena)
    h = _hexa(escena, alba)
    escena.abrir_control()
    escena.administracion.estados[alba.usuario_id] = "suspendido"
    escena.tocar(ADMIN, f"ctl:u:{h}")
    assert f"ctl:x:{h}:a" in _botones(escena) and f"ctl:x:{h}:s" not in _botones(escena)
    escena.tocar(ADMIN, f"ctl:si:x:{h}:a")
    assert escena.administracion.estados[alba.usuario_id] == "activo"
    escena.administracion.estados[alba.usuario_id] = "revocado"
    escena.tocar(ADMIN, f"ctl:u:{h}")
    assert not any(b.startswith(f"ctl:x:{h}") for b in _botones(escena))


def test_rqf63_la_administracion_no_ve_botones_sobre_si_misma() -> None:
    escena = Escena()
    escena.abrir_control()
    propia = _hexa(escena, escena.directorio.personas[ADMIN])
    escena.tocar(ADMIN, f"ctl:u:{propia}")
    assert not any(b.startswith("ctl:x:") for b in _botones(escena))
    escena.tocar(ADMIN, f"ctl:si:x:{propia}:r")  # aunque lo mande a mano
    assert escena.administracion.estados.get(escena.directorio.personas[ADMIN].usuario_id) is None


def _teclear(escena: Escena, codigo: str) -> None:
    escena.enviar(ADMIN, "🛠 Control")
    for digito in codigo:
        escena.tocar(ADMIN, f"pin:{digito}")


def test_rnf45_el_codigo_por_teclado_abre_control_sin_mensajes_con_digitos() -> None:
    escena = _con_control()
    codigo = _codigo(escena)
    _teclear(escena, codigo)
    assert _modo(escena) == "control"
    assert all(codigo not in texto for _, texto in escena.canal.vistos)
    assert not escena.canal.borrados  # no hubo mensaje que borrar


def test_rnf45_un_codigo_malo_por_teclado_cuenta_y_al_quinto_bloquea() -> None:
    escena = _con_control()
    malo = "000000" if _codigo(escena) != "000000" else "111111"
    escena.enviar(ADMIN, "🛠 Control")
    for _ in range(5):
        for digito in malo:
            escena.tocar(ADMIN, f"pin:{digito}")
    assert _modo(escena) == "mi_espacio"
    assert "bloqueado" in escena.ultimo(ADMIN)
    for digito in _codigo(escena):
        escena.tocar(ADMIN, f"pin:{digito}")
    assert _modo(escena) == "mi_espacio"  # bloqueado: ni el bueno entra


def test_rnf45_borrar_en_vacio_no_rompe_y_el_septimo_toque_se_ignora() -> None:
    escena = _con_control()
    escena.enviar(ADMIN, "🛠 Control")
    escena.tocar(ADMIN, "pin:b")
    assert escena.ultimo(ADMIN).endswith("○ ○ ○ ○ ○ ○")
    escena.tocar(ADMIN, "pin:1")
    escena.tocar(ADMIN, "pin:b")
    assert escena.ultimo(ADMIN).endswith("○ ○ ○ ○ ○ ○")
    for digito in _codigo(escena):
        escena.tocar(ADMIN, f"pin:{digito}")
    antes = len(escena.canal.vistos)
    escena.tocar(ADMIN, "pin:1")  # ya se abrió: no hay nada esperando
    assert len(escena.canal.vistos) == antes


def test_rnf45_el_teclado_solo_responde_a_la_administracion() -> None:
    escena = _con_control().con_miembro()
    escena.sesiones.codigo.clear()
    antes = len(escena.canal.vistos)
    escena.tocar("200", "pin:1")
    assert len(escena.canal.vistos) == antes


def test_rnf45_cancelar_y_respaldo_escrito() -> None:
    escena = _con_control()
    escena.enviar(ADMIN, "🛠 Control")
    escena.tocar(ADMIN, "pin:x")
    assert "Cancelado" in escena.ultimo(ADMIN)
    escena.enviar(ADMIN, "🛠 Control")
    escena.tocar(ADMIN, "pin:r")
    assert "respaldo" in escena.ultimo(ADMIN)
    escena.enviar(ADMIN, RESPALDO, id_="91")
    assert _modo(escena) == "control" and (ADMIN, "91") in escena.canal.borrados
