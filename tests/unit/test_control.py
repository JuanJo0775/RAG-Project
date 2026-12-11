"""RQF-67, RNF-49, RNF-50: Control exige un código de app autenticadora y se cierra solo."""

from uuid import UUID, uuid7

from rag.dominio import totp
from rag.dominio.persona import Persona
from rag.puertos.segundo_paso import Factor
from tests.unit.test_recepcion import ADMIN, CLAVE, Escena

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
