"""Configuración por variables de entorno (C09: configuración separada del código)."""

import base64
import binascii
import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

# nombre:proveedor:GB[:máximo por objeto en MB]. El nombre es el de la sección en rclone.conf.
CUENTAS = "rag-gmail:google:5,rag-mega:mega:20,rag-box:box:10:250"


class ErrorDeConfiguracion(ValueError):
    """Una variable de entorno tiene un valor que no sirve."""


@dataclass(frozen=True)
class CuentaConfigurada:
    nombre: str
    proveedor: str
    capacidad: int
    maximo_objeto: int


@dataclass(frozen=True)
class AjustesAlmacen:
    clave_maestra: bytes = field(repr=False)
    rclone: Path
    rclone_config: Path | None  # semilla; la copia viva va cifrada en la base
    cuentas: tuple[CuentaConfigurada, ...]
    copias: int = 1  # ADR-022


@dataclass(frozen=True)
class AjustesIA:
    clave: str = field(repr=False)
    modelo: str  # transcribe, describe y resume
    verificador: str  # la segunda escucha que autoriza a borrar un audio
    organizar: str = field(default="", repr=False)  # su propia clave; si falta, la otra
    tope_usd: float = 5.0  # gasto máximo al mes (DO-07)


@dataclass(frozen=True)
class AjustesRecepcion:
    token: str = field(repr=False)
    admin: str
    almacen: AjustesAlmacen
    url_publica: str | None
    ia: AjustesIA | None = None  # sin clave no se analiza nada
    contexto_minutos: int = 5  # sin envíos, se organiza lo recibido (AC-14)
    # Para archivos de más de 20 MB (ADR-053): el api_id y el api_hash de my.telegram.org.
    api_de_telegram: tuple[int, str] | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Ajustes:
    database_url: str | None = field(repr=False)  # lleva la contraseña (RNF-28)
    host: str
    puerto: int
    nivel_log: str
    migrar_al_arrancar: bool
    recepcion: AjustesRecepcion | None = None  # solo si hay token de Telegram


def _puerto(texto: str) -> int:
    if not texto.isdecimal() or not 1 <= int(texto) <= 65535:
        raise ErrorDeConfiguracion("PORT debe ser un número entre 1 y 65535")
    return int(texto)


def _nivel(texto: str) -> str:
    nivel = texto.upper()
    if nivel not in logging.getLevelNamesMapping():
        raise ErrorDeConfiguracion("RAG_NIVEL_LOG debe ser DEBUG, INFO, WARNING o ERROR")
    return nivel


def _clave_maestra(texto: str) -> bytes:
    try:
        clave = base64.b64decode(texto, validate=True)
    except binascii.Error:
        clave = b""
    if len(clave) != 32:
        raise ErrorDeConfiguracion("RAG_CLAVE_MAESTRA debe ser de 32 bytes en base64")
    return clave


def _cuenta(texto: str) -> CuentaConfigurada:
    partes = texto.strip().split(":")
    if len(partes) not in (3, 4) or not all(partes) or not all(p.isdecimal() for p in partes[2:]):
        raise ErrorDeConfiguracion("RAG_CUENTAS: nombre:proveedor:GB[:MB], separadas por comas")
    capacidad = int(partes[2]) * 10**9
    maximo = int(partes[3]) * 10**6 if len(partes) == 4 else capacidad
    return CuentaConfigurada(partes[0], partes[1], capacidad, maximo)


def _exigir(entorno: Mapping[str, str], *nombres: str) -> None:
    for nombre in nombres:
        if not entorno.get(nombre):
            raise ErrorDeConfiguracion(f"falta {nombre}")


def clave_maestra(entorno: Mapping[str, str]) -> bytes:
    _exigir(entorno, "RAG_CLAVE_MAESTRA")
    return _clave_maestra(entorno["RAG_CLAVE_MAESTRA"].strip())


def admin_telegram(entorno: Mapping[str, str]) -> str:
    _exigir(entorno, "RAG_ADMIN_TELEGRAM_ID")
    admin = entorno["RAG_ADMIN_TELEGRAM_ID"].strip()
    if not admin.isdecimal():
        raise ErrorDeConfiguracion("RAG_ADMIN_TELEGRAM_ID es el número que identifica la cuenta")
    return admin


