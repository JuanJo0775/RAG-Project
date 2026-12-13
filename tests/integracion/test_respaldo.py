"""RNF-20, RNF-26: con el disco y la clave maestra se recuperan datos y originales."""

import base64
import uuid
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

import rag.__main__ as arranque
from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.respaldo import DERIVADAS, TABLAS
from rag.adaptadores.rclone import CuentaRclone
from rag.aplicacion.almacen import Almacen
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.puertos.cuenta import CuentaDeAlmacen
from rag.respaldo import BaseNoVacia, RestauracionIncompleta, respaldar, restaurar
from tests.integracion.conftest import ejecutar
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture
from tests.unit.dobles import CuentaFalsa

CLAVE = bytes(range(32))
CONTENIDO = b"contenido ficticio del taller " * 100


@pytest.fixture
def otra_base(base_vacia: str) -> Iterator[str]:
    nombre = f"rag_test_{uuid.uuid4().hex}"
    with psycopg.connect(base_vacia, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nombre)))
        try:
            yield make_conninfo(base_vacia, dbname=nombre)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(nombre)))


async def sembrar(base: str, origen: Path, cuentas: Sequence[CuentaDeAlmacen]) -> None:
    persona = await DirectorioPostgres(base).crear_administrador("telegram", "100", "Ana Ficticia")
    adjunto = Adjunto("documento", "ref", "../../plan: taller?.pdf", len(CONTENIDO))
    bandeja = BandejaPostgres(base)
    mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", datetime.now(UTC), (adjunto,))
    await bandeja.registrar(persona, mensaje, (adjunto,))
    tarea = await bandeja.tomar(datetime.now(UTC).replace(year=2100))
    assert tarea is not None
    almacen = Almacen(cuentas, CifradorAesGcm(CLAVE), RepositorioPostgres(base), copias=2)
    origen.write_bytes(CONTENIDO)
    archivo = await almacen.conservar(persona.espacio_id, origen, tarea.actor)
    await bandeja.terminar(tarea, archivo.id)


def filas(base: str) -> dict[str, int]:
    with psycopg.connect(base) as c:
        return {
            tabla: c.execute(
                sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(tabla))
            ).fetchone()[0]  # type: ignore[index]
            for tabla in TABLAS
        }


def test_las_tablas_del_respaldo_son_todas_las_del_esquema(base: str) -> None:
    with psycopg.connect(base) as c:
        del_esquema = {
            fila[0]
            for fila in c.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        }
    assert del_esquema - {"alembic_version"} == set(TABLAS) | set(DERIVADAS)


def test_ciclo_completo_sin_nubes_al_restaurar(base: str, otra_base: str, tmp_path: Path) -> None:
    disco, salida = tmp_path / "disco", tmp_path / "salida"
    cuentas = [CuentaFalsa("a", "uno", 10**9, 10**9), CuentaFalsa("b", "dos", 10**9, 10**9)]
    ejecutar(sembrar(base, tmp_path / "original", cuentas))

    primera = ejecutar(respaldar(base, CLAVE, cuentas, disco))
    segunda = ejecutar(respaldar(base, CLAVE, cuentas, disco))
    assert (primera.copiados, primera.ya_estaban, primera.fallidos) == (1, 0, 0)
    assert (segunda.copiados, segunda.ya_estaban, segunda.fallidos) == (0, 1, 0)
    for archivo in disco.rglob("*"):
        if archivo.is_file():
            datos = archivo.read_bytes()
            assert CONTENIDO[:60] not in datos and b"Ana Ficticia" not in datos

    assert restaurar(otra_base, CLAVE, disco, salida) == 1
    assert filas(otra_base) == filas(base)
    [recuperado] = [p for p in salida.rglob("*") if p.is_file()]
    assert recuperado.read_bytes() == CONTENIDO
    assert recuperado.is_relative_to(salida) and recuperado.name.endswith("plan_ taller_.pdf")
    with pytest.raises(BaseNoVacia):
        restaurar(otra_base, CLAVE, disco, salida)


def test_con_una_copia_danada_usa_la_otra_y_sin_ninguna_lo_dice(base: str, tmp_path: Path) -> None:
    cuentas = [CuentaFalsa("a", "uno", 10**9, 10**9), CuentaFalsa("b", "dos", 10**9, 10**9)]
    ejecutar(sembrar(base, tmp_path / "original", cuentas))
    cuentas[0].caida = cuentas[1].corrompe = True
    malo = ejecutar(respaldar(base, CLAVE, cuentas, tmp_path / "disco"))
    assert (malo.copiados, malo.fallidos) == (0, 1)
    assert list((tmp_path / "disco" / "originales").iterdir()) == []
    cuentas[1].corrompe = False
    bueno = ejecutar(respaldar(base, CLAVE, cuentas, tmp_path / "disco"))
    assert (bueno.copiados, bueno.fallidos) == (1, 0)


def test_si_falta_un_original_en_el_disco_lo_dice(
    base: str, otra_base: str, tmp_path: Path
) -> None:
    cuentas = [CuentaFalsa("a", "uno", 10**9, 10**9), CuentaFalsa("b", "dos", 10**9, 10**9)]
    ejecutar(sembrar(base, tmp_path / "original", cuentas))
    ejecutar(respaldar(base, CLAVE, cuentas, tmp_path / "disco"))
    for objeto in (tmp_path / "disco" / "originales").iterdir():
        objeto.unlink()
    with pytest.raises(RestauracionIncompleta):
        restaurar(otra_base, CLAVE, tmp_path / "disco", tmp_path / "salida")


def test_los_comandos_con_rclone_real(
    base: str,
    otra_base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for nube in ("uno", "dos"):
        (tmp_path / nube).mkdir()
    config = tmp_path / "rclone.conf"
    config.write_text(
        "".join(
            f"[{nube}]\ntype = alias\nremote = {(tmp_path / nube).as_posix()}\n"
            for nube in ("uno", "dos")
        )
    )
    cuentas = [
        CuentaRclone(nube, nube, nube, 10**9, 10**9, ejecutable, config) for nube in ("uno", "dos")
    ]
    ejecutar(sembrar(base, tmp_path / "original", cuentas))
    monkeypatch.setattr(arranque, "configurar_registro", lambda _: None)
    monkeypatch.delenv("RAG_TELEGRAM_TOKEN", raising=False)
    monkeypatch.setenv("RAG_CLAVE_MAESTRA", base64.b64encode(CLAVE).decode())
    monkeypatch.setenv("RAG_RCLONE_CONFIG", str(config))
    monkeypatch.setenv("RAG_RCLONE", str(ejecutable))
    monkeypatch.setenv("RAG_CUENTAS", "uno:uno:1,dos:dos:1")
    disco, salida = str(tmp_path / "disco"), tmp_path / "salida"

    monkeypatch.setenv("RAG_DATABASE_URL", base)
    assert arranque.main(["respaldar", disco]) == 0
    monkeypatch.setenv("RAG_DATABASE_URL", otra_base)
    assert arranque.main(["restaurar", disco, str(salida)]) == 0
    [recuperado] = [p for p in salida.rglob("*") if p.is_file()]
    assert recuperado.read_bytes() == CONTENIDO
