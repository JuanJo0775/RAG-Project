"""RQF-65, AC-04, AC-15, RNF-45: la depuración y el vaciado sobre PostgreSQL."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

import psycopg

from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.bandeja import BandejaPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import en_espacio
from rag.adaptadores.postgres.depuracion import DepuracionesPostgres
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.adaptadores.postgres.espacios import EspaciosPostgres
from rag.adaptadores.postgres.exportacion import ExportacionPostgres
from rag.adaptadores.postgres.mantenimiento import MantenimientoPostgres
from rag.adaptadores.postgres.operacion import InstantaneasPostgres, VerificacionesPostgres
from rag.adaptadores.postgres.respaldo import exportar_con_marca
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Persona
from tests.integracion.conftest import ejecutar

GB = 10**9
AHORA = datetime(2026, 12, 11, 12, tzinfo=UTC)


async def _admin(base: str, remitente: str, nombre: str) -> Persona:
    return await DirectorioPostgres(base).crear_administrador("telegram", remitente, nombre)


async def _llenar(base: str, persona: Persona, n: int = 1) -> UUID:
    """Un archivo con dos copias, una recepción con su tarea y una invitación."""
    foto = Adjunto("foto", f"r{n}", f"f{n}.jpg", 10, True)
    mensaje = Mensaje("telegram", "100", str(n), "100", "Ana", True, "", AHORA, (foto,))
    await BandejaPostgres(base).registrar(persona, mensaje, (foto,))
    archivo = uuid7()
    async with en_espacio(base, persona.espacio_id) as c:
        await c.execute(
            "INSERT INTO archivo (id, espacio_id, huella, tamano, clave, conservado)"
            " VALUES (%s, %s, %s, 10, '\\x00', true)",
            (archivo, persona.espacio_id, f"h{n}"),
        )
        for cuenta in ("a", "b"):
            await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada, tamano)"
                " VALUES (%s, %s, %s, %s, 'x', 10)",
                (persona.espacio_id, archivo, cuenta, f"obj{n}"),
            )
    return archivo


async def _sql(base: str, consulta: str, *datos: object) -> list[tuple[object, ...]]:
    async with await psycopg.AsyncConnection.connect(base) as c:
        cursor = await c.execute(consulta, datos)
        return await cursor.fetchall() if cursor.description else []


async def _filas_del_espacio(base: str, espacio_id: UUID) -> dict[str, int]:
    tablas = await _sql(
        base,
        "SELECT table_name FROM information_schema.columns WHERE column_name = 'espacio_id'"
        " AND table_schema = 'public' AND table_name <> 'espacio'",
    )
    cuentas = {}
    for (tabla,) in tablas:
        consulta = f"SELECT count(*) FROM {tabla} WHERE espacio_id = %s"  # noqa: S608 - tablas del esquema
        (n,) = (await _sql(base, consulta, espacio_id))[0]
        cuentas[str(tabla)] = int(str(n))
    return cuentas


def test_rqf65_depurar_deja_cero_filas_en_toda_tabla_con_espacio_id(base: str) -> None:
    async def caso() -> None:
        ana = await _admin(base, "100", "Ana")
        espacios, repositorio = EspaciosPostgres(base), MantenimientoPostgres(base)
        await espacios.redimensionar(ana, 2 * GB)
        estudio = await espacios.crear(ana, "Estudio", 3 * GB)
        persona = await espacios.activar(ana, estudio)
        assert persona is not None
        await espacios.invitar(persona, "h1", AHORA + timedelta(hours=1))
        await _llenar(base, persona)
        antes = await _filas_del_espacio(base, estudio)
        assert antes["copia"] == 2 and antes["tarea"] == 1 and antes["membresia"] == 1
        await espacios.borrar(persona, "Estudio", AHORA)
        assert await repositorio.vencidos(AHORA + timedelta(days=6)) == []
        [vencido] = await repositorio.vencidos(AHORA + timedelta(days=7))
        assert (vencido.espacio_id, vencido.entero) == (estudio, True)
        objetos = await repositorio.objetos_de(estudio)
        assert sorted(objetos) == [("a", "obj1"), ("b", "obj1")]
        assert await repositorio.borrar_filas(estudio, True, objetos)
        assert all(n == 0 for n in (await _filas_del_espacio(base, estudio)).values())
        assert await _sql(base, "SELECT 1 FROM espacio WHERE id = %s", estudio) == []

    ejecutar(caso())


def test_rqf65_depurar_devuelve_el_tamano_a_la_asignacion_y_no_toca_otros_espacios(
    base: str,
) -> None:
    async def caso() -> None:
        ana, beto = await _admin(base, "100", "Ana"), await _admin(base, "200", "Beto")
        espacios, repositorio = EspaciosPostgres(base), MantenimientoPostgres(base)
        await espacios.redimensionar(ana, 2 * GB)
        estudio = await espacios.crear(ana, "Estudio", 3 * GB)
        persona = await espacios.activar(ana, estudio)
        assert persona is not None
        await _llenar(base, persona)
        await _llenar(base, beto)
        await espacios.borrar(persona, "Estudio", AHORA)
        assert (await espacios.cupo(ana)).repartido == 5 * GB
        objetos = await repositorio.objetos_de(estudio)
        assert await repositorio.borrar_filas(estudio, True, objetos)
        assert (await espacios.cupo(ana)).repartido == 2 * GB
        assert (await _filas_del_espacio(base, beto.espacio_id))["copia"] == 2

    ejecutar(caso())


def test_rqf65_vaciar_deja_el_espacio_sin_archivos_ni_objetos_y_conserva_miembros(
    base: str,
) -> None:
    async def caso() -> None:
        ana = await _admin(base, "100", "Ana")
        espacios, repositorio = EspaciosPostgres(base), MantenimientoPostgres(base)
        await espacios.invitar(ana, "h1", AHORA + timedelta(hours=1))
        await _llenar(base, ana)
        await espacios.vaciar(ana, "ana")
        [vencido] = await repositorio.vencidos(AHORA)
        assert (vencido.espacio_id, vencido.entero) == (ana.espacio_id, False)
        objetos = await repositorio.objetos_de(ana.espacio_id)
        assert await repositorio.borrar_filas(ana.espacio_id, False, objetos)
        filas = await _filas_del_espacio(base, ana.espacio_id)
        assert {t: filas[t] for t in ("archivo", "copia", "tarea", "recepcion")} == {
            "archivo": 0,
            "copia": 0,
            "tarea": 0,
            "recepcion": 0,
        }
        assert filas["membresia"] == 1 and filas["invitacion"] == 1  # lo demás se queda
        marca = await _sql(
            base, "SELECT vaciar_pendiente FROM espacio WHERE id = %s", ana.espacio_id
        )
        assert marca == [(False,)]
        assert await repositorio.vencidos(AHORA) == []

    ejecutar(caso())


def test_rqf65_no_se_borran_las_filas_si_aparecio_una_copia_o_hay_una_tarea_en_curso(
    base: str,
) -> None:
    async def caso() -> None:
        ana, repositorio = await _admin(base, "100", "Ana"), MantenimientoPostgres(base)
        archivo = await _llenar(base, ana)
        viejos = await repositorio.objetos_de(ana.espacio_id)
        async with en_espacio(base, ana.espacio_id) as c:  # llegó otra copia después de listar
            await c.execute(
                "INSERT INTO copia (espacio_id, archivo_id, cuenta, objeto, huella_cifrada, tamano)"
                " VALUES (%s, %s, 'c', 'nueva', 'x', 10)",
                (ana.espacio_id, archivo),
            )
        assert not await repositorio.borrar_filas(ana.espacio_id, False, viejos)
        todos = await repositorio.objetos_de(ana.espacio_id)
        assert ("c", "nueva") in todos
        await _sql(
            base,
            "UPDATE tarea SET estado = 'en_curso', bloqueada_hasta = %s",
            AHORA + timedelta(hours=1),
        )
        assert not await repositorio.borrar_filas(ana.espacio_id, False, todos)
        await _sql(base, "UPDATE tarea SET estado = 'hecha', bloqueada_hasta = NULL")
        assert await repositorio.borrar_filas(ana.espacio_id, False, todos)

    ejecutar(caso())


def test_rqf65_proxima_es_la_fecha_mas_cercana_o_ahora_si_hay_un_vaciado(base: str) -> None:
    async def caso() -> None:
        ana, repositorio = await _admin(base, "100", "Ana"), MantenimientoPostgres(base)
        espacios = EspaciosPostgres(base)
        assert await repositorio.proxima() is None
        await espacios.redimensionar(ana, GB)
        otro = await espacios.crear(ana, "Otro", GB)
        persona = await espacios.activar(ana, otro)
        assert persona is not None
        await espacios.borrar(persona, "Otro", AHORA)
        assert await repositorio.proxima() == AHORA + timedelta(days=7)
        await _sql(base, "UPDATE espacio SET vaciar_pendiente = true WHERE id = %s", ana.espacio_id)
        proxima = await repositorio.proxima()
        assert proxima is not None and proxima < AHORA  # un vaciado pendiente es para ya

    ejecutar(caso())


def test_rqf65_depurar_y_vaciar_devuelven_su_espacio_a_las_cuentas(base: str) -> None:
    async def caso() -> None:
        ana, repositorio = await _admin(base, "100", "Ana"), MantenimientoPostgres(base)
        await _llenar(base, ana)  # dos copias de 10 bytes, en las cuentas a y b
        await _sql(base, "INSERT INTO uso_de_cuenta VALUES ('a', 25), ('b', 40)")
        objetos = await repositorio.objetos_de(ana.espacio_id)
        assert await repositorio.borrar_filas(ana.espacio_id, False, objetos)
        usos = await _sql(base, "SELECT cuenta, usado FROM uso_de_cuenta ORDER BY cuenta")
        assert usos == [("a", 15), ("b", 30)]  # lo de otros espacios se queda

    ejecutar(caso())


def test_rqf45_rqf46_depurar_borra_las_copias_y_conserva_texto_y_rastro(base: str) -> None:
    async def caso() -> None:
        ana = await _admin(base, "100", "Ana")
        archivo = await _llenar(base, ana)
        await _sql(base, "UPDATE tarea SET estado = 'hecha', archivo_id = %s", archivo)
        await _sql(base, "INSERT INTO uso_de_cuenta VALUES ('a', 10), ('b', 10)")
        repo, depuraciones = MantenimientoPostgres(base), DepuracionesPostgres(base)
        assert await depuraciones.pedir(ana, [archivo]) == 1
        assert await depuraciones.pedir(ana, [archivo]) == 0  # no se pide dos veces
        assert await repo.proxima() is not None
        [pedido] = await repo.originales_por_depurar()
        assert sorted(pedido.objetos) == [("a", "obj1"), ("b", "obj1")]
        assert await repo.cerrar_depuracion(pedido)
        assert await repo.originales_por_depurar() == []
        assert await _sql(base, "SELECT 1 FROM copia") == []
        assert await _sql(base, "SELECT sum(usado)::int FROM uso_de_cuenta") == [(0,)]
        [guardado] = await CatalogoPostgres(base).listar(ana)
        assert guardado.depurado and guardado.visible.startswith("🗑") and guardado.tamano == 10
        eventos = (
            "SELECT antes ->> 'huella', antes ->> 'nombre' FROM evento WHERE accion = 'depurar'"
        )
        assert await _sql(base, eventos) == [("h1", "f1.jpg")]
        assert await depuraciones.citados(ana) == set()

    ejecutar(caso())


def test_rqf45_volver_a_enviarlo_espera_al_borrado_y_lo_guarda_de_nuevo(base: str) -> None:
    async def caso() -> None:
        ana = await _admin(base, "100", "Ana")
        archivo = await _llenar(base, ana)
        await _sql(base, "UPDATE tarea SET estado = 'hecha', archivo_id = %s", archivo)
        repo, archivos = MantenimientoPostgres(base), RepositorioPostgres(base)
        assert await DepuracionesPostgres(base).pedir(ana, [archivo]) == 1
        [pedido] = await repo.originales_por_depurar()
        assert (await archivos.registrar(ana.espacio_id, "h1", 10, b"\x00")).depurandose
        assert await repo.cerrar_depuracion(pedido)
        assert not (await archivos.registrar(ana.espacio_id, "h1", 10, b"\x00")).depurandose
        [guardado] = await CatalogoPostgres(base).listar(ana)
        assert not guardado.depurado

    ejecutar(caso())


def test_rqf45_lo_que_se_esta_procesando_no_se_puede_depurar(base: str) -> None:
    async def caso() -> None:
        ana = await _admin(base, "100", "Ana")
        archivo = await _llenar(base, ana)
        await _sql(base, "UPDATE tarea SET archivo_id = %s", archivo)
        assert await DepuracionesPostgres(base).pedir(ana, [archivo]) == 0

    ejecutar(caso())


def test_rnf23_rnf26_instantaneas_y_copias_por_verificar(base: str) -> None:
    async def caso() -> None:
        ana = await _admin(base, "100", "Ana")
        archivo = await _llenar(base, ana)
        hechas, copias = InstantaneasPostgres(base), VerificacionesPostgres(base)
        assert await hechas.marca_de_la_ultima() == ""
        await hechas.anotar("instantanea-20261213-1200.cifrado", "a", "m1")
        assert await hechas.marca_de_la_ultima() == "m1"
        assert await hechas.todas() == [("instantanea-20261213-1200.cifrado", "a")]
        await hechas.olvidar("instantanea-20261213-1200.cifrado", "a")
        assert await hechas.todas() == []
        manana = datetime(2100, 1, 1, tzinfo=UTC)
        [una] = await copias.por_verificar(manana)  # solo una fracción por vez
        assert una.archivo_id == archivo
        await copias.marcar_verificada(archivo, una.copia.cuenta, manana)
        [otra] = await copias.por_verificar(manana)
        assert otra.copia.cuenta != una.copia.cuenta

    ejecutar(caso())
    primera, marca = exportar_con_marca(base)
    assert primera and marca == exportar_con_marca(base)[1]


def test_rqf47_exporta_lo_del_espacio_sin_claves_ni_ajeno(base: str) -> None:
    async def caso() -> None:
        ana, beto = await _admin(base, "100", "Ana"), await _admin(base, "200", "Beto")
        await _llenar(base, ana)
        await _llenar(base, beto, 2)
        tablas = await ExportacionPostgres(base).filas(ana)
        [archivo] = tablas["archivo"]
        assert '"h1"' in archivo and "clave" not in archivo
        assert not any('"h2"' in x for lineas in tablas.values() for x in lineas)

    ejecutar(caso())
