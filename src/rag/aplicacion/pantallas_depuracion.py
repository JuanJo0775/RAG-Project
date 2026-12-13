"""Depurar originales: periodo, elección, descarga opcional y confirmación (C02 §7, AC-15).

El sistema nunca la inicia: solo la pide quien administra el espacio (RQF-45).
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import UUID, uuid7

from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado
from rag.dominio.depuracion import del_periodo, mes_de, peso_legible
from rag.dominio.formato import esc, negrita
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo
from rag.puertos.depuracion import Depuraciones

POR_PAGINA = 8
MESES_OFRECIDOS = 12


@dataclass
class _Eleccion:
    periodo: str
    marcados: set[UUID] = field(default_factory=set)
    pagina: int = 0
    marca: str = ""  # la de la confirmación que se está mostrando


class PantallasDeDepuracion:
    def __init__(
        self,
        depuraciones: Depuraciones,
        catalogo: Catalogo,
        canal: Canal,
        paquete: PantallasDePaquete,
        despertar: Callable[[], None] | None = None,
    ) -> None:
        self._depuraciones = depuraciones
        self._catalogo = catalogo
        self._canal = canal
        self._paquete = paquete
        self._despertar = despertar
        # ponytail: en memoria (un solo proceso, ADR-009); tras reiniciar se vuelve a elegir.
        self._elecciones: dict[tuple[UUID, UUID], _Eleccion] = {}

    async def orden(self, persona: Persona, mensaje: Mensaje, orden: str) -> bool:
        if orden != "/depurar":
            return False
        await self.toque(persona, mensaje, "dep", "ini")
        return True

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion != "dep":
            return False
        if persona.rol != ADMINISTRADOR:
            await self._decir(mensaje, "Depurar lo hace la administración del espacio.")
            return True
        que, _, dato = resto.partition(":")
        clave = persona.usuario_id, persona.espacio_id
        eleccion = self._elecciones.get(clave)
        if que == "p":
            eleccion = self._elecciones[clave] = _Eleccion(dato)
            await self._lista(persona, mensaje, eleccion)
        elif que == "no":
            self._elecciones.pop(clave, None)
            await self._decir(mensaje, "No borré nada.")
        elif eleccion is None:
            await self._periodos(persona, mensaje)
        else:
            await self._sobre_la_lista(persona, mensaje, eleccion, que, dato)
        return True

    async def _sobre_la_lista(
        self, persona: Persona, mensaje: Mensaje, eleccion: _Eleccion, que: str, dato: str
    ) -> None:
        if que == "si":
            await self._borrar(persona, mensaje, eleccion, dato)
            return
        disponibles = del_periodo(await self._catalogo.listar(persona), eleccion.periodo)
        if que == "borrar":
            await self._confirmar(mensaje, eleccion, disponibles)
            return
        if que == "zip":
            marcados = [g.archivo_id for g in disponibles if g.archivo_id in eleccion.marcados]
            if marcados:
                await self._paquete.entregar(persona, mensaje, marcados)
            return
        eleccion.marca = ""  # cambió la elección: la confirmación anterior ya no vale
        if que == "m":
            eleccion.marcados ^= {g.archivo_id for g in disponibles if g.archivo_id.hex == dato}
        elif que == "todo":
            todos = {g.archivo_id for g in disponibles}
            eleccion.marcados = set() if eleccion.marcados >= todos else todos
        elif que == "v" and dato.isdecimal():
            eleccion.pagina = int(dato)
        elif que == "ini":
            await self._periodos(persona, mensaje)
            return
        await self._lista(persona, mensaje, eleccion)

    async def _periodos(self, persona: Persona, mensaje: Mensaje) -> None:
        vivos = [g for g in await self._catalogo.listar(persona) if not g.depurado]
        if not vivos:
            await self._decir(mensaje, "🧹 No hay originales que depurar.")
            return
        meses = Counter(mes_de(g) for g in vivos)
        anios = sorted({m[:4] for m in meses}, reverse=True)
        filas = [(Boton(f"Todo {a}", f"dep:p:{a}"),) for a in anios]
        filas += [
            (Boton(f"{m} · {meses[m]}", f"dep:p:{m}"),)
            for m in sorted(meses, reverse=True)[:MESES_OFRECIDOS]
        ]
        texto = (
            f"{negrita('🧹 Depurar originales')}\n\n"
            "Libera espacio borrando originales que ya no necesitas. El texto y la organización "
            "se conservan.\n¿De qué periodo?"
        )
        await self._decir(mensaje, texto, tuple(filas))

    async def _lista(self, persona: Persona, mensaje: Mensaje, eleccion: _Eleccion) -> None:
        disponibles = del_periodo(await self._catalogo.listar(persona), eleccion.periodo)
        if not disponibles:
            await self._decir(mensaje, "No queda nada que depurar en ese periodo.")
            return
        citados = await self._depuraciones.citados(persona)
        ultima = (len(disponibles) - 1) // POR_PAGINA
        eleccion.pagina = min(eleccion.pagina, ultima)
        marcados = [g for g in disponibles if g.archivo_id in eleccion.marcados]
        lineas = [
            negrita(f"🧹 {eleccion.periodo}") + f" · {len(disponibles)} originales",
            *await self._por_tema(persona, disponibles),
            "",
            f"{len(marcados)} marcados · {peso_legible(sum(g.tamano for g in marcados))}",
            "Toca para marcar lo que se va a borrar. 📎 = respalda un informe.",
        ]
        desde = eleccion.pagina * POR_PAGINA
        filas: list[tuple[Boton, ...]] = []
        for g in disponibles[desde : desde + POR_PAGINA]:
            casilla = "✅" if g.archivo_id in eleccion.marcados else "⬜"
            clip = "📎 " if g.archivo_id in citados else ""
            etiqueta = f"{casilla} {clip}{g.visible[:28]} · {peso_legible(g.tamano)}"
            filas.append((Boton(etiqueta, f"dep:m:{g.archivo_id.hex}"),))
        flechas = []
        if eleccion.pagina > 0:
            flechas.append(Boton("◀️", f"dep:v:{eleccion.pagina - 1}"))
        if eleccion.pagina < ultima:
            flechas.append(Boton("▶️", f"dep:v:{eleccion.pagina + 1}"))
        if flechas:
            filas.append(tuple(flechas))
        filas.append((Boton("Marcar todo / nada", "dep:todo"), Boton("📦 Descargar", "dep:zip")))
        filas.append((Boton("🗑 Borrar marcados", "dep:borrar"), Boton("Cancelar", "dep:no")))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _por_tema(self, persona: Persona, disponibles: list[Guardado]) -> list[str]:
        temas = await self._catalogo.temas(persona)
        nombres = await self._catalogo.nombres_de_temas(persona)
        pesos: Counter[str] = Counter()
        for g in disponibles:
            for tema in temas.get(g.archivo_id, set()):
                if tema in nombres:
                    pesos[nombres[tema]] += g.tamano
        return [f"• {esc(n)}: {peso_legible(p)}" for n, p in pesos.most_common(5)]

    async def _confirmar(
        self, mensaje: Mensaje, eleccion: _Eleccion, disponibles: list[Guardado]
    ) -> None:
        marcados = [g for g in disponibles if g.archivo_id in eleccion.marcados]
        if not marcados:
            await self._decir(mensaje, "No has marcado nada.", ((_volver(eleccion),),))
            return
        eleccion.marca = uuid7().hex
        texto = (
            f"⚠️ Vas a borrar {len(marcados)} originales "
            f"({peso_legible(sum(g.tamano for g in marcados))}) de todas sus copias en la nube: "
            "no se podrán recuperar.\nSe conservan su texto y su organización. "
            "Si hiciste un respaldo en disco, esa copia sigue en tu disco."
        )
        filas = (
            (Boton("🗑 Sí, borrar para siempre", f"dep:si:{eleccion.marca}"),),
            (_volver(eleccion), Boton("Cancelar", "dep:no")),
        )
        await self._decir(mensaje, texto, filas)

    async def _borrar(
        self, persona: Persona, mensaje: Mensaje, eleccion: _Eleccion, marca: str
    ) -> None:
        if not eleccion.marca or marca != eleccion.marca:
            await self._lista(persona, mensaje, eleccion)
            return
        self._elecciones.pop((persona.usuario_id, persona.espacio_id), None)
        pedidos = await self._depuraciones.pedir(persona, sorted(eleccion.marcados))
        if self._despertar:
            self._despertar()
        texto = f"🧹 Borrando {pedidos} originales; el espacio se libera en unos minutos."
        if sin := len(eleccion.marcados) - pedidos:
            texto += f"\n{sin} se quedan: todavía se están procesando."
        await self._decir(mensaje, texto)

    async def _decir(self, mensaje: Mensaje, texto: str, filas: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, filas)


def _volver(eleccion: _Eleccion) -> Boton:
    return Boton("⬅️ Volver a la lista", f"dep:v:{eleccion.pagina}")