def cargar_almacen(entorno: Mapping[str, str]) -> AjustesAlmacen:
    clave = clave_maestra(entorno)
    # Sin archivo de cuentas se arranca sin nubes y todas se conectan desde el bot (ADR-052).
    semilla = entorno.get("RAG_RCLONE_CONFIG")
    puestas = (entorno.get("RAG_CUENTAS") or CUENTAS).split(",") if semilla else []
    cuentas = tuple(_cuenta(c) for c in puestas)
    texto = (entorno.get("RAG_COPIAS") or "1").strip()
    if texto not in ("1", "2"):
        raise ErrorDeConfiguracion("RAG_COPIAS debe ser 1 o 2")
    if cuentas and len({c.proveedor for c in cuentas}) < int(texto):
        raise ErrorDeConfiguracion("RAG_CUENTAS necesita un proveedor distinto por cada copia")
    return AjustesAlmacen(
        clave_maestra=clave,
        rclone=Path(entorno.get("RAG_RCLONE") or "rclone"),
        rclone_config=Path(semilla) if semilla else None,
        cuentas=cuentas,
        copias=int(texto),
    )


def _ia(entorno: Mapping[str, str]) -> AjustesIA | None:
    clave = entorno.get("RAG_GEMINI_API_KEY_TRANSCRIBIR") or entorno.get("RAG_GEMINI_API_KEY")
    if not clave or not clave.strip():
        return None
    organizar = (entorno.get("RAG_GEMINI_API_KEY_ORGANIZAR") or "").strip()
    return AjustesIA(
        clave=clave.strip(),
        organizar=organizar or clave.strip(),
        modelo=entorno.get("RAG_IA_MODELO") or "gemini-flash-lite-latest",
        verificador=entorno.get("RAG_IA_VERIFICADOR") or "gemini-flash-latest",
        tope_usd=_tope(entorno),
    )


def _tope(entorno: Mapping[str, str]) -> float:
    texto = (entorno.get("RAG_IA_TOPE_USD") or "5").strip()
    if not texto.replace(".", "", 1).isdecimal():
        raise ErrorDeConfiguracion("RAG_IA_TOPE_USD es un número de dólares, por ejemplo 5")
    return float(texto)


def _minutos(entorno: Mapping[str, str]) -> int:
    texto = (entorno.get("RAG_CONTEXTO_MINUTOS") or "5").strip()
    if not texto.isdecimal() or not 1 <= int(texto) <= 1440:
        raise ErrorDeConfiguracion("RAG_CONTEXTO_MINUTOS va de 1 a 1440")
    return int(texto)


def _api_de_telegram(entorno: Mapping[str, str]) -> tuple[int, str] | None:
    numero = (entorno.get("RAG_TELEGRAM_API_ID") or "").strip()
    huella = (entorno.get("RAG_TELEGRAM_API_HASH") or "").strip()
    if not numero and not huella:
        return None
    if not numero.isdecimal() or not huella:
        raise ErrorDeConfiguracion(
            "RAG_TELEGRAM_API_ID y RAG_TELEGRAM_API_HASH van juntas, como salen en my.telegram.org"
        )
    return int(numero), huella


def _recepcion(entorno: Mapping[str, str]) -> AjustesRecepcion | None:
    token = entorno.get("RAG_TELEGRAM_TOKEN")
    if not token:
        return None
    _exigir(entorno, "RAG_DATABASE_URL", "RAG_ADMIN_TELEGRAM_ID")
    admin = entorno["RAG_ADMIN_TELEGRAM_ID"].strip()
    if not admin.isdecimal():
        raise ErrorDeConfiguracion("RAG_ADMIN_TELEGRAM_ID es el número que identifica la cuenta")
    url = entorno.get("RAG_URL_PUBLICA") or entorno.get("RENDER_EXTERNAL_URL")
    return AjustesRecepcion(
        token=token.strip(),
        admin=admin,
        almacen=cargar_almacen(entorno),
        url_publica=url.rstrip("/") if url else None,
        ia=_ia(entorno),
        contexto_minutos=_minutos(entorno),
        api_de_telegram=_api_de_telegram(entorno),
    )


def cargar(entorno: Mapping[str, str]) -> Ajustes:
    return Ajustes(
        database_url=entorno.get("RAG_DATABASE_URL") or None,
        host=entorno.get("RAG_HOST") or "127.0.0.1",
        puerto=_puerto(entorno.get("PORT") or "8000"),
        nivel_log=_nivel(entorno.get("RAG_NIVEL_LOG") or "INFO"),
        migrar_al_arrancar=entorno.get("RAG_MIGRAR_AL_ARRANCAR") == "1",
        recepcion=_recepcion(entorno),
    )
