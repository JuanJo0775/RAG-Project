"""«📁 Mis archivos»: un resumen, lo reciente, por mes, y pedir escribiendo (RQF-26, RQF-28).

El mensaje mide lo mismo con 2 archivos que con 500: nunca se enumera todo.
"""

from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from datetime import date
from typing import Protocol
from uuid import UUID

from rag.aplicacion.interprete import Interprete
from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.pantallas_preguntas import legible
from rag.aplicacion.pantallas_relacionado import PantallasDeRelacionado
from rag.aplicacion.respuesta import responder
from rag.dominio.archivo import Guardado, categoria
from rag.dominio.busqueda import (
    HORA_LOCAL,
    MESES,
    Consulta,
    buscar,
    fecha_corta,
    formas,
    interpretar,
    llano,
    recientes,
)
from rag.dominio.consulta_de_datos import buscar_dato, es_pregunta
from rag.dominio.formato import esc, negrita
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.organizacion import fecha_legible
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.dominio.relacionado import pide_relacion
from rag.dominio.solicitud import Solicitud, filtrar
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo
from rag.puertos.reloj import Reloj

SUELTOS = 5  # cuántos se muestran de una vez (RQF-28)
MESES_POR_PAGINA = 6
TEMAS_POR_PAGINA = 8
MUCHOS = 30  # con más, se pregunta antes de enviar (DR-07)
ICONOS = {"foto": "🖼", "documento": "📄", "audio": "🎧", "nota": "🗒"}
PISTA = "Escribe lo que buscas: un nombre, algo que diga, una fecha («julio») o un tipo («fotos»)."
RESUMEN_EN_LA_FICHA = 600
DENTRO_EN_LA_FICHA = 15
VOLVER = (Boton("⬅️ Mis archivos", "arc:res"),)


def _fila(guardado: Guardado) -> tuple[Boton, ...]:
    icono = ICONOS[categoria(guardado.tipo, guardado.nombre)]
    cuando = fecha_corta(guardado.fecha)
    if guardado.acontecio:
        cuando = fecha_legible(guardado.acontecio, guardado.precision)
    etiqueta = f"{icono} {guardado.visible[:32]} · {cuando}"
    return (Boton(etiqueta, f"ver:{guardado.archivo_id.hex}"),)


def _criterios(solicitud: Solicitud) -> str:
    fechas = [fecha_legible(f, "dia") for f in (solicitud.desde, solicitud.hasta) if f]
    partes = [
        f"{solicitud.categoria}s" if solicitud.categoria else "",
        *solicitud.nombres,
        " – ".join(dict.fromkeys(fechas)),
        " ".join(solicitud.palabras),
    ]
    return " · ".join(p for p in partes if p)


def _clave_de_mes(guardado: Guardado) -> str:
    return guardado.fecha.astimezone(HORA_LOCAL).strftime("%Y-%m")


def _nombre_de_mes(clave: str) -> str:
    anio, mes = clave.split("-")
    return f"{MESES[int(mes) - 1]} {anio}"


