"""Las dudas sobre lo organizado: botones, /pendientes, /deshacer y el recordatorio (C07 §6)."""

from contextlib import suppress
from datetime import date, datetime
from uuid import UUID

from rag.aplicacion.respuesta import responder
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.organizacion import fecha_legible
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.organizacion import Pregunta
from rag.puertos.preguntas import RepositorioDePreguntas

TITULOS_AL_DESHACER = 5


def legible(valor: str) -> str:
    try:
        return fecha_legible(date.fromisoformat(valor), "dia")
    except ValueError:
        return valor


APRENDIDAS = ("fecha", "temas")  # preguntas que nacen de tus correcciones (RQF-22)


def _partes(pregunta: Pregunta) -> tuple[str, str, str, str]:
    """La pregunta, los dos botones y con qué se confirma el «no»."""
    dicho, antes = esc(legible(pregunta.dicho)), esc(legible(pregunta.antes))
    if pregunta.tipo == "version":
        return (
            f"❓ ¿«{dicho}» es una versión nueva de «{antes}»?",
            "Sí, es la nueva",
            "No, es otro",
            f"✅ Anotado: «{dicho}» y «{antes}» son documentos distintos.",
        )
    if pregunta.tipo == "contradiccion":
        return (
            f"❓ {esc(pregunta.asunto)}: antes «{antes}», ahora «{dicho}». ¿Cuál vale?",
            f"El nuevo: {legible(pregunta.dicho)}",
            f"El anterior: {legible(pregunta.antes)}",
            f"✅ Vale «{antes}».",
        )
    if pregunta.tipo == "fecha":
        cuando = fecha_legible(date.fromisoformat(pregunta.dicho), pregunta.asunto)
        return (
            f"❓ ¿La fecha de «{antes}» es {cuando}?",
            "Sí",
            "No",
            f"✅ «{antes}» queda sin esa fecha.",
        )
    if pregunta.tipo == "temas":
        return (f"❓ ¿«{antes}» va en {dicho}?", "Sí", "No", f"✅ No lo pongo en {dicho}.")
    ya = esc(pregunta.entidad.nombre) if pregunta.entidad else antes
    return (
        f"❓ ¿«{dicho}» es lo mismo que «{ya}»?",
        "Sí, es lo mismo",
        "No, es otra",
        f"✅ Anotado: «{dicho}» y «{ya}» son cosas distintas.",
    )


def texto_de(pregunta: Pregunta) -> str:
    return _partes(pregunta)[0]


def al_responder(pregunta: Pregunta, si: bool) -> str:
    if not si:
        return _partes(pregunta)[3]
    dicho = esc(legible(pregunta.dicho))
    if pregunta.tipo == "version":
        return f"✅ Anotado: «{dicho}» es la versión vigente de «{esc(pregunta.antes)}»."
    if pregunta.tipo == "contradiccion":
        return f"✅ Vale «{dicho}»."
    if pregunta.tipo in APRENDIDAS:
        return f"✅ Anotado en «{esc(pregunta.antes)}»."
    ya = esc(pregunta.entidad.nombre) if pregunta.entidad else ""
    return f"✅ Anotado: «{dicho}» es lo mismo que «{ya}»."


def botones_de(pregunta: Pregunta) -> Filas:
    marca, (_, si, no, _) = pregunta.id.hex, _partes(pregunta)
    filas = [
        (Boton(si, f"preg:s:{marca}"), Boton(no, f"preg:n:{marca}")),
        (Boton("Después", "preg:l:"),),
    ]
    if pregunta.tipo in APRENDIDAS:  # volver atrás solo con su visto bueno (DC-07)
        filas.insert(1, (Boton("Sí, y aplícalo solo de ahora en adelante", f"preg:a:{marca}"),))
    return tuple(filas)


def _uuid(texto: str) -> UUID | None:
    try:
        return UUID(hex=texto)
    except ValueError:
        return None


