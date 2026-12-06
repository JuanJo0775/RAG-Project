"""RNF-41 (ADR-009): las dependencias apuntan hacia adentro."""

import ast
import sys
from pathlib import Path

import pytest

import rag

RAIZ = Path(rag.__file__).parent

# Capas del núcleo y los paquetes propios que cada una puede importar.
PERMITIDAS = {
    "dominio": ("rag.dominio",),
    "puertos": ("rag.dominio", "rag.puertos"),
    "aplicacion": ("rag.dominio", "rag.puertos", "rag.aplicacion"),
}


def importaciones(codigo: str) -> set[str]:
    """Nombres completos importados; las relativas se marcan con un punto."""
    nombres: set[str] = set()
    for nodo in ast.walk(ast.parse(codigo)):
        if isinstance(nodo, ast.Import):
            nombres.update(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            if nodo.level:
                nombres.add("." * nodo.level + (nodo.module or ""))
            else:
                nombres.update(f"{nodo.module}.{alias.name}" for alias in nodo.names)
    return nombres


def prohibidas(codigo: str, capa: str) -> set[str]:
    """Importaciones que la capa no admite: terceros, capas externas o relativas."""
    return {
        nombre
        for nombre in importaciones(codigo)
        if nombre.split(".")[0] not in sys.stdlib_module_names
        and not any(nombre == p or nombre.startswith(f"{p}.") for p in PERMITIDAS[capa])
    }


@pytest.mark.parametrize("capa", PERMITIDAS)
def test_la_capa_solo_depende_hacia_adentro(capa: str) -> None:
    archivos = sorted((RAIZ / capa).rglob("*.py"))
    assert archivos, f"no se encontró la capa {capa}"
    errores = {
        str(a.relative_to(RAIZ)): fallos
        for a in archivos
        if (fallos := prohibidas(a.read_text(encoding="utf-8"), capa))
    }
    assert errores == {}


@pytest.mark.parametrize(
    "codigo",
    [
        "import telegram",
        "from rag.adaptadores import canal",
        "from rag import adaptadores",
        "from .. import adaptadores",
    ],
)
def test_detecta_una_dependencia_hacia_afuera(codigo: str) -> None:
    assert prohibidas(codigo, "dominio")


def test_admite_biblioteca_estandar_y_la_propia_capa() -> None:
    codigo = "import uuid\nfrom datetime import datetime\nfrom rag.dominio import x"
    assert prohibidas(codigo, "dominio") == set()
