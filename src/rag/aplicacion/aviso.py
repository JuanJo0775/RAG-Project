"""El aviso único de una tanda: guardando, guardado o con algo pendiente (RQF-14)."""

from collections import Counter

from rag.dominio.archivo import categoria
from rag.dominio.mensaje import Boton, Filas
from rag.dominio.tarea import Tanda

NOMBRES = {
    "foto": ("foto", "fotos"),
    "PDF": ("PDF", "PDF"),
    "documento": ("documento", "documentos"),
    "audio": ("audio", "audios"),
    "nota": ("nota", "notas"),
}


MOTIVOS = {
    "tipo": "no coincide con su tipo; no lo guardé",
    "tamano": "pasa del máximo; no lo guardé",
    "cuota": "ya no cabe; no lo guardé",
    "vaciando": "el espacio se está vaciando; envíalo de nuevo en un momento",
}


def _clase(tipo: str, nombre: str) -> str:
    clase = categoria(tipo, nombre)
    return "PDF" if clase == "documento" and nombre.lower().endswith(".pdf") else clase


def _enumerar(guardados: tuple[tuple[str, str], ...]) -> str:
    cuentas = Counter(_clase(tipo, nombre) for tipo, nombre in guardados)
    partes = [f"{cuentas[c]} {NOMBRES[c][cuentas[c] > 1]}" for c in NOMBRES if cuentas[c]]
    return " y ".join(filter(None, [", ".join(partes[:-1]), partes[-1]]))


def aviso_de(tanda: Tanda) -> tuple[str, Filas]:
    if tanda.en_curso:
        total = len(tanda.guardados) + tanda.en_curso + len(tanda.con_fallo)
        return f"{tanda.etiqueta}⏳ Guardando {total} archivo{'s' if total > 1 else ''}…", ()
    lineas = [f"✅ Guardado: {_enumerar(tanda.guardados)}"] if tanda.guardados else []
    lineas += [f"⚠️ No pude guardar {n} todavía; lo voy a reintentar." for n in tanda.con_fallo]
    lineas += [f"⚠️ {n}: {MOTIVOS.get(m, 'no lo guardé')}." for n, m in tanda.rechazados]
    botones: Filas = ((Boton("📁 Ver", "arch:t:0"),),) if tanda.guardados else ()
    return tanda.etiqueta + "\n".join(lineas), botones
