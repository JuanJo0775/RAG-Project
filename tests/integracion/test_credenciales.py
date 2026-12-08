"""RNF-27: la configuración de las cuentas vive cifrada en la base y sobrevive a un reinicio."""

from pathlib import Path

import psycopg

from rag.adaptadores.cifrado import Boveda
from rag.adaptadores.postgres.credenciales import ConfiguracionDeCuentas
from tests.integracion.conftest import ejecutar


def abrir(base: str, tmp: Path, nombre: str, semilla: str) -> ConfiguracionDeCuentas:
    (tmp / "semilla.conf").write_text(semilla)
    return ConfiguracionDeCuentas(
        base, Boveda(bytes(32)), tmp / "semilla.conf", tmp / nombre / "rclone.conf"
    )


def test_el_permiso_renovado_sobrevive_y_una_semilla_nueva_lo_reemplaza(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        primero = abrir(base, tmp_path, "a", "token = viejo")
        await primero.preparar()
        assert primero.ruta.read_text() == "token = viejo"
        primero.ruta.write_text("token = renovado")  # lo que hace rclone con Box
        await primero.guardar_si_cambio()

        reiniciado = abrir(base, tmp_path, "b", "token = viejo")
        await reiniciado.preparar()
        assert reiniciado.ruta.read_text() == "token = renovado"

        reconectado = abrir(base, tmp_path, "c", "token = reconectado")
        await reconectado.preparar()
        assert reconectado.ruta.read_text() == "token = reconectado"

    ejecutar(caso())
    with psycopg.connect(base) as c:
        filas = c.execute("SELECT contenido FROM credencial").fetchall()
    assert len(filas) == 1 and b"token" not in filas[0][0]


def test_el_respaldo_usa_la_configuracion_vigente_sin_pisarla(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        assert await abrir(base, tmp_path, "a", "local").abrir_vigente() is False

        servicio = abrir(base, tmp_path, "b", "token = del-servicio")
        await servicio.preparar()

        # En el PC la semilla puede ser otra (o estar vieja): no debe reemplazar la vigente.
        portatil = abrir(base, tmp_path, "c", "token = viejo-del-portatil")
        assert await portatil.abrir_vigente() is True
        assert portatil.ruta.read_text() == "token = del-servicio"
        portatil.ruta.write_text("token = renovado")
        await portatil.guardar_si_cambio()

        reiniciado = abrir(base, tmp_path, "d", "token = del-servicio")
        await reiniciado.preparar()
        assert reiniciado.ruta.read_text() == "token = renovado"

    ejecutar(caso())
