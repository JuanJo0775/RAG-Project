"""«📥 Guardar»: elegir el espacio, enviar de todo y cerrar. Ahí lo escrito se guarda."""

from collections.abc import Awaitable, Callable
from uuid import UUID

from rag.aplicacion.menus import MENU_GUARDANDO, menu_de
from rag.aplicacion.respuesta import responder
from rag.dominio.formato import esc
from rag.dominio.mensaje import Adjunto, Boton, Filas, Mensaje, Menu
from rag.dominio.notas import PLAZO_SIN_ACTIVIDAD, nombre_de_nota
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal
from rag.puertos.espacios import Espacios
from rag.puertos.reloj import Reloj

CERRADO = "✅ Cerré el modo guardar."
# Mirar lo guardado no cierra el modo; cualquier otro botón sí.
TOQUES_DE_CONSULTA = {
    "arc",
    "arch",
    "pag",
    "ver",
    "orig",
    "nada",
    "preg",
    "desh",
    "zip",
    "inf",
    "bor",
    "borsi",
    "pape",
    "rest",
    "aj",
    "sel",
    "mov",
    "mv",
    "sug",
    "tem",
    "temsi",
    "temno",
}


class PantallasDeGuardado:
    def __init__(
        self,
        espacios: Espacios,
        canal: Canal,
        reloj: Reloj,
        al_cerrar: Callable[[UUID, str], Awaitable[None]] | None = None,
    ) -> None:
        self._al_cerrar = al_cerrar  # lo enviado ya se puede organizar
        self._espacios = espacios
        self._canal = canal
        self._reloj = reloj

    async def _decir(
        self, mensaje: Mensaje, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> None:
        await responder(self._canal, mensaje, texto, botones, menu)

    async def _nombre(self, persona: Persona) -> str:
        lista = await self._espacios.listar(persona)
        return next((r.nombre for r in lista if r.espacio_id == persona.espacio_id), "")

    async def abierto(self, persona: Persona) -> bool:
        return await self._espacios.guardando_hasta(persona) is not None

    async def ofrecer(self, persona: Persona, mensaje: Mensaje) -> None:
        lista = await self._espacios.listar(persona)
        if len(lista) < 2:
            await self._abrir(persona, mensaje)
            return
        filas = tuple((Boton(f"📂 {r.nombre[:30]}", f"gua:{r.espacio_id.hex}"),) for r in lista)
        await self._decir(mensaje, "📥 ¿En qué espacio guardo?", filas)

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        """Verdadero si el botón era de aquí y ya quedó atendido."""
        if accion == "gua":
            await self._elegir(persona, mensaje, resto)
            return True
        if accion not in TOQUES_DE_CONSULTA and await self.abierto(persona):
            await self.cerrar(persona, mensaje)
        return False

    async def _elegir(self, persona: Persona, mensaje: Mensaje, dato: str) -> None:
        try:
            elegido = UUID(hex=dato)
        except ValueError:
            return
        nueva = await self._espacios.activar(persona, elegido)
        if nueva is not None:  # None: no es miembro de ese espacio
            await self._abrir(nueva, mensaje)

    async def _renovar(self, persona: Persona) -> None:
        await self._espacios.guardar_hasta(persona, self._reloj.ahora() + PLAZO_SIN_ACTIVIDAD)

    async def _abrir(self, persona: Persona, mensaje: Mensaje) -> None:
        await self._renovar(persona)
        await self._decir(
            mensaje,
            f"📥 Guardando en «{esc(await self._nombre(persona))}».\n"
            "Envía fotos, documentos o audios, o escribe: cada texto queda como una nota.\n"
            "Para contar algo de un archivo, respóndele.\n"
            "Toca ✅ Terminar cuando acabes.",
            menu=MENU_GUARDANDO,
        )

    async def cerrar(self, persona: Persona, mensaje: Mensaje, aviso: str = CERRADO) -> None:
        await self._espacios.guardar_hasta(persona, None)
        if self._al_cerrar:
            await self._al_cerrar(persona.espacio_id, mensaje.conversacion)
        await self._decir(mensaje, aviso, menu=menu_de(persona))

    async def terminar(self, persona: Persona, mensaje: Mensaje) -> None:
        if not await self.abierto(persona):
            await self._decir(mensaje, "No estabas guardando nada.", menu=menu_de(persona))
            return
        nombre = esc(await self._nombre(persona))
        listo = f"✅ Listo: lo que enviaste quedó en «{nombre}».\n"
        await self.cerrar(persona, mensaje, listo + "Lo que escribas ahora es para buscar.")

    async def recibir(self, persona: Persona, mensaje: Mensaje, es_orden: bool) -> Adjunto | None:
        """Con el modo abierto, lo escrito vuelve como nota y cada envío renueva el plazo."""
        hasta = await self._espacios.guardando_hasta(persona)
        if hasta is None:
            return None
        if hasta <= self._reloj.ahora():
            aviso = "⌛ Cerré el modo guardar: llevaba 30 minutos sin actividad."
            await self.cerrar(persona, mensaje, aviso)
            return None
        escrito = "" if mensaje.adjuntos else mensaje.texto.strip()
        if es_orden and escrito:  # cambió de idea: eso no es una nota
            await self.cerrar(persona, mensaje)
            return None
        await self._renovar(persona)
        if not escrito:
            return None
        tamano = len(mensaje.texto.encode())
        return Adjunto("nota", mensaje.texto, nombre_de_nota(escrito), tamano)
