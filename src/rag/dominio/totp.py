"""Código de un solo uso de una app autenticadora, RFC 6238, con la biblioteca estándar."""

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import datetime
from urllib.parse import quote

PERIODO = 30
DIGITOS = 6
VENTANA = 1


def nuevo_secreto() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def paso_de(momento: datetime) -> int:
    return int(momento.timestamp()) // PERIODO


def codigo(secreto: str, paso: int) -> str:
    clave = base64.b32decode(secreto)
    # RFC 4226/6238: las apps autenticadoras exigen HMAC-SHA1; no protege una contraseña.
    algoritmo = hashlib.sha1  # NOSONAR
    resumen = hmac.new(clave, struct.pack(">Q", paso), algoritmo).digest()  # NOSONAR
    desplazamiento = resumen[-1] & 0x0F
    numero = struct.unpack(">I", resumen[desplazamiento : desplazamiento + 4])[0] & 0x7FFFFFFF
    return str(numero % 10**DIGITOS).zfill(DIGITOS)


def verificar(secreto: str, texto: str, ahora: datetime, ultimo_paso: int) -> int | None:
    """El paso aceptado, o None. Un paso ya usado no vuelve a servir."""
    intento = texto.strip()
    if len(intento) != DIGITOS or not intento.isdecimal():
        return None
    actual = paso_de(ahora)
    for paso in range(actual - VENTANA, actual + VENTANA + 1):
        if paso > ultimo_paso and hmac.compare_digest(codigo(secreto, paso), intento):
            return paso
    return None


def uri(secreto: str, cuenta: str, emisor: str = "RAG") -> str:
    etiqueta = quote(f"{emisor}:{cuenta}")
    return f"otpauth://totp/{etiqueta}?secret={secreto}&issuer={quote(emisor)}"


def codigos_de_respaldo(cantidad: int = 10) -> list[str]:
    alfabeto = "abcdefghjkmnpqrstuvwxyz23456789"  # sin letras que se confunden
    return [
        "-".join("".join(secrets.choice(alfabeto) for _ in range(5)) for _ in range(2))
        for _ in range(cantidad)
    ]


def huella(texto: str, clave: bytes) -> str:
    """Huella de un código de respaldo, con la clave maestra como pimienta.

    Un código tiene unos 49 bits: con un hash simple, quien robara la base los adivinaría.
    """
    return hmac.new(clave, texto.encode(), hashlib.sha256).hexdigest()