class PantallasDePreguntas:
    def __init__(self, preguntas: RepositorioDePreguntas, canal: Canal) -> None:
        self._preguntas = preguntas
        self._canal = canal

    async def _decir(self, mensaje: Mensaje, texto: str, botones: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, botones)

    async def orden(self, persona: Persona, mensaje: Mensaje, orden: str) -> bool:
        """Verdadero si la orden era de aquí y ya quedó atendida."""
        if orden == "/pendientes":
            await self._pendientes(persona, mensaje)
        elif orden == "/deshacer":
            await self._confirmar_deshacer(persona, mensaje)
        else:
            return False
        return True

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion == "preg":
            await self._contestar(persona, mensaje, resto)
        elif accion == "desh":
            await self._deshacer(persona, mensaje, resto)
        else:
            return False
        return True

    async def _pendientes(self, persona: Persona, mensaje: Mensaje) -> None:
        abiertas = await self._preguntas.abiertas(persona)
        if not abiertas:
            await self._decir(mensaje, "✅ No tienes preguntas pendientes.")
            return
        primera, resto = abiertas[0], len(abiertas) - 1
        cola = f"\n\nQuedan {resto} más después de esta." if resto else ""
        await self._decir(mensaje, texto_de(primera) + cola, botones_de(primera))

    async def _contestar(self, persona: Persona, mensaje: Mensaje, resto: str) -> None:
        que, _, marca = resto.partition(":")
        if que == "l":
            await self._decir(mensaje, "👌 Queda en /pendientes.")
            return
        if que == "ver":
            await self._pendientes(persona, mensaje)
            return
        if que not in ("s", "n", "a") or (pregunta_id := _uuid(marca)) is None:
            return
        hecha = await self._preguntas.responder(persona, pregunta_id, que != "n")
        if hecha is None:
            await self._decir(mensaje, "Esa pregunta ya estaba respondida.")
            return
        texto = al_responder(hecha, que != "n")
        if que == "a" and hecha.tipo in APRENDIDAS:
            await self._preguntas.volver_a_aplicar(persona, hecha.tipo)
        mas = await self._preguntas.abiertas(persona)
        botones = ((Boton(f"❓ Siguiente ({len(mas)})", "preg:ver:"),),) if mas else ()
        await self._decir(mensaje, texto, botones)

    async def _confirmar_deshacer(self, persona: Persona, mensaje: Mensaje) -> None:
        ultima = await self._preguntas.ultima(persona)
        if ultima is None:
            await self._decir(mensaje, "No hay nada organizado que deshacer.")
            return
        lineas = [f"• {esc(t)}" for t in ultima.titulos[:TITULOS_AL_DESHACER]]
        if len(ultima.titulos) > TITULOS_AL_DESHACER:
            lineas.append(f"… y {len(ultima.titulos) - TITULOS_AL_DESHACER} más")
        texto = (
            "↩️ ¿Deshago la última organización?\n"
            + "\n".join(lineas)
            + "\n\nLos archivos no se tocan: pierden el título, la fecha y los temas."
        )
        marca = ultima.contexto_id.hex
        botones = (Boton("Sí, deshacer", f"desh:{marca}"), Boton("No", "desh:no"))
        await self._decir(mensaje, texto, (botones,))

    async def _deshacer(self, persona: Persona, mensaje: Mensaje, resto: str) -> None:
        if (contexto_id := _uuid(resto)) is None:
            await self._decir(mensaje, "👌 No cambié nada.")
            return
        cuantos = await self._preguntas.deshacer(persona, contexto_id)
        texto = (
            f"↩️ Deshecho: {cuantos} {'archivo volvió' if cuantos == 1 else 'archivos volvieron'}"
            " a como llegó."
            if cuantos
            else "Eso ya no se puede deshacer."
        )
        await self._decir(mensaje, texto)


async def recordar(preguntas: RepositorioDePreguntas, canal: Canal, ahora: datetime) -> None:
    """Una sola vez, a los siete días (RQF-41)."""
    for recordatorio in await preguntas.por_recordar(ahora):
        pregunta = recordatorio.pregunta
        with suppress(ErrorDeCanal):
            await canal.enviar(
                recordatorio.conversacion,
                f"⏰ Sigue pendiente:\n{texto_de(pregunta)}",
                botones_de(pregunta),
            )
