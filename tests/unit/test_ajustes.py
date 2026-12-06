import pytest

from rag.config.ajustes import ErrorDeConfiguracion, cargar


def test_valores_por_defecto() -> None:
    ajustes = cargar({})
    assert ajustes.database_url is None
    assert (ajustes.host, ajustes.puerto, ajustes.nivel_log) == ("127.0.0.1", 8000, "INFO")
    assert ajustes.migrar_al_arrancar is False


def test_lee_cada_variable() -> None:
    ajustes = cargar(
        {
            "RAG_DATABASE_URL": "postgresql://u@h/d",
            "RAG_HOST": "::1",
            "PORT": "9000",
            "RAG_NIVEL_LOG": "debug",
            "RAG_MIGRAR_AL_ARRANCAR": "1",
        }
    )
    assert ajustes.database_url == "postgresql://u@h/d"
    assert (ajustes.host, ajustes.puerto, ajustes.nivel_log) == ("::1", 9000, "DEBUG")
    assert ajustes.migrar_al_arrancar is True


@pytest.mark.parametrize(
    ("variable", "valor"),
    [("PORT", "abc"), ("PORT", "70000"), ("RAG_NIVEL_LOG", "ruidoso")],
)
def test_un_valor_invalido_nombra_la_variable(variable: str, valor: str) -> None:
    with pytest.raises(ErrorDeConfiguracion, match=variable):
        cargar({variable: valor})


def test_rnf28_la_url_de_la_base_no_aparece_al_imprimir() -> None:
    ajustes = cargar({"RAG_DATABASE_URL": "postgresql://u:clave-secreta@h/d"})
    assert "clave-secreta" not in repr(ajustes)
