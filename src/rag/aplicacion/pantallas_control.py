"""Las pantallas de Control: usuarios, límites, invitar personas y nubes (AMP-002 §4)."""

import secrets
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import timedelta
from typing import Any, Literal, cast
from uuid import UUID

from rag.aplicacion.conexion_de_cuentas import PROVEEDORES, ConexionDeCuentas
from rag.aplicacion.respuesta import responder
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.dominio.cuota import gb
from rag.dominio.espacios import huella_de_codigo
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import Persona, transicion_valida
from rag.puertos.administracion import Administracion, ResumenUsuario
from rag.puertos.canal import Canal
from rag.puertos.cuenta import CuentaDeAlmacen
from rag.puertos.pin import Pines
from rag.puertos.reloj import Reloj

GB = 10**9
MB = 1024 * 1024
VIGENCIA_INVITACION = timedelta(hours=24)
# letra del botón: (columna, título, valores que se ofrecen, cómo se muestra)
LIMITES: dict[str, tuple[str, str, tuple[int, ...], Callable[[int], str]]] = {
    "a": ("asignacion_bytes", "☁️ Nube", (1 * GB, 2 * GB, 5 * GB, 10 * GB, 20 * GB), gb),
    "e": ("max_espacios", "🗂 Espacios como máximo", (1, 2, 3, 5), str),
    "p": ("max_personas", "👥 Personas por espacio", (2, 3, 5), str),
    "m": (
        "tamano_max",
        "📎 Archivo más grande",
        (10 * MB, 20 * MB, 50 * MB, 200 * MB),
        lambda v: f"{v // MB} MB",
    ),
}


ESTADOS: dict[str, tuple[Literal["activo", "suspendido", "revocado"], str]] = {
    "s": (
        "suspendido",
        "{nombre} no podrá entrar; sus datos quedan intactos y puedes reactivarla.",
    ),
    "a": ("activo", "{nombre} podrá volver a entrar."),
    "r": (
        "revocado",
        "{nombre} sale del sistema y no vuelve. Sus espacios quedan sin acceso para nadie,"
        " tampoco para sus invitados, hasta que se borren.",
    ),
}


def nombre_de_nube(cuenta: CuentaDeAlmacen) -> str:
    """«Google Drive», no «rag-gmail»."""
    return PROVEEDORES.get(cuenta.proveedor, cuenta.nombre)


def _uno(texto: str) -> int | None:
    return int(texto) if texto.isdecimal() else None


