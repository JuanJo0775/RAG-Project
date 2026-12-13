"""PIN opcional de 6 dígitos (ADR-025): cuándo se pide y cómo se guarda."""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta

INACTIVIDAD = timedelta(hours=12)
FRESCO = timedelta(minutes=5)  # tras marcarlo, borrar no lo vuelve a pedir en este rato
BLOQUEO = timedelta(hours=24)
FALLOS = 5


@dataclass(frozen=True)
class Pin:
    sal: bytes = field(repr=False)
    huella: bytes | None = field(default=None, repr=False)  # None: aún lo está eligiendo
    propuesta: bytes | None = field(default=None, repr=False)
    esperando: str | None = None  # entrar, nuevo, repetir, cambiar o quitar
    bloqueado_hasta: datetime | None = None
    visto: datetime | None = None
    confirmado_hasta: datetime | None = None


def derivar(pin: str, sal: bytes) -> bytes:
    return hashlib.scrypt(pin.encode(), salt=sal, n=2**14, r=8, p=1)


def hace_falta(pin: Pin, ahora: datetime, destructiva: bool) -> bool:
    if pin.visto is None or ahora - pin.visto > INACTIVIDAD:
        return True
    return destructiva and (pin.confirmado_hasta is None or pin.confirmado_hasta <= ahora)
