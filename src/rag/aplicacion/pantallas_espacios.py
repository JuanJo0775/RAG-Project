"""Elegir, crear y cambiar de tamaño los espacios de una persona (AMP-002 §3)."""

import logging
import secrets
from collections.abc import Callable
from datetime import timedelta
from typing import Literal
from uuid import UUID

from rag.aplicacion.menus import menu_de
from rag.aplicacion.respuesta import responder
from rag.dominio.cuota import gb
from rag.dominio.espacios import DIAS_DE_PAPELERA, huella_de_codigo
from rag.dominio.formato import barra, esc, negrita
from rag.dominio.mensaje import Boton, Filas, Mensaje, Menu
from rag.dominio.persona import ADMINISTRADOR, Persona, Resumen
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.espacios import Espacios, LimiteExcedido
from rag.puertos.reloj import Reloj

registro = logging.getLogger(__name__)

GB = 10**9
TAMANOS = (1 * GB, 2 * GB, 5 * GB, 10 * GB)
MAXIMO_NOMBRE = 40
VIGENCIA_INVITACION = timedelta(hours=24)
AVISO_DE_COMPARTIR = (
    "Quien entre verá TODO lo que ya hay en este espacio, también lo anterior. "
    "Lo recomendado es crear otro espacio para compartir. ¿Continuar?"
)
EXPLICACION = {
    "espacios": "Ya tienes el máximo de espacios que te permite la administración.",
    "asignacion": "Eso no cabe en tu nube: la suma de tus espacios no puede pasar de lo asignado.",
    "ocupado": "No puedo dejarlo más pequeño de lo que ya ocupa. Nada se borra.",
    "dueno": "Eso solo lo hace el dueño del espacio.",
    "personas": "Este espacio ya tiene el máximo de personas que permite la administración.",
    "unico": "Es tu único espacio: no se puede borrar. Puedes vaciarlo si quieres empezar de cero.",
    "nombre": "Ese nombre no coincide con el del espacio. No hice nada.",
}


def _entero(texto: str) -> int | None:
    return int(texto) if texto.isdecimal() else None


