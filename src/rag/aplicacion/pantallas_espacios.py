"""Elegir, crear y cambiar de tamaño los espacios de una persona (AMP-002 §3)."""

from uuid import UUID

from rag.dominio.cuota import gb
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.canal import Canal
from rag.puertos.espacios import Espacios, LimiteExcedido

GB = 10**9
TAMANOS = (1 * GB, 2 * GB, 5 * GB, 10 * GB)
MAXIMO_NOMBRE = 40
EXPLICACION = {
    "espacios": "Ya tienes el máximo de espacios que te permite la administración.",
    "asignacion": "Eso no cabe en tu nube: la suma de tus espacios no puede pasar de lo asignado.",
    "ocupado": "No puedo dejarlo más pequeño de lo que ya ocupa. Nada se borra.",
    "dueno": "Solo el dueño del espacio puede cambiarle el tamaño.",
}


def _entero(texto: str) -> int | None:
    return int(texto) if texto.isdecimal() else None


class PantallasDeEspacios:
    def __init__(self, espacios: Espacios, canal: Canal) -> None:
        self._espacios = espacios
        self._canal = canal

    async def _decir(self, mensaje: Mensaje, texto: str, botones: Filas = ()) -> None:
        await self._canal.enviar(mensaje.conversacion, texto, botones)

    async def etiqueta(self, persona: Persona) -> str:
        """«📂 Nombre\n» si la persona tiene más de un espacio; si no, nada."""
        lista = await self._espacios.listar(persona)
        if len(lista) < 2:
            return ""
        actual = next((r.nombre for r in lista if r.espacio_id == persona.espacio_id), "")
        return f"📂 {actual}\n"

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
        await self._decir(mensaje, f"📂 Ahora trabajas en «{nombre}». Lo que envíes se guarda ahí.")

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
        await self._espacios.activar(persona, nuevo)
        await self._decir(
            mensaje,
            f"✅ Creé «{escrito[:MAXIMO_NOMBRE]}» ({gb(tamano)}) y ya trabajas en él.",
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
