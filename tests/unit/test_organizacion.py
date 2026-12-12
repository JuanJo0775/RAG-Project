"""RQF-16 a RQF-18: validar lo que propone la IA y reutilizar antes de crear (C05 §5)."""

from datetime import date
from uuid import uuid7

from rag.dominio.busqueda import llano
from rag.dominio.organizacion import (
    MAXIMO_DE_VALORES,
    Catalogo,
    Dimension,
    Entidad,
    Valor,
    aparece,
    clave,
    fecha_del_elemento,
    fecha_legible,
    leer_propuestas,
    resolver,
    tipo_de_relacion,
    verificar_origen,
)

ASIGNATURA = Dimension(uuid7(), "Asignatura")
CASTELLANO = Entidad(uuid7(), "Castellano", ASIGNATURA.id, "valor", ("español",))
UNIDAD_1 = Entidad(uuid7(), "Unidad 1", None, "valor", ())
CATALOGO = Catalogo((ASIGNATURA,), (CASTELLANO, UNIDAD_1))


def _valor(nombre: str, dimension: str = "asignatura", origen: str = "usuario") -> Valor:
    return Valor(nombre, dimension, "valor", origen, 0.9, "lo dijo")


def test_rqf17_igual_sin_mayusculas_tildes_ni_espacios_se_reutiliza() -> None:
    for escrito in ("castellano", "  CASTELLANO ", "Espanol"):
        hecho = resolver(CATALOGO, [_valor(escrito)])
        assert [(v.entidad, v.estado) for v in hecho.valores] == [(CASTELLANO, "confirmada")]
        assert hecho.entidades_nuevas == () and hecho.alias_nuevos == ()


def test_rqf17_una_errata_evidente_se_reutiliza_y_queda_como_alias() -> None:
    hecho = resolver(CATALOGO, [_valor("Castelano")])
    assert hecho.valores[0].entidad == CASTELLANO
    assert hecho.alias_nuevos == ((CASTELLANO.id, "Castelano"),)


def test_rqf17_lo_parecido_que_no_es_errata_queda_propuesto_y_no_se_duplica() -> None:
    hecho = resolver(CATALOGO, [_valor("Lengua castellana")])
    assert [(v.entidad, v.estado) for v in hecho.valores] == [(CASTELLANO, "propuesta")]
    assert hecho.entidades_nuevas == ()


def test_los_numeros_distinguen_una_unidad_de_otra() -> None:
    hecho = resolver(CATALOGO, [_valor("Unidad 2", "")])
    assert [e.nombre for e in hecho.entidades_nuevas] == ["Unidad 2"]
    assert hecho.valores[0].entidad != UNIDAD_1


def test_rqf16_lo_nombrado_crea_su_dimension_y_lo_inferido_no() -> None:
    hecho = resolver(CATALOGO, [_valor("9B", "Grupo"), _valor("lectura", "Tema", "inferido")])
    assert [d.nombre for d in hecho.dimensiones_nuevas] == ["Grupo"]
    grupo, lectura = hecho.entidades_nuevas
    assert grupo.dimension == hecho.dimensiones_nuevas[0].id and lectura.dimension is None
    assert [v.estado for v in hecho.valores] == ["confirmada", "propuesta"]


def test_no_mas_de_tres_dimensiones_nuevas_de_una_vez() -> None:
    hecho = resolver(Catalogo((), ()), [_valor(f"v{n}", f"Eje {'abcde'[n]}") for n in range(5)])
    assert len(hecho.dimensiones_nuevas) == 3
    assert [e.dimension for e in hecho.entidades_nuevas][3:] == [None, None]


def test_dos_formas_de_lo_mismo_en_un_envio_son_una_sola_entidad() -> None:
    hecho = resolver(Catalogo((), ()), [_valor("Taller", ""), _valor("TALLER", "")])
    assert len(hecho.entidades_nuevas) == 1 and len(hecho.valores) == 1


def test_rqf16_una_propuesta_bien_formada_se_lee_entera() -> None:
    [propuesta] = leer_propuestas(
        {
            "elementos": [
                {
                    "id": "n1",
                    "titulo": "  Taller de lectura  ",
                    "fecha": {"valor": "2026-07-12", "precision": "dia", "origen": "usuario"},
                    "valores": [
                        {
                            "nombre": "Castellano",
                            "dimension": "Asignatura",
                            "clase": "valor",
                            "origen": "usuario",
                            "confianza": 0.9,
                            "evidencia": "clase de castellano",
                        }
                    ],
                }
            ]
        },
        {"n1"},
    )
    assert (propuesta.id, propuesta.titulo) == ("n1", "Taller de lectura")
    assert (propuesta.fecha, propuesta.precision, propuesta.origen_fecha) == (
        date(2026, 7, 12),
        "dia",
        "usuario",
    )
    assert propuesta.valores[0].nombre == "Castellano"


