"""RQF-59: la administración reparte el tope de IA entre espacios, desde Control."""

from tests.unit.test_recepcion import ADMIN, Escena


def test_rqf59_control_pone_y_quita_la_parte_de_un_espacio() -> None:
    escena = Escena().con_miembro()
    escena.abrir_control()
    miembro = escena.directorio.personas["200"]
    escena.tocar(ADMIN, f"ctl:u:{miembro.usuario_id.hex}")
    assert "IA sin límite" in escena.ultimo(ADMIN)
    boton = next(d for d in escena.canal.botones[ADMIN] if d.startswith("ctl:ia:"))
    hexa = boton.rsplit(":", 1)[1]
    escena.tocar(ADMIN, boton)
    escena.tocar(ADMIN, f"ctl:iap:{hexa}:25")
    assert "25%" in escena.ultimo(ADMIN)
    assert list(escena.administracion.partes.values()) == [25]
    escena.tocar(ADMIN, f"ctl:iap:{hexa}:0")
    assert list(escena.administracion.partes.values()) == [None]
