"""Entrar a Control: la administración con el código de su app autenticadora (ADR-025).

Control es otro modo de la misma persona. Todo lo que cuelga de `ctl:` exige ser la
administración **y** una sesión vigente; a cualquier otra persona no se le responde nada.
"""

import re
from collections.abc import Awaitable, Callable, Mapping, Sequence

from rag.aplicacion.conexion_de_cuentas import ConexionDeCuentas
from rag.aplicacion.menus import menu_de
from rag.aplicacion.pantallas_control import PantallasDeControl
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.dominio import totp
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.persona import Persona
from rag.dominio.teclado import LARGO, mascara, teclas
from rag.puertos.administracion import Administracion
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.cuenta import CuentaDeAlmacen
from rag.puertos.pin import Pines
from rag.puertos.reloj import Reloj
from rag.puertos.segundo_paso import SegundoPaso
from rag.puertos.sesiones import VIGENCIA_CONTROL, Sesiones

BLOQUEO = "24 horas"
RESPALDO = re.compile(r"[a-z0-9]{5}-[a-z0-9]{5}")
PEDIR = "Marca el código de 6 dígitos de tu app autenticadora (o escríbelo; borraré tu mensaje)."


class Control:
    def __init__(
        self,
        segundo_paso: SegundoPaso,
        sesiones: Sesiones,
        canal: Canal,
        reloj: Reloj,
        clave: bytes,
        administracion: Administracion | None = None,
        cuentas: Sequence[CuentaDeAlmacen] = (),
        pines: Pines | None = None,
        conexion: ConexionDeCuentas | None = None,
        usado: Callable[[], Awaitable[Mapping[str, int]]] | None = None,
        retiro: RetiroDeCuentas | None = None,
    ) -> None:
        self._segundo_paso = segundo_paso
        self._sesiones = sesiones
        self._canal = canal
        self._reloj = reloj
        self._clave = clave
        self._pantallas = (
            PantallasDeControl(
                administracion, canal, reloj, cuentas, pines, conexion, usado, retiro
            )
            if administracion
            else None
        )

    async def _decir(self, mensaje: Mensaje, texto: str, botones: tuple[Boton, ...] = ()) -> None:
        await self._canal.enviar(mensaje.conversacion, texto, (botones,) if botones else ())

    async def abrir(self, persona: Persona, mensaje: Mensaje) -> None:
        """El botón o la orden de Control: solo la administración, y con código."""
        if not persona.sistema:
            return
        if await self._sesiones.tocar(persona.usuario_id, self._reloj.ahora()):
            await self._inicio(mensaje)
        else:
            await self._pedir_codigo(persona, mensaje)

    async def esperando(self, persona: Persona) -> bool:
        return persona.sistema and await self._sesiones.esperando_codigo(persona.usuario_id)

    async def cancelar(self, persona: Persona) -> None:
        await self._sesiones.esperar_codigo(persona.usuario_id, False)

    async def _pedir_codigo(self, persona: Persona, mensaje: Mensaje, antes: str = "") -> None:
        factor = await self._segundo_paso.abrir(persona.usuario_id)
        if factor is None:
            await self._decir(
                mensaje,
                "Control todavía no está activado. En tu equipo corre "
                "<code>uv run python -m rag totp-admin</code> y vuelve.",
            )
            return
        await self._sesiones.esperar_codigo(persona.usuario_id, True)
        bloqueado = factor.bloqueado_hasta
        if bloqueado is not None and bloqueado > self._reloj.ahora():
            await self._decir(
                mensaje, f"{antes}Control está bloqueado por {BLOQUEO} tras varios fallos."
            )
        else:
            texto = f"{antes}{PEDIR}\n\n{mascara('')}"
            await self._canal.enviar(mensaje.conversacion, texto, teclas())

    async def _borrar(self, mensaje: Mensaje) -> bool:
        try:
            await self._canal.borrar(mensaje.conversacion, mensaje.id)
        except ErrorDeCanal:
            return False
        return True

    async def tecla(self, persona: Persona, mensaje: Mensaje, tecla: str) -> None:
        """Un toque del teclado numérico; los dígitos se guardan en el servidor (RNF-45)."""
        usuario = persona.usuario_id
        if not persona.sistema or not await self._sesiones.esperando_codigo(usuario):
            return
        if tecla == "x":
            await self._sesiones.esperar_codigo(usuario, False)
            await self._editar(mensaje, "Cancelado.")
        elif tecla == "r":
            await self._editar(mensaje, "Escribe tu código de respaldo. Borraré tu mensaje.")
        elif tecla == "b" or (len(tecla) == 1 and tecla.isdigit()):
            digitos = await self._sesiones.teclear(usuario, tecla)
            if digitos is None:
                return
            if len(digitos) < LARGO:
                await self._editar(mensaje, f"{PEDIR}\n\n{mascara(digitos)}", teclas())
            else:
                await self._validar_teclado(persona, mensaje, digitos)

    async def _editar(self, mensaje: Mensaje, texto: str, botones: Filas = ()) -> None:
        try:
            await self._canal.editar(mensaje.conversacion, mensaje.id, texto, botones)
        except ErrorDeCanal:
            await self._canal.enviar(mensaje.conversacion, texto, botones)

    async def _validar_teclado(self, persona: Persona, mensaje: Mensaje, digitos: str) -> None:
        usuario, ahora = persona.usuario_id, self._reloj.ahora()
        factor = await self._segundo_paso.abrir(usuario)
        await self._sesiones.esperar_codigo(usuario, False)
        if factor is None:
            return
        if factor.bloqueado_hasta is not None and factor.bloqueado_hasta > ahora:
            await self._editar(mensaje, f"Control está bloqueado por {BLOQUEO} tras varios fallos.")
            return
        paso = totp.verificar(factor.secreto, digitos, ahora, factor.ultimo_paso)
        if paso is not None and await self._segundo_paso.aceptar(usuario, paso, ahora):
            await self._sesiones.entrar_control(usuario, ahora + VIGENCIA_CONTROL)
            await self._editar(mensaje, "✅ Control abierto.")
            await self._inicio(mensaje)
        elif await self._segundo_paso.fallar(usuario, ahora):
            aviso = f"⚠️ Cinco códigos incorrectos: Control quedó bloqueado {BLOQUEO}."
            await self._editar(mensaje, aviso)
        else:
            await self._sesiones.esperar_codigo(usuario, True)
            aviso = f"❌ Ese código no es válido. {PEDIR}\n\n{mascara('')}"
            await self._editar(mensaje, aviso, teclas())

    async def codigo(self, persona: Persona, mensaje: Mensaje) -> None:
        """El mensaje que sigue a la petición: un código de la app o de respaldo."""
        usuario, ahora = persona.usuario_id, self._reloj.ahora()
        factor = await self._segundo_paso.abrir(usuario)
        await self._sesiones.esperar_codigo(usuario, False)
        if factor is None:
            await self._borrar(mensaje)
            return
        if factor.bloqueado_hasta is not None and factor.bloqueado_hasta > ahora:
            await self._borrar(mensaje)
            await self._decir(mensaje, f"Control está bloqueado por {BLOQUEO} tras varios fallos.")
            return
        texto = mensaje.texto.strip().lower()
        paso = totp.verificar(factor.secreto, texto, ahora, factor.ultimo_paso)
        if paso is not None:
            valido = await self._segundo_paso.aceptar(usuario, paso, ahora)
        elif RESPALDO.fullmatch(texto):
            valido = await self._segundo_paso.gastar_respaldo(
                usuario, totp.huella(texto, self._clave), ahora
            )
        else:
            valido = False
        borrado = await self._borrar(mensaje)
        if not valido:
            await self._rechazar(persona, mensaje)
        elif not borrado:
            await self._decir(
                mensaje,
                "No pude borrar tu mensaje con el código. Bórralo tú; "
                "por seguridad no abro Control.",
            )
        else:
            await self._sesiones.entrar_control(usuario, ahora + VIGENCIA_CONTROL)
            await self._inicio(mensaje)

    async def _rechazar(self, persona: Persona, mensaje: Mensaje) -> None:
        if await self._segundo_paso.fallar(persona.usuario_id, self._reloj.ahora()):
            await self._decir(
                mensaje, f"⚠️ Cinco códigos incorrectos: Control quedó bloqueado {BLOQUEO}."
            )
            return
        await self._sesiones.esperar_codigo(persona.usuario_id, True)
        await self._decir(mensaje, "Ese código no es válido. Prueba con el siguiente de tu app.")

    async def toque(self, persona: Persona, mensaje: Mensaje, resto: str) -> None:
        if not persona.sistema:
            return  # a cualquier otra persona, ni una respuesta
        if resto == "salir":
            await self._sesiones.salir(persona.usuario_id)
            await self._canal.enviar(
                mensaje.conversacion,
                "Saliste de Control. Vuelves a tu espacio.",
                menu=menu_de(persona),
            )
        elif await self._sesiones.tocar(persona.usuario_id, self._reloj.ahora()):
            if resto == "inicio" or self._pantallas is None:
                await self._inicio(mensaje)
            else:
                await self._pantallas.toque(persona, mensaje, resto)
        else:
            await self._pedir_codigo(persona, mensaje, "⏱ Tu sesión de Control venció. ")

    async def _inicio(self, mensaje: Mensaje) -> None:
        filas: Filas = ((Boton("👤 Mi espacio", "ctl:salir"),),)
        if self._pantallas is not None:
            filas = (
                (Boton("👥 Usuarios", "ctl:usr"), Boton("➕ Invitar persona", "ctl:inv")),
                (Boton("☁️ Nubes", "ctl:nub"), Boton("👤 Mi espacio", "ctl:salir")),
            )
        await self._canal.enviar(
            mensaje.conversacion, "🛠 Control\nSe cierra sola tras 15 minutos sin usarla.", filas
        )