def test_adr015_lo_que_no_valida_se_descarta() -> None:
    mala = {
        "id": "n1",
        "titulo": "x" * 500,
        "fecha": {"valor": "2026-13-45", "precision": "siglo", "origen": "dios"},
        "valores": [
            {"nombre": "", "clase": "valor"},
            {"nombre": "ok", "clase": "orden", "origen": "raro", "confianza": "alta"},
            *({"nombre": f"e{n}", "clase": "valor"} for n in range(500)),
            "no soy un objeto",
        ],
    }
    [propuesta] = leer_propuestas({"elementos": [mala, {"id": "inventado"}, 7]}, {"n1"})
    assert len(propuesta.titulo) == 120 and propuesta.fecha is None
    primero = propuesta.valores[0]
    assert (primero.nombre, primero.clase, primero.origen, primero.confianza) == (
        "ok",
        "valor",
        "inferido",
        0.5,
    )
    assert len(propuesta.valores) == MAXIMO_DE_VALORES
    assert leer_propuestas({"elementos": "x"}, {"n1"}) == []
    assert leer_propuestas({}, {"n1"}) == []


def test_adr015_el_origen_se_comprueba_contra_lo_dicho_y_lo_escrito() -> None:
    valor = _valor("Castellano")
    assert verificar_origen(valor, "clase de CASTELLANO", "").origen == "usuario"
    assert verificar_origen(valor, "", "Área: castellano").origen == "documento"
    assert verificar_origen(valor, "nada", "nada").origen == "inferido"
    assert verificar_origen(_valor("x", origen="inferido"), "x", "x").origen == "inferido"


def test_las_relaciones_salen_de_la_lista_cerrada_de_c01() -> None:
    assert tipo_de_relacion("acontecimiento", "foto") == "es_evidencia_de"
    assert tipo_de_relacion("acontecimiento", "documento") == "es_material_de"
    assert tipo_de_relacion("valor", "foto") == "pertenece_a"
    assert tipo_de_relacion("persona", "nota") == "hace_referencia_a"


def test_sin_fecha_queda_la_de_envio_y_se_dice_segun_su_precision() -> None:
    enviado = date(2026, 12, 12)
    assert fecha_del_elemento(None, None, "inferido", enviado) == (enviado, "dia", "envio")
    copiada = fecha_del_elemento(enviado, "dia", "inferido", enviado)
    assert copiada == (enviado, "dia", "envio")
    assert fecha_del_elemento(enviado, "dia", "usuario", enviado)[2] == "usuario"
    assert fecha_legible(date(2026, 7, 1), "mes") == "julio 2026"
    assert fecha_legible(date(2026, 7, 1), "anio") == "2026"
    assert fecha_legible(date(2026, 7, 12), "dia") == "12 jul 2026"


def test_lo_nuevo_queda_en_el_catalogo_para_lo_siguiente() -> None:
    hecho = resolver(CATALOGO, [_valor("Castelano"), _valor("Lectura", "")])
    assert [e.nombre for e in hecho.catalogo.entidades][-1] == "Lectura"
    assert "Castelano" in hecho.catalogo.entidades[0].alias


def test_un_simbolo_no_separa_un_grupo_y_la_palabra_propia_basta() -> None:
    grupo = Entidad(uuid7(), "9B", None, "valor")
    assert resolver(Catalogo((), (grupo,)), [_valor("9°B", "")]).entidades_nuevas == ()
    assert aparece(("9B",), llano("asistencia 9°B"))
    assert aparece(("Boda Ramírez",), llano("el matrimonio de los Ramírez"))
    assert not aparece(("Torta de chocolate",), llano("una torta de vainilla"))


def test_el_nucleo_compara_como_la_base_para_no_chocar_con_ella() -> None:
    """Dos claves distintas aquí e iguales en la base harían fallar el envío para siempre."""
    existente = Dimension(uuid7(), "Año lectivo")
    hecho = resolver(Catalogo((existente,), ()), [_valor("2026", "año  lectivo.")])
    assert hecho.dimensiones_nuevas == () and hecho.entidades_nuevas[0].dimension == existente.id
    dos = resolver(Catalogo((), ()), [_valor("Ana", "Persona"), _valor("Luis", "persona:")])
    assert [d.nombre for d in dos.dimensiones_nuevas] == ["Persona"]


def test_un_nombre_o_una_dimension_sin_letras_no_se_guardan() -> None:
    hecho = resolver(Catalogo((), ()), [_valor("!!!"), _valor("???"), _valor("Ana", "...")])
    assert [e.nombre for e in hecho.entidades_nuevas] == ["Ana"]
    assert hecho.dimensiones_nuevas == () and hecho.entidades_nuevas[0].dimension is None


def test_un_curso_dicho_con_palabras_es_el_mismo() -> None:
    assert clave("Noveno B") == clave("9°B") == clave("grado 9 b").removeprefix("grado ") == "9b"
    assert clave("octavo A") == "8a"
    assert clave("primero de mayo") == "primero de mayo"  # sin letra de curso no se toca


def test_dos_cosas_que_comparten_parte_del_nombre_no_se_unen() -> None:
    choco = Entidad(uuid7(), "Torta de chocolate", None, "valor")
    hecho = resolver(Catalogo((), (choco,)), [_valor("Torta de vainilla", "")])
    assert [e.nombre for e in hecho.entidades_nuevas] == ["Torta de vainilla"]