class PantallasDeEspacios:
    def __init__(
        self,
        espacios: Espacios,
        canal: Canal,
        reloj: Reloj,
        despertar: Callable[[], None] | None = None,
    ) -> None:
        self._espacios = espacios
        self._despertar = despertar
        self._canal = canal
        self._reloj = reloj

    async def _decir(
        self, mensaje: Mensaje, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> None:
        await responder(self._canal, mensaje, texto, botones, menu)

    async def etiqueta(self, persona: Persona) -> str:
        """«📂 Nombre\n» si la persona tiene más de un espacio; si no, nada."""
        lista = await self._espacios.listar(persona)
        if len(lista) < 2:
            return ""
        actual = next((r.nombre for r in lista if r.espacio_id == persona.espacio_id), "")
        return f"📂 {actual}\n"

    async def permite_doble(self, persona: Persona) -> bool:
        return (await self._espacios.cupo(persona)).doble

    async def actual(self, persona: Persona) -> Resumen | None:
        return next(
            (r for r in await self._espacios.listar(persona) if r.espacio_id == persona.espacio_id),
            None,
        )

    async def lista(self, persona: Persona, mensaje: Mensaje) -> None:
        lineas = [negrita("📂 Tus espacios")]
        filas: list[tuple[Boton, ...]] = []
        for r in await self._espacios.listar(persona):
            marca = "●" if r.espacio_id == persona.espacio_id else "○"
            tipo = "compartido" if r.tipo == "compartido" else "privado"
            lineas.append(
                f"{marca} {esc(r.nombre)} · {tipo} · {gb(r.ocupado_bytes)} de {gb(r.tamano_bytes)}"
                f"\n{barra(r.ocupado_bytes, r.tamano_bytes)}"
            )
            if r.espacio_id != persona.espacio_id:
                filas.append((Boton(f"Cambiar a {r.nombre[:30]}", f"esp:act:{r.espacio_id.hex}"),))
        filas.append((Boton("➕ Nuevo espacio", "esp:nuevo"), Boton("📏 Tamaño", "esp:tam")))
        if persona.rol == ADMINISTRADOR:
            filas.append((Boton("🤝 Compartir este espacio", "esp:inv"),))
            filas.append((Boton("🧹 Vaciar este espacio", "esp:vaciar"),))
            propios = [r for r in await self._espacios.listar(persona) if r.rol == ADMINISTRADOR]
            if len(propios) > 1:
                filas.append((Boton("🗑 Borrar este espacio", "esp:borrar"),))
            if await self._espacios.papelera(persona):
                filas.append((Boton("♻️ Papelera", "esp:pap"),))
        else:
            filas.append((Boton("🚪 Salir de este espacio", "esp:salir"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def toque(self, persona: Persona, mensaje: Mensaje, resto: str) -> None:
        accion, _, dato = resto.partition(":")
        if accion == "ver":
            await self.lista(persona, mensaje)
        elif accion == "act":
            await self._activar(persona, mensaje, dato)
        elif accion == "nuevo":
            await self._ofrecer_nuevo(persona, mensaje)
        elif accion == "n":
            await self._pedir_nombre(persona, mensaje, _entero(dato))
        elif accion == "tam":
            await self._ofrecer_tamano(persona, mensaje)
        elif accion == "t":
            await self._redimensionar(persona, mensaje, _entero(dato))
        elif accion == "inv":
            await self._confirmar_compartir(persona, mensaje)
        elif accion == "inv_si":
            await self._invitar(persona, mensaje)
        elif accion == "salir":
            await self._confirmar_salida(persona, mensaje)
        elif accion == "salir_si":
            await self._salir(persona, mensaje)
        elif accion == "borrar":
            await self._pedir_confirmacion(persona, mensaje, "borrar")
        elif accion == "vaciar":
            await self._pedir_confirmacion(persona, mensaje, "vaciar")
        elif accion == "pap":
            await self._papelera(persona, mensaje)
        elif accion == "rec":
            await self._recuperar(persona, mensaje, dato)

    async def _pedir_confirmacion(
        self, persona: Persona, mensaje: Mensaje, accion: Literal["borrar", "vaciar"]
    ) -> None:
        actual = await self.actual(persona)
        propios = [r for r in await self._espacios.listar(persona) if r.rol == ADMINISTRADOR]
        if persona.rol != ADMINISTRADOR or actual is None:
            await self._decir(mensaje, EXPLICACION["dueno"])
        elif accion == "borrar" and len(propios) <= 1:
            await self._decir(mensaje, EXPLICACION["unico"])
        else:
            await self._espacios.pedir_confirmacion(persona, accion)
            if accion == "borrar":
                consecuencia = (
                    f"Irá a la papelera {DIAS_DE_PAPELERA} días: nadie podrá entrar y puedes "
                    "recuperarlo. Pasado ese tiempo se borra para siempre, con todos sus archivos."
                )
            else:
                consecuencia = (
                    "Se borran todos sus archivos para siempre, también de las nubes. "
                    "El espacio y sus personas se quedan. No se puede deshacer."
                )
            await self._decir(
                mensaje,
                f"⚠️ «{esc(actual.nombre)}»: {consecuencia}\n\n"
                f"Para confirmar, escribe el nombre exacto del espacio.",
            )

    async def _papelera(self, persona: Persona, mensaje: Mensaje) -> None:
        guardados = await self._espacios.papelera(persona)
        if not guardados:
            await self._decir(mensaje, "La papelera está vacía.")
            return
        lineas = ["♻️ Papelera"]
        filas: list[tuple[Boton, ...]] = []
        for r in guardados:
            hasta = f" · se borra el {r.borrar_en:%d/%m}" if r.borrar_en else ""
            lineas.append(f"• {esc(r.nombre)} · {gb(r.tamano_bytes)}{hasta}")
            filas.append((Boton(f"Recuperar {r.nombre[:30]}", f"esp:rec:{r.espacio_id.hex}"),))
        filas.append((Boton("⬅️ Espacios", "esp:ver"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _recuperar(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        try:
            buscado = UUID(hex=dato)
            hecho = await self._espacios.recuperar(persona, buscado, self._reloj.ahora())
        except ValueError:
            return
        except LimiteExcedido as error:
            await self._decir(mensaje, EXPLICACION.get(error.motivo, EXPLICACION["espacios"]))
            return
        texto = "✅ Recuperé el espacio." if hecho else "Ese espacio ya no se puede recuperar."
        await self._decir(mensaje, texto)

    async def _confirmar_compartir(self, persona: Persona, mensaje: Mensaje) -> None:
        if persona.rol != ADMINISTRADOR:
            await self._decir(mensaje, EXPLICACION["dueno"])
            return
        botones = (Boton("Sí, invitar", "esp:inv_si"), Boton("No", "esp:ver"))
        await self._decir(mensaje, AVISO_DE_COMPARTIR, (botones,))

    async def _invitar(self, persona: Persona, mensaje: Mensaje) -> None:
        codigo = secrets.token_urlsafe(9)
        try:
            await self._espacios.invitar(
                persona, huella_de_codigo(codigo), self._reloj.ahora() + VIGENCIA_INVITACION
            )
        except LimiteExcedido as error:
            await self._decir(mensaje, EXPLICACION.get(error.motivo, EXPLICACION["dueno"]))
            return
        enlace = await self._canal.enlace_de_invitacion(codigo)
        await self._decir(
            mensaje,
            "Reenvía este enlace a quien quieras que entre. Solo sirve para alguien que ya usa "
            "el sistema, una vez, y vence en 24 horas.\n\n" + enlace,
        )

    async def canjear(self, persona: Persona, mensaje: Mensaje, codigo: str) -> None:
        """Una persona que ya usa el sistema abre el enlace de un espacio compartido."""
        espacio_id = await self._espacios.canjear(
            persona.usuario_id, huella_de_codigo(codigo), self._reloj.ahora()
        )
        if espacio_id is None:
            await self._decir(mensaje, "Esa invitación no es válida o ya venció.")
            return
        nueva = await self._espacios.activar(persona, espacio_id)
        nombre = next(
            (r.nombre for r in await self._espacios.listar(persona) if r.espacio_id == espacio_id),
            "el espacio",
        )
        if nueva is not None:
            await self._decir(
                mensaje, f"✅ Entraste a «{esc(nombre)}». Ahora trabajas ahí.", menu=menu_de(nueva)
            )
        await self._avisar_al_dueno(
            espacio_id, f"👋 {esc(mensaje.nombre)} entró a «{esc(nombre)}»."
        )

    async def _avisar_al_dueno(self, espacio_id: UUID, texto: str) -> None:
        """Un aviso que no llega nunca impide la entrada (RQF-66)."""
        dueno = await self._espacios.dueno_de(espacio_id)
        if dueno is None:
            return
        try:
            await self._canal.enviar(dueno[1], texto)  # en un chat privado, id = conversación
        except ErrorDeCanal:
            registro.warning("aviso_de_entrada_fallido", exc_info=True)

    async def _confirmar_salida(self, persona: Persona, mensaje: Mensaje) -> None:
        if persona.rol == ADMINISTRADOR:
            await self._decir(mensaje, EXPLICACION["dueno"])
            return
        botones = (Boton("Sí, salir", "esp:salir_si"), Boton("No", "esp:ver"))
        await self._decir(
            mensaje, "¿Salir de este espacio? Lo que subiste se queda en el espacio.", (botones,)
        )

    async def _salir(self, persona: Persona, mensaje: Mensaje) -> None:
        if not await self._espacios.salir(persona):
            await self._decir(mensaje, EXPLICACION["dueno"])
            return
        propio = next(
            (r for r in await self._espacios.listar(persona) if r.rol == ADMINISTRADOR), None
        )
        vuelta = (
            await self._espacios.activar(persona, propio.espacio_id) if propio is not None else None
        )
        await self._decir(
            mensaje,
            "Saliste del espacio. Vuelves a tu espacio.",
            menu=menu_de(vuelta) if vuelta else (),
        )

    async def _activar(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        try:
            espacio_id = UUID(hex=dato)
        except ValueError:
            return
        nueva = await self._espacios.activar(persona, espacio_id)
        if nueva is None:
            return  # no es suyo: para esta persona no existe
        nombre = next(
            r.nombre for r in await self._espacios.listar(nueva) if r.espacio_id == espacio_id
        )
        await self._decir(
            mensaje,
            f"📂 Ahora trabajas en «{esc(nombre)}». Lo que envíes se guarda ahí.",
            menu=menu_de(nueva),
        )

    async def _ofrecer_nuevo(self, persona: Persona, mensaje: Mensaje) -> None:
        cupo = await self._espacios.cupo(persona)
        libre = cupo.asignacion - cupo.repartido
        if cupo.espacios >= cupo.maximo:
            await self._decir(mensaje, EXPLICACION["espacios"])
        elif libre <= 0:
            reducir: Filas = ((Boton("📏 Reducir este espacio", "esp:tam"),),)
            await self._decir(
                mensaje,
                f"Ya no queda nube por repartir ({gb(cupo.repartido)} de {gb(cupo.asignacion)}). "
                "Para crear otro espacio, reduce primero el tamaño de uno existente.",
                reducir,
            )
        else:
            opciones = sorted({t for t in TAMANOS if t <= libre} | {libre})
            botones = tuple(Boton(gb(t), f"esp:n:{t}") for t in opciones)
            await self._decir(
                mensaje, f"¿De qué tamaño? Te quedan {gb(libre)} por repartir.", (botones,)
            )

    async def _pedir_nombre(self, persona: Persona, mensaje: Mensaje, tamano: int | None) -> None:
        if tamano is None or tamano <= 0:
            return
        cupo = await self._espacios.cupo(persona)
        if cupo.espacios >= cupo.maximo:
            await self._decir(mensaje, EXPLICACION["espacios"])
        elif cupo.repartido + tamano > cupo.asignacion:
            await self._decir(mensaje, EXPLICACION["asignacion"])
        else:
            await self._espacios.pedir_nombre(persona, tamano)
            await self._decir(mensaje, f"Espacio de {gb(tamano)}. ¿Cómo se llamará? Escríbelo.")

    async def introduccion_pendiente(self, persona: Persona) -> bool:
        return not await self._espacios.introduccion_vista(persona.usuario_id)

    async def introducir(self, persona: Persona, mensaje: Mensaje) -> None:
        """Primer paso de la introducción: saludo con menú y qué viene (RQF-62)."""
        await self._canal.enviar(
            mensaje.conversacion,
            f"👋 Hola, {esc(mensaje.nombre)}. Soy tu archivo en la nube: guardo cifrado "
            "todo lo que me envíes.",
            menu=menu_de(persona),
        )
        await self._canal.enviar(
            mensaje.conversacion,
            f"{negrita('Te preparo tu espacio en dos pasos')}\n"
            "Así sabrás cuánta nube tienes y dónde queda cada cosa.",
            ((Boton("Siguiente ▶", "intro:2"), Boton("Ahora no", "intro:no")),),
        )

    async def introduccion(self, persona: Persona, mensaje: Mensaje, paso: str) -> None:
        if not await self.introduccion_pendiente(persona):
            return
        if paso == "2":
            asignacion = (await self._espacios.cupo(persona)).asignacion
            await self._espacios.pedir_primer_nombre(persona, True)
            await self._decir(
                mensaje,
                f"Tienes {negrita(gb(asignacion))} de nube. Puedes dividirlos en espacios "
                "(Personal, Trabajo, Familia…).\n\nEmpecemos por el primero: "
                "¿cómo se llamará? Escríbelo.",
                (
                    (Boton("Usar «Mi espacio»", "intro:nombre"),),
                    (Boton("Ahora no", "intro:no"),),
                ),
            )
        elif paso == "nombre":
            await self._primer_espacio(persona, mensaje, "Mi espacio")
        elif paso == "no":
            await self._espacios.pedir_primer_nombre(persona, False)
            await self._espacios.marcar_introduccion(persona.usuario_id)
            await self._canal.enviar(
                mensaje.conversacion,
                "Listo. Cuando quieras, envíame un archivo. /ayuda te cuenta cómo funciona.",
                menu=menu_de(persona),
            )

    async def _primer_espacio(self, persona: Persona, mensaje: Mensaje, nombre: str) -> None:
        nombre = nombre.strip()[:MAXIMO_NOMBRE] or "Mi espacio"
        await self._espacios.pedir_primer_nombre(persona, False)
        await self._espacios.renombrar(persona, nombre)
        await self._espacios.marcar_introduccion(persona.usuario_id)
        actual = await self.actual(persona)
        uso = ""
        if actual is not None:
            ocupado, tamano = actual.ocupado_bytes, actual.tamano_bytes
            uso = f"💾 {gb(ocupado)} de {gb(tamano)}\n{barra(ocupado, tamano)}\n\n"
        await self._canal.enviar(
            mensaje.conversacion,
            f"✅ Tu primer espacio {negrita(nombre)} está listo y tiene toda tu nube.\n{uso}"
            "Envíame una foto, un documento o un audio y lo guardo ahí. "
            "Con 📂 Espacios puedes crear más.",
            menu=menu_de(persona),
        )

    async def nombre(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """True si ese texto era el nombre que se estaba esperando."""
        if await self._espacios.esperando_primer_nombre(persona):
            await self._primer_espacio(persona, mensaje, escrito)
            return True
        if (esperada := await self._espacios.confirmacion(persona)) is not None:
            await self._confirmar_con_nombre(persona, mensaje, escrito, *esperada)
            return True
        tamano = await self._espacios.pendiente(persona)
        if tamano is None:
            return False
        await self._espacios.pedir_nombre(persona, None)
        try:
            nuevo = await self._espacios.crear(persona, escrito[:MAXIMO_NOMBRE], tamano)
        except LimiteExcedido as error:
            await self._decir(mensaje, EXPLICACION.get(error.motivo, EXPLICACION["asignacion"]))
            return True
        activa = await self._espacios.activar(persona, nuevo)
        await self._decir(
            mensaje,
            f"✅ Creé «{escrito[:MAXIMO_NOMBRE]}» ({gb(tamano)}) y ya trabajas en él.",
            menu=menu_de(activa) if activa else (),
        )
        return True

    async def _confirmar_con_nombre(
        self,
        persona: Persona,
        mensaje: Mensaje,
        escrito: str,
        accion: Literal["borrar", "vaciar"],
        espacio_id: UUID,
    ) -> None:
        await self._espacios.pedir_confirmacion(persona, None)  # el nombre vale una sola vez
        if espacio_id != persona.espacio_id:
            return  # cambió de espacio entre el aviso y el nombre: no se hace nada
        try:
            if accion == "borrar":
                await self._espacios.borrar(persona, escrito, self._reloj.ahora())
            else:
                await self._espacios.vaciar(persona, escrito)
        except LimiteExcedido as error:
            await self._decir(mensaje, EXPLICACION.get(error.motivo, EXPLICACION["nombre"]))
            return
        if accion == "vaciar":
            if self._despertar is not None:
                self._despertar()  # que el mantenimiento empiece ya
            await self._decir(
                mensaje, "🧹 Estoy vaciando el espacio. Mientras tanto no recibe archivos."
            )
            return
        propio = next(
            (r for r in await self._espacios.listar(persona) if r.rol == ADMINISTRADOR), None
        )
        vuelta = await self._espacios.activar(persona, propio.espacio_id) if propio else None
        await self._decir(
            mensaje,
            f"🗑 Lo mandé a la papelera {DIAS_DE_PAPELERA} días. Puedes recuperarlo en "
            "📂 Espacios → ♻️ Papelera.",
            menu=menu_de(vuelta) if vuelta else (),
        )

    async def _ofrecer_tamano(self, persona: Persona, mensaje: Mensaje) -> None:
        if persona.rol != ADMINISTRADOR:
            await self._decir(mensaje, EXPLICACION["dueno"])
            return
        cupo = await self._espacios.cupo(persona)
        actual = next(
            r for r in await self._espacios.listar(persona) if r.espacio_id == persona.espacio_id
        )
        tope = cupo.asignacion - (cupo.repartido - actual.tamano_bytes)
        opciones = sorted({t for t in TAMANOS if actual.ocupado_bytes <= t <= tope} | {tope})
        botones = tuple(Boton(gb(t), f"esp:t:{t}") for t in opciones if t != actual.tamano_bytes)
        await self._decir(
            mensaje,
            f"📏 «{esc(actual.nombre)}» tiene {gb(actual.tamano_bytes)} y ocupa "
            f"{gb(actual.ocupado_bytes)}. Puede llegar hasta {gb(tope)}. ¿Qué tamaño le doy?",
            (botones,) if botones else (),
        )

    async def _redimensionar(self, persona: Persona, mensaje: Mensaje, tamano: int | None) -> None:
        if tamano is None or tamano <= 0:
            return
        try:
            await self._espacios.redimensionar(persona, tamano)
        except LimiteExcedido as error:
            await self._decir(mensaje, EXPLICACION.get(error.motivo, EXPLICACION["asignacion"]))
            return
        await self._decir(mensaje, f"✅ Listo: el espacio ahora es de {gb(tamano)}.")
