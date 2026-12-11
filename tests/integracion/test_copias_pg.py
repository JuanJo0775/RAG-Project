"""RQF-61: cambiar entre una y dos copias por espacio, con reposición y retiro por la cola."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import psycopg
import pytest

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.adaptadores.postgres.mantenimiento import MantenimientoPostgres
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.mantenimiento import Mantenimiento
from rag.dominio.persona import Persona
from rag.puertos.espacios import LimiteExcedido
from tests.integracion.conftest import ejecutar
from tests.unit.dobles import CuentaFalsa
from tests.unit.dobles_canal import RelojFalso

GB = 10**9
# Los ajustes se encolan con el reloj de la base: el reloj de la prueba va un poco adelante.
AHORA = datetime.now(UTC) + timedelta(minutes=10)


class Mundo:
    def __init__(self, base: str, tmp: Path) -> None:
        self.base, self.tmp = base, tmp
        self.cuentas = [
            CuentaFalsa("a", "uno", 10**6, 10**6),
            CuentaFalsa("b", "dos", 10**6, 10**6),
        ]
        self.archivos = RepositorioPostgres(base)
        self.almacen = Almacen(self.cuentas, CifradorAesGcm(bytes(32)), self.archivos)
        self.reloj = RelojFalso()
        self.reloj.hora = AHORA
        self.servicio = Mantenimiento(
            MantenimientoPostgres(base), self.cuentas, self.reloj, self.almacen, self.archivos
        )
        self.directorio = DirectorioPostgres(base)
        self.espacios = EspaciosPostgres(base)

    async def persona(self) -> Persona:
        return await self.directorio.crear_administrador("telegram", "100", "Ana")

    async def guardar(self, persona: Persona, nombre: str, copias: int) -> UUID:
        origen = self.tmp / nombre
        origen.write_bytes(nombre.encode() * 50)
        archivo = await self.almacen.conservar(persona.espacio_id, origen, "usuario:x", copias)
        return archivo.id

    async def sql(self, consulta: str, *datos: object) -> list[tuple[object, ...]]:
        async with await psycopg.AsyncConnection.connect(self.base) as c:
            cursor = await c.execute(consulta, datos)
            return await cursor.fetchall() if cursor.description else []

    async def copias(self, archivo: UUID) -> list[str]:
        filas = await self.sql(
            "SELECT cuenta FROM copia WHERE archivo_id = %s ORDER BY cuenta", archivo
        )
        return [str(f[0]) for f in filas]

    async def ajustes(self) -> list[tuple[object, ...]]:
        return await self.sql("SELECT accion, estado FROM ajuste_copia ORDER BY accion")


def test_rqf61_pasar_a_dos_copias_encola_una_reposicion_por_archivo(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        await mundo.guardar(ana, "uno", 1)
        await mundo.guardar(ana, "dos", 1)
        await mundo.guardar(ana, "tres", 2)  # ya tiene dos: no necesita nada
        assert await mundo.directorio.archivos_por_ajustar(ana, 2) == 2
        assert await mundo.directorio.archivos_por_ajustar(ana, 1) == 1
        await mundo.directorio.elegir_copias(ana, 2)
        assert await mundo.ajustes() == [("reponer", "pendiente")] * 2
        espacio = await mundo.directorio.espacio(ana)
        assert espacio.copias == 2

    ejecutar(caso())


def test_rqf61_no_cabe_el_doble_se_rechaza_sin_encolar(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        await mundo.guardar(ana, "uno", 1)
        # El espacio apenas cabe lo que ya tiene; con dos copias se pasaría.
        await mundo.sql("UPDATE espacio SET tamano_bytes = 300 WHERE id = %s", ana.espacio_id)
        with pytest.raises(LimiteExcedido) as error:
            await mundo.directorio.elegir_copias(ana, 2)
        assert error.value.motivo == "ocupado"
        assert await mundo.ajustes() == []
        assert (await mundo.directorio.espacio(ana)).copias is None

    ejecutar(caso())


def test_rqf61_volver_a_una_copia_cancela_las_reposiciones_pendientes(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        await mundo.guardar(ana, "uno", 1)
        await mundo.directorio.elegir_copias(ana, 2)
        assert await mundo.ajustes() == [("reponer", "pendiente")]
        await mundo.directorio.elegir_copias(ana, 1)  # se arrepiente antes de que corra
        assert await mundo.ajustes() == []  # nada que reponer ni que retirar

    ejecutar(caso())


def test_rqf61_reponer_crea_la_segunda_copia_verificada_en_otro_proveedor(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        archivo = await mundo.guardar(ana, "uno", 1)
        (primera,) = await mundo.copias(archivo)
        await mundo.directorio.elegir_copias(ana, 2)
        assert await mundo.servicio.ajustar_copias() == 1
        copias = await mundo.copias(archivo)
        assert sorted(copias) == ["a", "b"] and primera in copias
        iguales = {next(iter(c.objetos.values())) for c in mundo.cuentas}
        assert len(iguales) == 1  # el mismo objeto cifrado en las dos nubes
        assert await mundo.ajustes() == [("reponer", "hecha")]

    ejecutar(caso())


def test_rqf61_retirar_borra_el_objeto_sobrante_y_su_fila_y_conserva_una(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        await mundo.directorio.elegir_copias(ana, 2)
        archivo = await mundo.guardar(ana, "uno", 2)
        assert len(await mundo.copias(archivo)) == 2
        await mundo.directorio.elegir_copias(ana, 1)
        assert await mundo.servicio.ajustar_copias() == 1
        quedan = await mundo.copias(archivo)
        assert len(quedan) == 1
        con_objeto = [c.nombre for c in mundo.cuentas if c.objetos]
        assert con_objeto == quedan  # el objeto sobrante se borró de la nube

    ejecutar(caso())


def test_rqf61_la_cuota_fisica_sube_al_reponer_y_baja_al_retirar(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        await mundo.guardar(ana, "uno", 1)

        async def ocupado() -> int:
            (resumen,) = await mundo.espacios.listar(ana)
            return resumen.ocupado_bytes

        una = await ocupado()
        await mundo.directorio.elegir_copias(ana, 2)
        await mundo.servicio.ajustar_copias()
        assert await ocupado() == 2 * una
        await mundo.directorio.elegir_copias(ana, 1)
        await mundo.servicio.ajustar_copias()
        assert await ocupado() == una

    ejecutar(caso())


def test_rqf61_un_ajuste_que_falla_se_reintenta_mas_tarde(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        archivo = await mundo.guardar(ana, "uno", 1)
        await mundo.directorio.elegir_copias(ana, 2)
        mundo.cuentas[1].caida = True
        assert await mundo.servicio.ajustar_copias() == 0
        fila = await mundo.sql("SELECT estado, intentos, no_antes_de FROM ajuste_copia")
        assert fila[0][0] == "pendiente" and fila[0][1] == 1
        assert fila[0][2] > AHORA  # type: ignore[operator]
        assert await mundo.servicio.ajustar_copias() == 0  # todavía no toca: espera
        mundo.cuentas[1].caida = False
        mundo.reloj.hora = AHORA + timedelta(hours=2)
        assert await mundo.servicio.ajustar_copias() == 1
        assert len(await mundo.copias(archivo)) == 2

    ejecutar(caso())


def test_rqf61_reponer_comprueba_la_cuota_al_usar_no_solo_al_encolar(
    base: str, tmp_path: Path
) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        archivo = await mundo.guardar(ana, "uno", 1)
        await mundo.directorio.elegir_copias(ana, 2)  # cabía al pedirlo
        await mundo.sql("UPDATE espacio SET tamano_bytes = 200 WHERE id = %s", ana.espacio_id)
        assert await mundo.servicio.ajustar_copias() == 0  # ahora ya no cabe
        assert len(await mundo.copias(archivo)) == 1
        assert await mundo.ajustes() == [("reponer", "pendiente")]
        await mundo.sql("UPDATE espacio SET tamano_bytes = 10000 WHERE id = %s", ana.espacio_id)
        mundo.reloj.hora = AHORA + timedelta(hours=2)
        assert await mundo.servicio.ajustar_copias() == 1  # al liberar espacio, se completa

    ejecutar(caso())


def test_rqf61_un_ajuste_cancelado_ya_no_es_vigente(base: str, tmp_path: Path) -> None:
    async def caso() -> None:
        mundo = Mundo(base, tmp_path)
        ana = await mundo.persona()
        await mundo.guardar(ana, "uno", 1)
        await mundo.directorio.elegir_copias(ana, 2)
        (pendiente,) = await mundo.servicio._repositorio.ajustes_pendientes(  # noqa: SLF001
            AHORA + timedelta(hours=1)
        )
        repositorio = MantenimientoPostgres(base)
        assert await repositorio.ajuste_vigente(pendiente.id)
        await mundo.directorio.elegir_copias(ana, 1)  # cambia de idea
        assert not await repositorio.ajuste_vigente(pendiente.id)

    ejecutar(caso())
