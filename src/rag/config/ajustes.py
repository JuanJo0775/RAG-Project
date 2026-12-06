"""Configuración por variables de entorno (C09: configuración separada del código)."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field


class ErrorDeConfiguracion(ValueError):
    """Una variable de entorno tiene un valor que no sirve."""


@dataclass(frozen=True)
class Ajustes:
    database_url: str | None = field(repr=False)  # lleva la contraseña (RNF-28)
    host: str
    puerto: int
    nivel_log: str
    migrar_al_arrancar: bool


def _puerto(texto: str) -> int:
    if not texto.isdecimal() or not 1 <= int(texto) <= 65535:
        raise ErrorDeConfiguracion("PORT debe ser un número entre 1 y 65535")
    return int(texto)


def _nivel(texto: str) -> str:
    nivel = texto.upper()
    if nivel not in logging.getLevelNamesMapping():
        raise ErrorDeConfiguracion("RAG_NIVEL_LOG debe ser DEBUG, INFO, WARNING o ERROR")
    return nivel


def cargar(entorno: Mapping[str, str]) -> Ajustes:
    return Ajustes(
        database_url=entorno.get("RAG_DATABASE_URL") or None,
        host=entorno.get("RAG_HOST") or "127.0.0.1",
        puerto=_puerto(entorno.get("PORT") or "8000"),
        nivel_log=_nivel(entorno.get("RAG_NIVEL_LOG") or "INFO"),
        migrar_al_arrancar=entorno.get("RAG_MIGRAR_AL_ARRANCAR") == "1",
    )