class PantallasDeControl:
    def __init__(
        self,
        administracion: Administracion,
        canal: Canal,
        reloj: Reloj,
        cuentas: Sequence[CuentaDeAlmacen],
        pines: Pines | None = None,
        conexion: ConexionDeCuentas | None = None,
        usado: Callable[[], Awaitable[Mapping[str, int]]] | None = None,
        retiro: RetiroDeCuentas | None = None,
    ) -> None:
        self._administracion = administracion
        self._canal = canal
        self._reloj = reloj
        self._cuentas = cuentas
        self._pines = pines
        self._conexion = conexion
        self._usado = usado
        self._retiro = retiro

    async def _decir(self, mensaje: Mensaje, texto: str, botones: Filas = ()) -> None:
        await responder(self._canal, mensaje, texto, botones)

    async def toque(self, persona: Persona, mensaje: Mensaje, resto: str) -> None:
        accion, _, dato = resto.partition(":")
        if accion == "usr":
            await self._usuarios(mensaje)
        elif accion == "u":
            await self._usuario(persona, mensaje, dato)
        elif accion == "x":
            await self._pedir_estado(persona, mensaje, dato)
        elif accion in LIMITES:
            await self._limite(persona, mensaje, accion, dato)
        elif accion == "c":
            await self._copias(persona, mensaje, dato)
        elif accion == "ia":
            await self._elegir_parte(mensaje, dato)
        elif accion == "iap":
            await self._fijar_parte(persona, mensaje, dato)
        elif accion == "sinpin":
            await self._quitar_pin(persona, mensaje, dato)
        elif accion == "nub":
            await self._nubes(mensaje)
        elif accion in ("cta", "des", "desok", "can", "ren"):
            await self._nube(mensaje, accion, dato)
        elif accion == "inv":
            botones = (Boton("Sí, invitar", "ctl:si:inv"), Boton("No", "ctl:inicio"))
            await self._decir(
                mensaje,
                "Vas a invitar a una persona nueva. Entrará con un enlace de un solo uso, "
                "válido 24 horas, y tendrá su propio espacio privado con la nube que le toca "
                "por defecto. ¿Continuar?",
                (botones,),
            )
        elif accion == "si":
            await self._confirmado(persona, mensaje, dato)

    async def _buscar(self, hexa: str) -> ResumenUsuario | None:
        try:
            buscado = UUID(hex=hexa)
        except ValueError:
            return None
        return next(
            (u for u in await self._administracion.usuarios() if u.usuario_id == buscado), None
        )

    async def _usuarios(self, mensaje: Mensaje) -> None:
        lineas, filas = ["👥 Usuarios"], []
        for u in await self._administracion.usuarios():
            lineas.append(
                f"• {esc(u.nombre or 'sin nombre')} · {u.estado}"
                f" · repartido {gb(u.repartido_bytes)}"
                f" de {gb(u.asignacion_bytes)} · en uso {gb(u.ocupado_bytes)}"
            )
            filas.append(
                (Boton(f"⚙️ {u.nombre[:30] or 'sin nombre'}", f"ctl:u:{u.usuario_id.hex}"),)
            )
        filas.append((Boton("⬅️ Control", "ctl:inicio"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _elegir_parte(self, mensaje: Mensaje, hexa: str) -> None:
        partes = tuple(Boton(f"{n}%", f"ctl:iap:{hexa}:{n}") for n in (10, 25, 50))
        filas = (partes, (Boton("Sin límite", f"ctl:iap:{hexa}:0"),))
        texto = "¿Qué parte del tope de IA del mes puede gastar este espacio?"
        await self._decir(mensaje, texto, filas)

    async def _fijar_parte(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        hexa, _, numero = dato.partition(":")
        if numero not in ("0", "10", "25", "50"):
            return
        try:
            espacio = UUID(hex=hexa)
        except ValueError:
            return
        parte = int(numero) or None
        await self._administracion.fijar_parte_ia(espacio, parte, por=persona.usuario_id)
        dicho = f"{parte}% del tope" if parte else "sin límite"
        volver = (Boton("⬅️ Usuarios", "ctl:usr"),)
        await self._decir(mensaje, f"🧠 IA de ese espacio: {dicho}.", (volver,))

    async def _quitar_pin(self, persona: Persona, mensaje: Mensaje, hexa: str) -> None:
        u = await self._buscar(hexa)
        if u is None or self._pines is None:
            return
        await self._pines.quitar(u.usuario_id)
        await self._usuario(persona, mensaje, hexa, "🔓 Quité su PIN.\n")

    async def _usuario(
        self, persona: Persona, mensaje: Mensaje, hexa: str, aviso: str = ""
    ) -> None:
        u = await self._buscar(hexa)
        if u is None:
            return
        lineas = [
            f"{aviso}⚙️ {esc(u.nombre or 'sin nombre')} ({u.estado})",
            f"☁️ Nube {gb(u.asignacion_bytes)} · repartido {gb(u.repartido_bytes)}"
            f" · en uso {gb(u.ocupado_bytes)}",
        ]
        if u.repartido_bytes > u.asignacion_bytes:
            lineas.append(
                "⚠️ Tiene repartido más de lo asignado: no puede crear ni agrandar espacios."
            )
        for e in u.espacios:
            lineas.append(
                f"• {esc(e.nombre)} · {e.tipo} · {gb(e.ocupado_bytes)} de {gb(e.tamano_bytes)}"
                f" · {e.miembros} persona{'s' if e.miembros != 1 else ''}"
                f" · IA {f'{e.parte_ia}%' if e.parte_ia else 'sin límite'}"
            )
        valores = {
            "a": u.asignacion_bytes,
            "e": u.max_espacios,
            "p": u.max_personas,
            "m": u.tamano_max,
        }
        copias = "doble permitida" if u.permite_2_copias else "solo simple"
        lineas.append(f"Copias: {copias}")
        filas = [
            (Boton(f"{titulo}: {mostrar(valores[letra])}", f"ctl:{letra}:{hexa}"),)
            for letra, (_, titulo, _, mostrar) in LIMITES.items()
        ]
        filas.extend(
            (Boton(f"🧠 IA de {e.nombre[:30]}", f"ctl:ia:{e.espacio_id.hex}"),)
            for e in u.espacios
            if e.espacio_id
        )
        cambio = "0" if u.permite_2_copias else "1"
        filas.append((Boton(f"💾 Copias: {copias}", f"ctl:c:{hexa}:{cambio}"),))
        if u.usuario_id != persona.usuario_id:
            filas.extend(self._botones_de_estado(u, hexa))
        if self._pines and await self._pines.leer(u.usuario_id):
            filas.append((Boton("🔓 Quitar su PIN", f"ctl:sinpin:{hexa}"),))
        filas.append((Boton("⬅️ Usuarios", "ctl:usr"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    @staticmethod
    def _botones_de_estado(u: ResumenUsuario, hexa: str) -> list[tuple[Boton]]:
        if u.estado == "activo":
            return [
                (Boton("⏸ Suspender", f"ctl:x:{hexa}:s"),),
                (Boton("🚫 Revocar", f"ctl:x:{hexa}:r"),),
            ]
        if u.estado == "suspendido":
            return [
                (Boton("▶️ Reactivar", f"ctl:x:{hexa}:a"),),
                (Boton("🚫 Revocar", f"ctl:x:{hexa}:r"),),
            ]
        return []  # un revocado no vuelve

    async def _limite(self, persona: Persona, mensaje: Mensaje, letra: str, dato: str) -> None:
        hexa, _, valor = dato.partition(":")
        columna, titulo, ofrecidos, mostrar = LIMITES[letra]
        u = await self._buscar(hexa)
        if u is None:
            return
        if not valor:
            botones = tuple(Boton(mostrar(v), f"ctl:{letra}:{hexa}:{v}") for v in ofrecidos)
            nota = (
                f" (hoy pueden llegar hasta {self._canal.maximo_de_entrada // MB} MB)"
                if letra == "m"
                else ""
            )
            await self._decir(
                mensaje,
                f"{titulo} de {esc(u.nombre or 'esta persona')}{nota}. ¿Cuánto?",
                (botones, (Boton("⬅️ Atrás", f"ctl:u:{hexa}"),)),
            )
            return
        nuevo = _uno(valor)
        if nuevo is None or nuevo not in ofrecidos:
            return
        if letra == "a" and nuevo < u.asignacion_bytes:
            botones = (Boton("Sí, bajar", f"ctl:si:a:{hexa}:{nuevo}"), Boton("No", f"ctl:u:{hexa}"))
            await self._decir(
                mensaje,
                f"Vas a bajar la nube de {esc(u.nombre or 'esta persona')} a {gb(nuevo)}. "
                "No se borra nada, pero no podrá crear ni agrandar espacios hasta liberar lo "
                "que pase. ¿Seguro?",
                (botones,),
            )
            return
        await self._aplicar(persona, mensaje, u, columna, nuevo)

    async def _copias(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        hexa, _, valor = dato.partition(":")
        u = await self._buscar(hexa)
        if u is None or valor not in ("0", "1"):
            return
        if valor == "1":
            await self._aplicar(persona, mensaje, u, "permite_2_copias", True)
            return
        botones = (Boton("Sí, solo simple", f"ctl:si:c:{hexa}:0"), Boton("No", f"ctl:u:{hexa}"))
        await self._decir(
            mensaje,
            f"{esc(u.nombre or 'Esta persona')} podrá guardar solo con una copia: ocupa menos, "
            "pero es menos seguro. ¿Seguro?",
            (botones,),
        )

    async def _aplicar(
        self, persona: Persona, mensaje: Mensaje, u: ResumenUsuario, columna: str, valor: object
    ) -> None:
        cambio = cast("dict[str, Any]", {columna: valor})
        await self._administracion.fijar_limites(u.usuario_id, por=persona.usuario_id, **cambio)
        await self._usuario(persona, mensaje, u.usuario_id.hex, "✅ Listo.\n")

    async def _confirmado(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        accion, _, resto = dato.partition(":")
        if accion == "inv":
            await self._invitar(persona, mensaje)
            return
        if accion == "x":
            await self._cambiar_estado(persona, mensaje, resto)
            return
        hexa, _, valor = resto.partition(":")
        u = await self._buscar(hexa)
        numero = _uno(valor)
        if u is None or numero is None:
            return
        if accion == "a" and numero in LIMITES["a"][2]:
            await self._aplicar(persona, mensaje, u, "asignacion_bytes", numero)
        elif accion == "c" and numero == 0:
            await self._aplicar(persona, mensaje, u, "permite_2_copias", False)

    async def _cambiar_estado(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        hexa, _, letra = dato.partition(":")
        u = await self._buscar(hexa)
        if u is None or letra not in ESTADOS:
            return
        destino = ESTADOS[letra][0]
        hecho = await self._administracion.cambiar_estado(
            u.usuario_id, destino, por=persona.usuario_id
        )
        await self._usuario(
            persona, mensaje, hexa, "✅ Listo.\n" if hecho else "No se pudo cambiar.\n"
        )

    async def _pedir_estado(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        hexa, _, letra = dato.partition(":")
        u = await self._buscar(hexa)
        if u is None or u.usuario_id == persona.usuario_id or letra not in ESTADOS:
            return
        destino, aviso = ESTADOS[letra]
        if not transicion_valida(u.estado, destino):
            return
        nombre = u.nombre or "esta persona"
        botones = (Boton("Sí, confirmar", f"ctl:si:x:{hexa}:{letra}"), Boton("No", f"ctl:u:{hexa}"))
        await self._decir(mensaje, f"¿Seguro? {aviso.format(nombre=esc(nombre))}", (botones,))

    async def _invitar(self, persona: Persona, mensaje: Mensaje) -> None:
        codigo = secrets.token_urlsafe(9)
        vence = self._reloj.ahora() + VIGENCIA_INVITACION
        await self._administracion.invitar_persona(
            huella_de_codigo(codigo), persona.usuario_id, vence
        )
        enlace = await self._canal.enlace_de_invitacion(codigo)
        await self._decir(
            mensaje,
            "Reenvía este enlace a la persona. Sirve una vez y vence en 24 horas.\n\n" + enlace,
        )

    async def _nubes(self, mensaje: Mensaje) -> None:
        capacidad = sum(c.capacidad for c in self._cuentas if not (c.solo_respaldo or c.saliendo))
        nube = await self._administracion.nube(capacidad)
        usado = await self._usado() if self._usado else {}
        lineas = [
            "☁️ Nubes",
            *(
                f"• {nombre_de_nube(c)}: {gb(usado.get(c.nombre, 0))} "
                + ("en segundas copias" if c.solo_respaldo else f"de {gb(c.capacidad)}")
                + (" · saliendo" if c.saliendo else "")
                for c in self._cuentas
            ),
            f"Asignado a usuarios: {gb(nube.asignado)}",
            f"Capacidad real: {gb(nube.capacidad)}",
            f"Guardado: {gb(nube.ocupado)}",
        ]
        sin_nube = all(c.solo_respaldo for c in self._cuentas)
        if sin_nube:
            lineas.append("Aún no hay ninguna nube: conecta una para empezar a guardar.")
            if self._conexion is None:
                lineas.append(
                    "Para conectarla desde aquí falta la dirección pública del servicio "
                    "(variable RAG_URL_PUBLICA)."
                )
        if nube.asignado > nube.capacidad and not sin_nube:
            lineas.append(
                "⚠️ Asignaste más nube de la que hay. Amplía las cuentas o baja asignaciones."
            )
        filas = [
            (Boton(f"➕ Conectar {nombre}", f"ctl:cta:{clave}"),)
            for clave, nombre in (self._conexion.disponibles() if self._conexion else ())
        ]
        filas += [
            (Boton(f"🔑 Volver a entrar en {nombre}", f"ctl:ren:{clave}"),)
            for clave, nombre in (self._conexion.renovables() if self._conexion else ())
        ]
        filas += [
            (Boton(f"↩️ Cancelar salida de {nombre_de_nube(c)}", f"ctl:can:{c.nombre}"),)
            if c.saliendo
            else (Boton(f"⛔ Desconectar {nombre_de_nube(c)}", f"ctl:des:{c.nombre}"),)
            for c in self._cuentas
            if self._retiro
        ]
        filas.append((Boton("⬅️ Control", "ctl:inicio"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _nube(self, mensaje: Mensaje, accion: str, dato: str) -> None:
        if accion in ("cta", "ren"):
            await self._conectar_cuenta(mensaje, dato, accion == "ren")
            return
        if self._retiro is None:
            return
        volver = (Boton("⬅️ Nubes", "ctl:nub"),)
        cuenta = next((c for c in self._cuentas if c.nombre == dato), None)
        nombre = nombre_de_nube(cuenta) if cuenta else esc(dato)
        if accion == "can":
            hecho = await self._retiro.cancelar(dato)
            texto = (
                f"{nombre} se queda conectada y vuelve a recibir archivos. Lo que ya se mudó "
                "sigue donde quedó."
                if hecho
                else "Esa nube no estaba saliendo."
            )
            await self._decir(mensaje, texto, (volver,))
            return
        si = accion == "desok"
        motivo = await (self._retiro.pedir(dato) if si else self._retiro.motivo(dato))
        if motivo:
            await self._decir(mensaje, motivo, (volver,))
        elif si:
            await self._decir(
                mensaje,
                f"{nombre} está saliendo: ya no recibe archivos y voy mudando los suyos. "
                "Te aviso cuando quede desconectada.",
                (volver,),
            )
        else:
            boton = Boton("Sí, desconectar", f"ctl:desok:{dato}")
            texto = (
                f"¿Desconectar {nombre}? Solo tiene segundas copias: las paso a otra nube si "
                "caben y, si no, las borro; cada archivo conserva su copia principal."
                if cuenta and cuenta.solo_respaldo
                else f"¿Desconectar {nombre}? Primero paso sus archivos a otra nube y compruebo "
                "cada uno; solo entonces la quito. Los respaldos de la base que haya ahí se "
                "borran. El permiso que diste se retira en la web del proveedor."
            )
            await self._decir(mensaje, texto, ((boton,), volver))

    async def _conectar_canal(self, mensaje: Mensaje) -> None:
        codigo = self._conexion.codigo() if self._conexion else None
        volver = ((Boton("⬅️ Nubes", "ctl:nub"),),)
        if codigo is None:
            await self._decir(mensaje, "Telegram ya está conectado o no está disponible.", volver)
            return
        texto = (
            "1. Crea un canal privado, solo para esto.\n"
            "2. Añade este bot como administrador.\n"
            f"3. Publica en el canal este código: {codigo}\n\n"
            "Sirve 10 minutos y una vez. Ahí quedarán segundas copias cifradas: no borres sus "
            "mensajes. Si en un minuto no te confirmo, revisa que sea un canal privado (no un "
            "grupo) y que el bot sea administrador."
        )
        await self._decir(mensaje, texto, volver)

    async def _conectar_cuenta(
        self, mensaje: Mensaje, proveedor: str, renueva: bool = False
    ) -> None:
        if proveedor == "telegram":
            await self._conectar_canal(mensaje)
            return
        enlace = self._conexion.enlace(proveedor, renueva) if self._conexion else None
        volver = ((Boton("⬅️ Nubes", "ctl:nub"),),)
        if enlace is None:
            await self._decir(mensaje, "Esa nube ya está conectada o no está disponible.", volver)
            return
        texto = (
            "Abre este enlace y escribe ahí los datos de la cuenta. Sirve 10 minutos y una vez. "
            "No la escribas aquí, en el chat.\n\n" + enlace
        )
        await self._decir(mensaje, texto, volver)
