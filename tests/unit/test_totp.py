"""RQF-67, RNF-49, RNF-50: el código de la app autenticadora y los de respaldo."""

import base64
from datetime import UTC, datetime

from rag.dominio.totp import (
    codigo,
    codigos_de_respaldo,
    huella,
    nuevo_secreto,
    paso_de,
    uri,
    verificar,
)

SECRETO_RFC = base64.b32encode(b"12345678901234567890").decode()


def en(segundos: int) -> datetime:
    return datetime.fromtimestamp(segundos, UTC)


def test_rnf50_vectores_del_rfc_6238() -> None:
    assert codigo(SECRETO_RFC, paso_de(en(59))) == "287082"
    assert codigo(SECRETO_RFC, paso_de(en(1111111109))) == "081804"
    assert codigo(SECRETO_RFC, paso_de(en(1111111111))) == "050471"


def test_rnf50_acepta_el_codigo_vigente_y_devuelve_su_paso() -> None:
    ahora = en(1111111109)
    assert verificar(SECRETO_RFC, "081804", ahora, 0) == paso_de(ahora)


def test_rnf50_no_acepta_el_mismo_paso_dos_veces() -> None:
    ahora = en(1111111109)
    paso = verificar(SECRETO_RFC, "081804", ahora, 0)
    assert paso is not None
    assert verificar(SECRETO_RFC, "081804", ahora, paso) is None


def test_rnf50_ventana_de_mas_menos_un_paso() -> None:
    ahora = en(1111111109)
    anterior = codigo(SECRETO_RFC, paso_de(ahora) - 1)
    siguiente = codigo(SECRETO_RFC, paso_de(ahora) + 1)
    lejano = codigo(SECRETO_RFC, paso_de(ahora) - 2)
    assert verificar(SECRETO_RFC, anterior, ahora, 0) is not None
    assert verificar(SECRETO_RFC, siguiente, ahora, 0) is not None
    assert verificar(SECRETO_RFC, lejano, ahora, 0) is None


def test_rnf50_un_texto_que_no_es_un_codigo_no_entra() -> None:
    ahora = en(1111111109)
    for texto in ("", "abc123", "08180", "0818044", " 081804 x"):
        assert verificar(SECRETO_RFC, texto, ahora, 0) is None
    assert verificar(SECRETO_RFC, " 081804 ", ahora, 0) is not None  # espacios al copiar


def test_rnf49_el_secreto_es_base32_de_160_bits_y_distinto_cada_vez() -> None:
    uno, dos = nuevo_secreto(), nuevo_secreto()
    assert uno != dos
    assert len(base64.b32decode(uno)) == 20


def test_rnf49_respaldo_son_10_distintos() -> None:
    codigos = codigos_de_respaldo()
    assert len(codigos) == len(set(codigos)) == 10
    assert all(len(c) == 11 and c[5] == "-" for c in codigos)


def test_rnf49_la_huella_del_respaldo_depende_de_la_clave_maestra() -> None:
    codigo_ = codigos_de_respaldo()[0]
    uno, otra = bytes(32), bytes([1]) * 32
    primera, segunda = huella(codigo_, uno), huella(codigo_, bytes(32))
    assert primera == segunda  # determinista: con la misma clave sale lo mismo
    assert huella(codigo_, uno) != huella(codigo_, otra)  # sin la clave no se puede adivinar
    assert huella(codigo_, uno) != codigo_ and len(huella(codigo_, uno)) == 64


def test_rqf67_la_uri_para_la_app_no_lleva_espacios() -> None:
    enlace = uri(SECRETO_RFC, "Administración")
    assert enlace.startswith("otpauth://totp/") and " " not in enlace
    assert f"secret={SECRETO_RFC}" in enlace and "issuer=RAG" in enlace
