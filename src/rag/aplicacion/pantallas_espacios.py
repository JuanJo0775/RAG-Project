"""Elegir, crear y cambiar de tamaño los espacios de una persona (AMP-002 §3)."""

import secrets
from datetime import timedelta
from uuid import UUID

from rag.aplicacion.menus import menu_de
from rag.dominio.cuota import gb
from rag.dominio.espacios import huella_de_codigo
from rag.dominio.mensaje import Boton, Filas, Mensaje, Menu
from rag.dominio.persona import ADMINISTRADOR, Persona, Resumen
from rag.puertos.canal import Canal
from rag.puertos.espacios import Espacios, LimiteExcedido
from rag.puertos.reloj import Reloj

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
}


def _entero(texto: str) -> int | None:
    return int(texto) if texto.isdecimal() else None


class PantallasDeEspacios:
    def __init__(self, espacios: Espacios, canal: Canal, reloj: Reloj) -> None:
        self._espacios = espacios
        self._canal = canal
        self._reloj = reloj

    async def _decir(
        self, mensaje: Mensaje, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> None:
        await self._canal.enviar(mensaje.conversacion, texto, botones, menu)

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
        lineas = ["📂 Tus espacios"]
        filas: list[tuple[Boton, ...]] = []
        for r in await self._espacios.listar(persona):
            marca = "●" if r.espacio_id == persona.espacio_id else "○"
            tipo = "compartido" if r.tipo == "compartido" else "privado"
            lineas.append(
                f"{marca} {r.nombre} · {tipo} · {gb(r.ocupado_bytes)} de {gb(r.tamano_bytes)}"
            )
            if r.espacio_id != persona.espacio_id:
                filas.append((Boton(f"Cambiar a {r.nombre[:30]}", f"esp:act:{r.espacio_id.hex}"),))
        filas.append((Boton("➕ Nuevo espacio", "esp:nuevo"), Boton("📏 Tamaño", "esp:tam")))
        if persona.rol == ADMINISTRADOR:
            filas.append((Boton("🤝 Compartir este espacio", "esp:inv"),))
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
                mensaje, f"✅ Entraste a «{nombre}». Ahora trabajas ahí.", menu=menu_de(nueva)
            )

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
            f"📂 Ahora trabajas en «{nombre}». Lo que envíes se guarda ahí.",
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

    async def nombre(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """True si ese texto era el nombre que se estaba esperando."""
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
            f"📏 «{actual.nombre}» tiene {gb(actual.tamano_bytes)} y ocupa "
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