def _paginas(cuantos: int, por_pagina: int, pagina: int) -> tuple[int, int]:
    total = max(1, -(-cuantos // por_pagina))
    return min(pagina, total - 1), total


def _flechas(prefijo: str, pagina: int, total: int) -> list[tuple[Boton, ...]]:
    if total == 1:
        return []
    return [
        (
            Boton("◀", f"{prefijo}:{max(0, pagina - 1)}"),
            Boton(f"{pagina + 1} / {total}", "nada"),
            Boton("▶", f"{prefijo}:{min(total - 1, pagina + 1)}"),
        )
    ]


class PorSignificado(Protocol):
    async def parecidos(self, persona: Persona, texto: str) -> list[UUID]: ...


class PantallasDeArchivos:
    def __init__(
        self,
        catalogo: Catalogo,
        canal: Canal,
        reloj: Reloj,
        interprete: Interprete | None = None,
        paquete: PantallasDePaquete | None = None,
        significado: PorSignificado | None = None,
    ) -> None:
        self._catalogo = catalogo
        self._canal = canal
        self._reloj = reloj
        self._interprete = interprete
        self._paquete = paquete
        self._significado = significado
        self.relacionado = PantallasDeRelacionado(catalogo, canal, paquete)
        self.borra = False  # hay papelera: la ficha ofrece borrar
        self.renombra_temas = False
        self.puede_mover: Callable[[Persona], Awaitable[bool]] | None = None

    async def _decir(self, mensaje: Mensaje, texto: str, filas: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, filas)

    async def resumen(self, persona: Persona, mensaje: Mensaje) -> None:
        guardados = await self._catalogo.listar(persona)
        if not guardados:
            vacio = "📁 Mis archivos · 0\nTodavía no hay nada aquí. Envíame un archivo."
            await self._decir(mensaje, vacio)
            return
        cuentas = Counter(categoria(g.tipo, g.nombre) for g in guardados)
        partes = [
            f"{ICONOS[clase]} {cuentas[clase]} {clase}{'' if cuentas[clase] == 1 else 's'}"
            for clase in ICONOS
            if cuentas[clase]
        ]
        texto = f"📁 Mis archivos · {len(guardados)}\n{' · '.join(partes)}\n\n{PISTA}"
        botones = (Boton("🕐 Recientes", "arc:rec"), Boton("📅 Por mes", "arc:meses:0"))
        await self._decir(mensaje, texto, (botones, (Boton("🏷 Por tema", "arc:temas:0"),)))

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> None:
        if accion == "arch":  # «📁 Ver» del aviso de guardado: ese aviso no se pisa
            await self._lo_reciente(persona, mensaje, nuevo=True)
            return
        if accion == "pag":  # listas que ya estaban en los chats
            await self.resumen(persona, mensaje)
            return
        que, *datos = resto.split(":")
        if que in ("his", "rel"):
            await self._de_un_archivo(persona, mensaje, que, ":".join(datos))
            return
        pagina = int(datos[-1]) if datos and datos[-1].isdecimal() else None
        if que == "res":
            await self.resumen(persona, mensaje)
        elif que == "rec":
            await self._lo_reciente(persona, mensaje)
        elif que == "meses" and pagina is not None:
            await self._meses(persona, mensaje, pagina)
        elif que == "mes" and pagina is not None and len(datos) == 2:
            await self._mes(persona, mensaje, datos[0], pagina)
        elif que == "temas" and pagina is not None:
            await self._temas(persona, mensaje, pagina)
        elif que == "tema" and pagina is not None and len(datos) == 2:
            await self._tema(persona, mensaje, datos[0], pagina)

    async def _de_un_archivo(self, persona: Persona, mensaje: Mensaje, que: str, hexa: str) -> None:
        guardados = await self._catalogo.listar(persona)
        guardado = next((g for g in guardados if g.archivo_id.hex == hexa), None)
        if guardado is None:  # ajeno o ya no está
            await self.resumen(persona, mensaje)
        elif que == "his":
            await self.relacionado.historial(persona, mensaje, guardado)
        else:
            await self.relacionado.relacionado(persona, mensaje, guardado)

    async def _lo_reciente(self, persona: Persona, mensaje: Mensaje, nuevo: bool = False) -> None:
        guardados = await self._catalogo.listar(persona)
        if not guardados:
            await self.resumen(persona, mensaje)
            return
        texto = "🕐 Lo último que guardaste"
        filas = (*(_fila(g) for g in recientes(guardados)[:SUELTOS]), VOLVER)
        if nuevo:  # desde el aviso de «✅ Guardado», que no se debe pisar
            await self._canal.enviar(mensaje.conversacion, texto, filas)
        else:
            await self._decir(mensaje, texto, filas)

    async def _meses(self, persona: Persona, mensaje: Mensaje, pagina: int) -> None:
        cuentas = Counter(_clave_de_mes(g) for g in await self._catalogo.listar(persona))
        claves = sorted(cuentas, reverse=True)
        pagina, total = _paginas(len(claves), MESES_POR_PAGINA, pagina)
        filas: list[tuple[Boton, ...]] = [
            (Boton(f"{_nombre_de_mes(c)} · {cuentas[c]}", f"arc:mes:{c}:0"),)
            for c in claves[pagina * MESES_POR_PAGINA : (pagina + 1) * MESES_POR_PAGINA]
        ]
        filas += [*_flechas("arc:meses", pagina, total), VOLVER]
        await self._decir(mensaje, "📅 ¿De qué mes?", tuple(filas))

    async def _mes(self, persona: Persona, mensaje: Mensaje, clave: str, pagina: int) -> None:
        todos = await self._catalogo.listar(persona)
        lista: Sequence[Guardado] = recientes(g for g in todos if _clave_de_mes(g) == clave)
        if not lista:  # un mes que ya no tiene nada, o un dato que no es nuestro
            await self.resumen(persona, mensaje)
            return
        pagina, total = _paginas(len(lista), SUELTOS, pagina)
        filas = [_fila(g) for g in lista[pagina * SUELTOS : (pagina + 1) * SUELTOS]]
        filas += _flechas(f"arc:mes:{clave}", pagina, total)
        filas.append((Boton("⬅️ Meses", "arc:meses:0"),))
        titulo = negrita(f"📅 {_nombre_de_mes(clave).capitalize()}") + f" · {len(lista)}"
        await self._decir(mensaje, titulo, tuple(filas))

    async def _responder_dato(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """Con el valor vigente y de dónde sale (RQF-30); si no se sabe, se busca."""
        hallado = buscar_dato(escrito, await self._catalogo.afirmaciones(persona))
        if hallado is None:
            return False
        vigentes = hallado.vigentes
        lineas = [f"💬 {negrita(vigentes[0].asunto.capitalize())}"]
        if len({a.valor for a in vigentes}) > 1:
            lineas.append("⚠️ Las fuentes no coinciden:")
        lineas += [f"• {esc(legible(a.valor))} — según «{esc(a.titulo)}»" for a in vigentes]
        lineas += [
            f"Antes: {esc(legible(a.valor))} («{esc(a.titulo)}»)" for a in hallado.anteriores[-2:]
        ]
        fuentes = {a.archivo_id: a.titulo for a in vigentes}
        filas = tuple(
            (Boton(f"📄 {titulo[:40]}", f"ver:{archivo.hex}"),)
            for archivo, titulo in list(fuentes.items())[:SUELTOS]
        )
        await self._decir(mensaje, "\n".join(lineas), filas)
        return True

    async def _contenido(self, persona: Persona, palabras: Sequence[str]) -> dict[str, set[UUID]]:
        return {p: await self._catalogo.con_palabra(persona, p) for p in palabras}

    async def _parecidos(self, persona: Persona, escrito: str) -> list[Guardado]:
        """Lo que quiere decir lo mismo con otras palabras, de lo más a lo menos (RQF-25)."""
        if self._significado is None:
            return []
        orden = await self._significado.parecidos(persona, escrito)
        por_id = {g.archivo_id: g for g in await self._catalogo.listar(persona)}
        return [por_id[i] for i in orden if i in por_id]

    async def _por_consulta(
        self, persona: Persona, escrito: str, hoy: date, consulta: Consulta
    ) -> tuple[list[Guardado], list[str]]:
        """Con la frase entendida (DR-01); solo si quedan palabras que no son ya un filtro."""
        if self._interprete is None or not consulta.palabras:
            return [], []
        solicitud = await self._interprete.entender(persona, escrito, hoy)
        if solicitud is None:
            return [], []
        hallados, aflojado = filtrar(
            await self._catalogo.listar(persona),
            solicitud,
            await self._catalogo.temas(persona),
            await self._contenido(persona, solicitud.palabras),
            await self._significado.parecidos(persona, " ".join(solicitud.palabras))
            if self._significado and solicitud.palabras
            else (),
        )
        notas = [f"Busqué: {esc(_criterios(solicitud))}"]
        if aflojado:
            notas.append(f"No había nada con todo: aflojé {' y '.join(aflojado)}.")
        return hallados, notas

    async def _por_tema(self, persona: Persona) -> dict[UUID, list[Guardado]]:
        """Por cada entidad con algo guardado, lo suyo."""
        temas = await self._catalogo.temas(persona)
        grupos: dict[UUID, list[Guardado]] = {}
        for guardado in await self._catalogo.listar(persona):
            for tema in temas.get(guardado.archivo_id, ()):
                grupos.setdefault(tema, []).append(guardado)
        return grupos

    async def _temas(self, persona: Persona, mensaje: Mensaje, pagina: int) -> None:
        grupos = await self._por_tema(persona)
        if not grupos:
            await self.resumen(persona, mensaje)
            return
        nombres = await self._catalogo.nombres_de_temas(persona)
        orden = sorted(grupos, key=lambda t: (-len(grupos[t]), nombres.get(t, "")))
        pagina, total = _paginas(len(orden), TEMAS_POR_PAGINA, pagina)
        filas: list[tuple[Boton, ...]] = [
            (Boton(f"{nombres.get(t, '')[:40]} · {len(grupos[t])}", f"arc:tema:{t.hex}:0"),)
            for t in orden[pagina * TEMAS_POR_PAGINA : (pagina + 1) * TEMAS_POR_PAGINA]
        ]
        filas += [*_flechas("arc:temas", pagina, total), VOLVER]
        await self._decir(mensaje, "🏷 ¿De qué tema?", tuple(filas))

    async def _tema(self, persona: Persona, mensaje: Mensaje, clave: str, pagina: int) -> None:
        grupos = await self._por_tema(persona)
        tema = next((t for t in grupos if t.hex == clave), None)
        if tema is None:  # ya no tiene nada, o un dato que no es nuestro
            await self.resumen(persona, mensaje)
            return
        lista = recientes(grupos[tema])
        pagina, total = _paginas(len(lista), SUELTOS, pagina)
        filas = [_fila(g) for g in lista[pagina * SUELTOS : (pagina + 1) * SUELTOS]]
        filas += _flechas(f"arc:tema:{clave}", pagina, total)
        if self.renombra_temas:
            filas.append((Boton("✏️ Renombrar tema", f"tem:{clave}"),))
        filas.append((Boton("⬅️ Temas", "arc:temas:0"),))
        nombres = await self._catalogo.nombres_de_temas(persona)
        titulo = negrita(f"🏷 {nombres.get(tema, '')}") + f" · {len(lista)}"
        await self._decir(mensaje, titulo, tuple(filas))

    async def hallar(self, persona: Persona, escrito: str) -> list[Guardado]:
        """Lo que se encontraría al buscar eso, sin mostrarlo."""
        hoy = self._reloj.ahora().astimezone(HORA_LOCAL).date()
        consulta = interpretar(escrito, hoy)
        if consulta.vacia:
            return []
        return (await self._hallar(persona, escrito, hoy, consulta))[0]

    async def hallar_amplio(self, persona: Persona, escrito: str) -> list[Guardado]:
        """Para un chat externo, que sabe descartar: lo exacto, lo que quiere decir lo mismo y lo
        que tiene alguna de las palabras (RQF-25).
        """
        hoy = self._reloj.ahora().astimezone(HORA_LOCAL).date()
        consulta = interpretar(escrito, hoy)
        if consulta.vacia:
            return []
        hallados = await self.hallar(persona, escrito) + await self._parecidos(persona, escrito)
        palabras = [p for p in consulta.palabras if len(p) > 3]
        if palabras:
            todos = await self._catalogo.listar(persona)
            contenido = await self._contenido(persona, palabras)
            for palabra in palabras:
                una = replace(consulta, palabras=(palabra,))
                hallados += buscar(todos, una, contenido)
        return list({g.archivo_id: g for g in hallados}.values())

    async def _hallar(
        self, persona: Persona, escrito: str, hoy: date, consulta: Consulta
    ) -> tuple[list[Guardado], list[str]]:
        """Primero la frase entendida; si no sale nada, palabras; y al final, significado."""
        hallados, notas = await self._por_consulta(persona, escrito, hoy, consulta)
        if not hallados:
            contenido = await self._contenido(persona, consulta.palabras)
            hallados = buscar(await self._catalogo.listar(persona), consulta, contenido)
            notas = []
        if not hallados and consulta.palabras:
            hallados = await self._parecidos(persona, escrito)
            notas = ["Nada lo dice así; esto es lo más parecido."] if hallados else []
        return hallados, notas

    async def buscar(self, persona: Persona, mensaje: Mensaje, escrito: str) -> None:
        if pedido_de := pide_relacion(escrito):
            es_historial, de_que = pedido_de
            if hallados := await self.hallar(persona, de_que):
                mostrar = (
                    self.relacionado.historial if es_historial else self.relacionado.relacionado
                )
                await mostrar(persona, mensaje, hallados[0])
                return
        elif es_pregunta(escrito) and await self._responder_dato(persona, mensaje, escrito):
            return
        hoy = self._reloj.ahora().astimezone(HORA_LOCAL).date()
        consulta = interpretar(escrito, hoy)
        if consulta.vacia:
            await self.resumen(persona, mensaje)
            return
        hallados, notas = await self._hallar(persona, escrito, hoy, consulta)
        pedido = esc(escrito[:40])
        botones = (Boton("🕐 Recientes", "arc:rec"), *VOLVER)
        if not hallados:
            texto = (
                f"🔎 No encontré nada con «{pedido}».\n"
                "Prueba con un tema, parte del título, una fecha o un tipo."
            )
            await self._decir(mensaje, texto, (botones,))
            return
        cuantos = f"{len(hallados)} resultado{'' if len(hallados) == 1 else 's'}"
        notas += await self._dentro_de_zips(persona, hallados[:SUELTOS], consulta.palabras)
        texto = "\n".join([f"🔎 «{pedido}» · {cuantos}", *notas])
        await self._mostrar(persona, mensaje, texto, hallados)

    async def _dentro_de_zips(
        self, persona: Persona, hallados: Sequence[Guardado], palabras: Sequence[str]
    ) -> list[str]:
        """De cada ZIP encontrado, qué archivos de dentro dicen lo pedido (RQF-12)."""
        buscadas = [forma for palabra in palabras for forma in formas(palabra)]
        dentro = await self._catalogo.dentro_de(persona, [g.archivo_id for g in hallados])
        notas = []
        for guardado in hallados:
            nombres = [
                nombre
                for nombre, suyo in dentro.get(guardado.archivo_id, ())
                if any(forma in llano(f"{nombre} {suyo}") for forma in buscadas)
            ]
            if nombres:
                cuales = ", ".join(nombres[:5])
                notas.append(f"📦 Dentro de «{esc(guardado.nombre)}»: {esc(cuales)}")
        return notas

    async def ficha(self, persona: Persona, mensaje: Mensaje, guardado: Guardado) -> None:
        """Lo que se sabe de un archivo, sin descargarlo (RQF-28)."""
        archivo = guardado.archivo_id
        detalle = await self._catalogo.detalle(persona, archivo)
        nombres = await self._catalogo.nombres_de_temas(persona)
        temas = (await self._catalogo.temas(persona)).get(archivo, set())
        dentro = (await self._catalogo.dentro_de(persona, [archivo])).get(archivo, ())
        lineas = [
            negrita(f"📄 {guardado.visible}"),
            f"📅 {fecha_corta(guardado.fecha)} · enviado por {esc(guardado.quien)}",
        ]
        if guardado.visible != guardado.nombre:
            lineas.append(f"📎 {esc(guardado.nombre)}")
        if suyos := sorted(nombres[t] for t in temas if t in nombres):
            lineas.append(f"🏷 {esc(', '.join(suyos))}")
        if guardado.anterior:
            lineas.append("⏳ Versión anterior: hay una más nueva.")
        if guardado.depurado:
            lineas.append("🧹 El original se depuró; queda lo que decía.")
        if detalle and detalle.resumen:
            lineas += ["", esc(detalle.resumen[:RESUMEN_EN_LA_FICHA])]
        if detalle and detalle.dicho:
            lineas += ["", f"🗣 {esc(detalle.dicho[:RESUMEN_EN_LA_FICHA])}"]
        if dentro:
            cuales = ", ".join(nombre for nombre, _ in dentro[:DENTRO_EN_LA_FICHA])
            lineas += ["", f"📦 Trae: {esc(cuales)}"]
        if detalle and detalle.sensible:
            lineas += ["", "🔒 Sensible: no se ofrece a las IA externas."]
        lineas += ["", "Responde a este mensaje para corregirlo o contar algo de él."]
        botones: list[tuple[Boton, ...]] = [(Boton("📥 Original", f"orig:{archivo.hex}"),)]
        botones += await self.relacionado.botones(persona, archivo)
        if detalle and not detalle.sensible:
            botones.append((Boton("🔒 Marcar sensible", f"sel:{archivo.hex}:1"),))
        elif detalle and persona.rol == ADMINISTRADOR:
            botones.append((Boton("🔓 Quitar marca sensible", f"sel:{archivo.hex}:0"),))
        if self.puede_mover and await self.puede_mover(persona):
            botones.append((Boton("📦 Mover", f"mov:{archivo.hex}"),))
        if self.borra:
            botones.append((Boton("🗑 Borrar", f"bor:{archivo.hex}"),))
        botones.append((Boton("⬅️ Mis archivos", "arc:res"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(botones))

    async def _mostrar(
        self, persona: Persona, mensaje: Mensaje, texto: str, hallados: Sequence[Guardado]
    ) -> None:
        """Pocos se eligen; varios se ofrecen juntos; muchos se resumen (RQF-28)."""
        if len(hallados) > MUCHOS:
            por_mes = Counter(_clave_de_mes(g) for g in hallados)
            resumen = [f"{_nombre_de_mes(c)}: {n}" for c, n in sorted(por_mes.items())]
            texto = "\n".join([texto, "", *resumen, "", "Son muchos: añade una fecha o un tema."])
            await self._decir(mensaje, texto, ((Boton("🕐 Recientes", "arc:rec"), *VOLVER),))
            return
        if len(hallados) > SUELTOS:
            texto += f"\nVes los primeros {SUELTOS}."
        filas = [_fila(g) for g in hallados[:SUELTOS]]
        if self._paquete and len(hallados) > 1:
            ids = [g.archivo_id for g in hallados]
            filas.append((self._paquete.ofrecer(persona, ids),))
        await self._decir(mensaje, texto, tuple(filas))
