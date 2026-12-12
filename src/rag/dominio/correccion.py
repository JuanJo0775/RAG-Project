"""Lo que la persona corrige respondiendo a un mensaje (C05 §7, C07 §6)."""

import re
from dataclasses import dataclass, replace
from datetime import date
from typing import Any

from rag.dominio.organizacion import CLASES, LARGO_DEL_NOMBRE, LARGO_DEL_TITULO, Valor, clave

PRECISIONES = ("dia", "mes", "anio")
MAXIMO_DE_CAMBIOS = 8
_AFIRMA = {"si", "si es lo mismo", "es lo mismo", "claro", "correcto", "si es la nueva"}
_NIEGA = {"no", "no es lo mismo", "es otra", "es otro", "son distintos", "son distintas"}
_DIRECTA = re.compile(r"^\s*(t[ií]tulo|fecha)\s*:\s*(.+)$", re.IGNORECASE)


@dataclass(frozen=True)
class Correccion:
    titulo: str = ""
    fecha: date | None = None
    precision: str | None = None
    quitar: tuple[str, ...] = ()
    poner: tuple[Valor, ...] = ()

    @property
    def vacia(self) -> bool:
        return not (self.titulo or self.fecha or self.quitar or self.poner)


def leer_si_no(texto: str) -> bool | None:
    """Solo cuando no dice nada más: «no, era de julio» es una corrección."""
    dicho = " ".join(re.sub(r"[^\w ]", " ", clave(texto)).split())
    return True if dicho in _AFIRMA else False if dicho in _NIEGA else None


def _texto(valor: Any, largo: int) -> str:
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.replace("\0", "").split())[:largo].strip()


def _fecha(valor: Any, precision: Any) -> tuple[date | None, str | None]:
    try:
        fecha = date.fromisoformat(str(valor))
    except ValueError:
        return None, None
    if precision not in PRECISIONES or not 1900 <= fecha.year <= 2100:
        return None, None
    return fecha, precision


def leer_correccion(datos: Any) -> Correccion:
    """De lo que respondió la IA, solo lo que tiene forma de cambio (ADR-015)."""
    if not isinstance(datos, dict):
        return Correccion()
    crudo_fecha, crudo_quitar, crudo_poner = (datos.get(k) for k in ("fecha", "quitar", "poner"))
    cuando: dict[str, Any] = crudo_fecha if isinstance(crudo_fecha, dict) else {}
    quitar: list[Any] = crudo_quitar if isinstance(crudo_quitar, list) else []
    poner: list[Any] = crudo_poner if isinstance(crudo_poner, list) else []
    valores = []
    for crudo in poner[:MAXIMO_DE_CAMBIOS]:
        if isinstance(crudo, dict) and (nombre := _texto(crudo.get("nombre"), LARGO_DEL_NOMBRE)):
            clase = crudo.get("clase")
            valores.append(
                Valor(
                    nombre,
                    _texto(crudo.get("dimension"), LARGO_DEL_NOMBRE),
                    clase if clase in CLASES else "valor",
                    "usuario",
                    1.0,
                    "",
                )
            )
    return Correccion(
        _texto(datos.get("titulo"), LARGO_DEL_TITULO),
        *_fecha(cuando.get("valor"), cuando.get("precision")),
        tuple(q for q in (_texto(v, LARGO_DEL_NOMBRE) for v in quitar) if q)[:MAXIMO_DE_CAMBIOS],
        tuple(valores),
    )


def leer_directa(texto: str) -> Correccion:
    """Sin IA (espacio sensible): «título: …» o «fecha: 10/07/2026»."""
    hallado = _DIRECTA.match(texto)
    if not hallado:
        return Correccion()
    que, valor = clave(hallado[1]), hallado[2].strip()
    if que == "titulo":
        return Correccion(titulo=_texto(valor, LARGO_DEL_TITULO))
    if partes := re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", valor):
        valor = f"{partes[3]}-{int(partes[2]):02}-{int(partes[1]):02}"
    fecha, precision = _fecha(valor, "dia")
    return replace(Correccion(), fecha=fecha, precision=precision)
