from datetime import timedelta

from rag.adaptadores.reloj import RelojSistema
from rag.puertos.reloj import Reloj


def test_el_reloj_del_sistema_da_hora_utc() -> None:
    reloj: Reloj = RelojSistema()
    assert reloj.ahora().utcoffset() == timedelta(0)
