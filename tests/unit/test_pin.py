"""RQF-68: PIN opcional, tras 12 h sin uso y antes de borrar; 5 fallos bloquean."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid7

from tests.unit.test_recepcion import ADMIN, Escena


def _marcar(escena: Escena, pin: str, quien: str = ADMIN) -> None:
    for digito in pin:
        escena.tocar(quien, f"pin:{digito}")


def _con_pin(pin: str = "135790") -> Escena:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "/pin")
    _marcar(escena, pin)
    _marcar(escena, pin)
    assert "PIN activado" in escena.ultimo(ADMIN)
    return escena


def test_rqf68_sin_pin_nada_cambia() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.reloj.hora += timedelta(days=3)
    escena.enviar(ADMIN, "/estado")
    assert "PIN" not in escena.ultimo(ADMIN)


def test_rqf68_tras_12_horas_pide_el_pin_antes_de_responder() -> None:
    escena = _con_pin()
    escena.reloj.hora += timedelta(hours=11)
    escena.enviar(ADMIN, "/estado")
    assert "PIN" not in escena.ultimo(ADMIN)
    escena.reloj.hora += timedelta(hours=13)
    escena.enviar(ADMIN, "/estado")
    assert "Marca tu PIN" in escena.ultimo(ADMIN)
    _marcar(escena, "135790")
    escena.enviar(ADMIN, "/estado")
    assert "PIN" not in escena.ultimo(ADMIN)


def test_rqf68_cinco_fallos_bloquean_24_horas() -> None:
    escena = _con_pin()
    escena.reloj.hora += timedelta(hours=13)
    escena.enviar(ADMIN, "/estado")
    for _ in range(5):
        _marcar(escena, "000000")
    assert "bloqueado" in escena.ultimo(ADMIN)
    escena.enviar(ADMIN, "/estado")
    assert "bloqueado" in escena.ultimo(ADMIN)
    escena.reloj.hora += timedelta(hours=25)
    escena.enviar(ADMIN, "/estado")
    assert "Marca tu PIN" in escena.ultimo(ADMIN)


def test_rqf68_antes_de_borrar_pide_el_pin_aunque_este_activo() -> None:
    escena = _con_pin()
    escena.reloj.hora += timedelta(minutes=10)
    escena.tocar(ADMIN, "esp:vaciar")
    assert "Marca tu PIN" in escena.ultimo(ADMIN)
    _marcar(escena, "135790")
    escena.tocar(ADMIN, "esp:vaciar")
    assert "Marca tu PIN" not in escena.ultimo(ADMIN)


def test_rqf68_el_pin_escrito_se_borra_y_no_se_guarda() -> None:
    escena = _con_pin()
    escena.reloj.hora += timedelta(hours=13)
    escena.enviar(ADMIN, "/estado")
    escena.enviar(ADMIN, "135790", id_="555")
    assert (ADMIN, "555") in escena.canal.borrados
    assert all("135790" not in m.texto for m, _ in escena.bandeja.recibidos.values())


def test_rqf68_dos_pin_distintos_no_activan_y_se_puede_quitar() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "/pin")
    _marcar(escena, "111111")
    _marcar(escena, "222222")
    assert "No coinciden" in escena.ultimo(ADMIN)
    _marcar(escena, "333333")
    _marcar(escena, "333333")
    escena.tocar(ADMIN, "pinm:quitar")
    _marcar(escena, "333333")
    assert "Quité tu PIN" in escena.ultimo(ADMIN)


def test_rqf68_control_quita_un_pin_olvidado() -> None:
    escena = _con_pin()
    usuario = escena.directorio.personas[ADMIN].usuario_id
    escena.abrir_control()
    escena.tocar(ADMIN, f"ctl:sinpin:{usuario.hex}")
    assert usuario not in escena.pines.filas


def test_rqf68_bloqueado_no_se_lee_aunque_se_estuviera_usando() -> None:
    escena = _con_pin()
    escena.tocar(ADMIN, "pinm:quitar")
    for _ in range(5):
        _marcar(escena, "000000")
    escena.enviar(ADMIN, "/estado")
    assert "bloqueado" in escena.ultimo(ADMIN)


def test_rqf68_un_acierto_no_levanta_un_bloqueo_recien_puesto() -> None:
    escena = _con_pin()
    usuario = escena.directorio.personas[ADMIN].usuario_id
    escena.tocar(ADMIN, "pinm:quitar")  # quedó esperando el PIN
    hasta = escena.reloj.hora + timedelta(hours=24)
    # Otro intento simultáneo acaba de bloquear.
    escena.pines.filas[usuario] = replace(escena.pines.filas[usuario], bloqueado_hasta=hasta)
    _marcar(escena, "135790")
    assert "bloqueado" in escena.ultimo(ADMIN)
    assert escena.pines.filas[usuario].bloqueado_hasta == hasta
    assert escena.pines.filas[usuario].huella is not None


def test_rqf68_borrar_un_archivo_pide_el_pin() -> None:
    escena = _con_pin()
    escena.reloj.hora += timedelta(minutes=10)
    escena.tocar(ADMIN, f"borsi:{uuid7().hex}")
    assert "Marca tu PIN" in escena.ultimo(ADMIN)


def test_rqf68_el_nombre_que_confirma_un_borrado_pide_el_pin() -> None:
    escena = _con_pin()
    escena.tocar(ADMIN, "esp:vaciar")
    assert "nombre exacto" in escena.ultimo(ADMIN)
    escena.reloj.hora += timedelta(hours=1)
    escena.enviar(ADMIN, "cualquier nombre")
    assert "Marca tu PIN" in escena.ultimo(ADMIN)
