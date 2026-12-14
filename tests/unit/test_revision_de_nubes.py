"""RQF-80 a RQF-83: lo que la persona ve cuando una nube falta, no sirve o hay que cambiarla."""

import asyncio

from rag.aplicacion.conexion_de_cuentas import ConexionDeCuentas
from tests.unit.test_cuentas_desde_el_bot import _ficha, _montar
from tests.unit.test_recepcion import ADMIN, Escena
from tests.unit.test_trabajador import Escena as EscenaDeTrabajo


def test_rqf82_con_una_sola_nube_la_doble_copia_guarda_una_y_lo_dice() -> None:
    escena = EscenaDeTrabajo()
    escena.cuentas.pop()
    escena.cola.agregar(copias=2)
    asyncio.run(escena.trabajador.procesar_pendientes())
    assert len(escena.cola.hechas) == 1 and escena.cuentas[0].objetos
    assert "una sola copia" in " ".join(t for _, t in escena.canal.enviados)


def test_rqf83_sin_nube_lo_enviado_queda_pendiente_y_se_explica_una_vez() -> None:
    escena = EscenaDeTrabajo()
    escena.cuentas.clear()
    escena.cola.agregar()
    escena.cola.agregar(nombre="otra.jpg")
    asyncio.run(escena.trabajador.procesar_pendientes())
    dichos = " ".join(t for _, t in escena.canal.enviados)
    assert not escena.cola.hechas and dichos.count("ninguna nube conectada") == 1


def test_rqf83_al_conectar_se_despierta_lo_pendiente() -> None:
    conexion, _, _, _ = _montar()
    despertadas: list[bool] = []

    async def al_conectar() -> None:
        despertadas.append(True)

    conexion.al_conectar = al_conectar
    ficha = _ficha(conexion.enlace("koofr"))
    assert asyncio.run(conexion.conectar(ficha, "yo@correo.test", "buena")) == "lista"
    assert despertadas == [True]


def _renovable(conexion: ConexionDeCuentas) -> list[str]:
    return [clave for clave, _ in conexion.renovables()]


def test_rqf81_una_conectada_puede_cambiar_sus_claves() -> None:
    conexion, conector, _, avisos = _montar()
    assert _renovable(conexion) == []
    ficha = _ficha(conexion.enlace("koofr"))
    asyncio.run(conexion.conectar(ficha, "yo@correo.test", "buena"))
    assert _renovable(conexion) == ["koofr"] and conexion.enlace("koofr") is None
    ficha = _ficha(conexion.enlace("koofr", renueva=True))
    assert asyncio.run(conexion.conectar(ficha, "otro@correo.test", "buena")) == "lista"
    assert "volvió a quedar conectada" in avisos[-1]
    assert conector.pedidos[-1][1] == "otro@correo.test"


def test_rqf80_el_canal_publico_se_explica_y_el_codigo_sigue_sirviendo() -> None:
    conexion, _, _, avisos = _montar()
    codigo = conexion.codigo()
    assert codigo is not None and conexion.es_codigo(codigo)
    assert not asyncio.run(conexion.canal_recibido("-100", codigo, publico=True))
    assert "público" in avisos[-1] and conexion.es_codigo(codigo)


def test_rqf81_control_deja_cancelar_una_salida() -> None:
    escena = Escena(con_conexion=True)
    escena.abrir_control()
    escena.tocar(ADMIN, "ctl:desok:rag-mega")
    escena.tocar(ADMIN, "ctl:nub")
    assert "ctl:can:rag-mega" in " ".join(escena.canal.botones[ADMIN])
    escena.tocar(ADMIN, "ctl:can:rag-mega")
    assert not escena.cuentas[1].saliendo
    assert "se queda conectada" in escena.ultimo(ADMIN)
