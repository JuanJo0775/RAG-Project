"""Qué instantáneas de la base se conservan (C02 §7): de hoy todas, 30 días y 12 meses."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

PREFIJO = "instantanea-"
_FORMATO = f"{PREFIJO}%Y%m%d-%H%M.cifrado"


def nombre_de(cuando: datetime) -> str:
    return cuando.strftime(_FORMATO)


def sobrantes(nombres: Sequence[str], ahora: datetime) -> list[str]:
    """Las que se pueden borrar: de cada día y de cada mes queda la más nueva."""
    quedan: set[str] = set()
    dias: set[str] = set()
    meses: set[str] = set()
    for nombre in sorted(set(nombres), reverse=True):
        cuando = datetime.strptime(nombre, _FORMATO).replace(tzinfo=UTC)
        edad = ahora - cuando
        dia, mes = f"{cuando:%Y%m%d}", f"{cuando:%Y%m}"
        reciente = edad < timedelta(days=1)
        del_dia = edad <= timedelta(days=30) and dia not in dias
        del_mes = edad <= timedelta(days=366) and mes not in meses
        if reciente or del_dia or del_mes:
            quedan.add(nombre)
        dias.add(dia)
        meses.add(mes)
    return [n for n in nombres if n not in quedan]
