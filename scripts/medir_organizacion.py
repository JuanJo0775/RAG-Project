"""Mide con la IA real las metas de C05 §8 sobre el corpus ficticio. No lo corre el CI.

uv run --env-file .env python scripts/medir_organizacion.py
"""

import asyncio
import json
import os
import sys
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from uuid import UUID, uuid7

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from rag.adaptadores.gemini import IAGemini  # noqa: E402
from rag.adaptadores.reloj import RelojSistema  # noqa: E402
from rag.aplicacion.organizacion import Organizador  # noqa: E402
from rag.dominio.busqueda import llano  # noqa: E402
from rag.dominio.organizacion import Catalogo  # noqa: E402
from rag.puertos.ia import Respuesta  # noqa: E402
from rag.puertos.organizacion import (  # noqa: E402
    Contexto,
    Ficha,
    Material,
    Pieza,
    Previos,
    Registro,
)

PAUSA_S = 7  # el cupo gratuito es por minuto


class ConPausa(IAGemini):
    async def generar(
        self, instruccion: str, modelo: str, datos: bytes = b"", mime: str = ""
    ) -> Respuesta:
        await asyncio.sleep(PAUSA_S)
        return await super().generar(instruccion, modelo, datos, mime)


class EnMemoria:
    """Un espacio: lo organizado se acumula para el envío siguiente."""

    def __init__(self) -> None:
        self.catalogo_ = Catalogo((), ())
        self.cola: list[tuple[Contexto, Material]] = []
        self.material_: Material | None = None
        self.fichas: list[Ficha] = []
        self.fallos: list[str] = []

    async def tomar(self, ahora: datetime) -> Contexto | None:
        if not self.cola:
            return None
        contexto, self.material_ = self.cola.pop(0)
        return contexto

    async def permitido(self, espacio_id: UUID) -> bool:
        return True

    async def puede_recibir(self, contexto: Contexto) -> bool:
        return False

    async def material(self, contexto: Contexto) -> Material:
        return self.material_ or Material("", (), ())

    async def catalogo(self, espacio_id: UUID) -> Catalogo:
        return self.catalogo_

    async def registrar(
        self, contexto: Contexto, aplicar: Callable[[Catalogo, Previos], Registro]
    ) -> Registro:
        hecho = aplicar(self.catalogo_, Previos())
        alias = dict(hecho.alias)
        entidades = (*self.catalogo_.entidades, *hecho.entidades)
        self.catalogo_ = Catalogo(
            (*self.catalogo_.dimensiones, *hecho.dimensiones),
            tuple(
                type(e)(e.id, e.nombre, e.dimension, e.clase, (*e.alias, alias[e.id]))
                if e.id in alias
                else e
                for e in entidades
            ),
        )
        self.fichas += hecho.fichas
        return hecho

    async def anotar_uso(self, espacio_id: UUID, modelo: str, tarea: str, fichas: int) -> None: ...

    async def cerrar(self, contexto: Contexto, estado: str, motivo: str) -> None:
        self.fallos.append(motivo)

    async def reintentar(self, contexto: Contexto, cuando: datetime, motivo: str) -> None:
        self.fallos.append(motivo)

    async def terminar_envio(self, espacio_id: UUID, conversacion: str) -> None: ...

    async def proxima(self) -> datetime | None:
        return None


class SinCanal:
    async def enviar(self, *_: object, **__: object) -> str:
        return ""


def _canonico(nombre: str, sinonimos: dict[str, list[str]]) -> str:
    limpio = " ".join(llano(nombre).split())
    for canonico, formas in sinonimos.items():
        if limpio in (llano(f) for f in formas):
            return canonico
    return limpio


async def medir() -> int:
    clave = os.environ.get("RAG_GEMINI_API_KEY_ORGANIZAR")
    modelo = os.environ.get("RAG_IA_MODELO") or "gemini-flash-lite-latest"
    if not clave:
        print("Falta RAG_GEMINI_API_KEY_ORGANIZAR en .env")
        return 2
    corpus = json.loads((RAIZ / "tests/calidad/organizacion.json").read_text(encoding="utf-8"))
    sinonimos = corpus["sinonimos"]
    ia = ConPausa(clave)
    temas_bien = temas = fechas_bien = fechas = entidades = duplicadas = 0
    for espacio in corpus["espacios"]:
        memoria = EnMemoria()
        organizador = Organizador(
            memoria,
            ia,
            SinCanal(),  # type: ignore[arg-type]
            RelojSistema(),
            modelo,
        )
        esperados: dict[UUID, tuple[str, dict[str, object]]] = {}
        enviados: dict[UUID, str] = {}
        for envio in espacio["envios"]:
            piezas = []
            for p in envio["piezas"]:
                archivo = uuid7()
                esperados[archivo] = p["nombre"], envio["esperado"][p["nombre"]]
                enviados[archivo] = envio["enviado"]
                piezas.append(
                    Pieza(
                        archivo,
                        p["tipo"],
                        p["nombre"],
                        p["resumen"],
                        p["texto"],
                        date.fromisoformat(envio["enviado"]),
                    )
                )
            contexto = Contexto(uuid7(), uuid7(), "1", 1, False)
            material = Material(espacio["proposito"], tuple(envio["dicho"]), tuple(piezas))
            memoria.cola.append((contexto, material))
        await organizador.procesar_pendientes()
        if memoria.fallos:
            print("Fallos:", memoria.fallos)
        for ficha in memoria.fichas:
            nombre, esperado = esperados[ficha.archivo_id]
            obtenidos = {
                _canonico(forma, sinonimos)
                for a, _ in ficha.valores
                for forma in (a.entidad.nombre, *a.entidad.alias)
            }
            faltan = [t for t in esperado["temas"] if t not in obtenidos]  # type: ignore[attr-defined]
            temas += len(esperado["temas"])  # type: ignore[arg-type]
            temas_bien += len(esperado["temas"]) - len(faltan)  # type: ignore[arg-type]
            fecha = esperado["fecha"]
            dada = None if ficha.fecha_origen == "envio" else str(ficha.fecha)
            fechas += 1
            # Sin fecha conocida, la de envío sirve igual para buscar aunque se diga «usuario».
            bien = dada == fecha or (fecha is None and dada == enviados[ficha.archivo_id])
            fechas_bien += bien
            if faltan or not bien:
                print(
                    f"  {nombre}: faltan {faltan} (tiene {sorted(obtenidos)}); fecha {dada}/{fecha}"
                )
        canonicos = [_canonico(e.nombre, sinonimos) for e in memoria.catalogo_.entidades]
        entidades += len(canonicos)
        duplicadas += len(canonicos) - len(set(canonicos))
        print(
            f"{espacio['proposito']}: entidades {[e.nombre for e in memoria.catalogo_.entidades]}"
        )
        print(f"  dimensiones {[d.nombre for d in memoria.catalogo_.dimensiones]}")
    await ia.cerrar()
    asignacion, fecha_ok = temas_bien / max(temas, 1), fechas_bien / max(fechas, 1)
    repetidas = duplicadas / max(entidades, 1)
    print(f"Asignación correcta  {asignacion:6.1%}  (meta ≥ 90 %)  {temas_bien}/{temas}")
    print(f"Fecha correcta       {fecha_ok:6.1%}  (meta ≥ 95 %)  {fechas_bien}/{fechas}")
    print(f"Entidades duplicadas {repetidas:6.1%}  (meta ≤ 5 %)   {duplicadas}/{entidades}")
    return 0 if asignacion >= 0.9 and fecha_ok >= 0.95 and repetidas <= 0.05 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(medir()))
