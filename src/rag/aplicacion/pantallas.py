"""Lo que cada persona ve y puede hacer, según su rol (C07 §6, C08 §2)."""

import logging
import tempfile
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from rag.aplicacion.acceso_externo import AccesoExterno
from rag.aplicacion.almacen import Almacen, NoRecuperable
from rag.aplicacion.control import Control
from rag.aplicacion.interprete import Interprete
from rag.aplicacion.lectura_externa import Lectura
from rag.aplicacion.menus import (
    AJUSTES,
    ARCHIVOS,
    AYUDA,
    CONTROL,
    ESPACIOS,
    ESTADO,
    GUARDAR,
    PERSONAS,
    TERMINAR,
    menu_de,
)
from rag.aplicacion.pantallas_archivos import PantallasDeArchivos, PorSignificado
from rag.aplicacion.pantallas_conexion import PantallasDeConexion
from rag.aplicacion.pantallas_correccion import PantallasDeCorreccion
from rag.aplicacion.pantallas_depuracion import PantallasDeDepuracion
from rag.aplicacion.pantallas_espacios import PantallasDeEspacios
from rag.aplicacion.pantallas_exportar import PantallasDeExportacion
from rag.aplicacion.pantallas_guardar import PantallasDeGuardado
from rag.aplicacion.pantallas_informes import PantallasDeInformes
from rag.aplicacion.pantallas_mover import PantallasDeMover
from rag.aplicacion.pantallas_papelera import PantallasDePapelera
from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.aplicacion.pantallas_pin import PantallasDePin, es_destructivo
from rag.aplicacion.pantallas_preguntas import PantallasDePreguntas
from rag.aplicacion.pantallas_temas import PantallasDeTemas
from rag.aplicacion.plantillas import Plantillas
from rag.aplicacion.presupuesto import Presupuesto
from rag.aplicacion.respuesta import responder
from rag.aplicacion.sugerencias import PantallasDeSugerencias
from rag.dominio.archivo import Guardado
from rag.dominio.busqueda import fecha_corta
from rag.dominio.cuota import gb
from rag.dominio.formato import barra, esc, negrita
from rag.dominio.mensaje import Adjunto, Boton, Filas, Mensaje, Menu
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.acceso_externo import LecturaExterna
from rag.puertos.archivos import RepositorioDeArchivos
from rag.puertos.bandeja import BandejaDeEntrada
from rag.puertos.canal import Canal, ErrorDeCanal
from rag.puertos.catalogo import Catalogo
from rag.puertos.correccion import RepositorioDeCorrecciones
from rag.puertos.cuenta import CuentaDeAlmacen
from rag.puertos.depuracion import Depuraciones
from rag.puertos.directorio import Directorio
from rag.puertos.espacios import Espacios, LimiteExcedido
from rag.puertos.exportacion import Exportacion
from rag.puertos.informes import Documentos, RepositorioDeInformes
from rag.puertos.papelera import PapeleraDeArchivos
from rag.puertos.pin import Pines
from rag.puertos.preguntas import RepositorioDePreguntas
from rag.puertos.reloj import Reloj
from rag.puertos.sugerencias import Sugerencias
from rag.puertos.temas import Temas

registro = logging.getLogger(__name__)

DEL_MENU = {
    ARCHIVOS: "/archivos",
    ESTADO: "/estado",
    PERSONAS: "/personas",
    "👥 Personas": "/personas",  # teclados que ya estaban en los chats
    AJUSTES: "/ajustes",
    AYUDA: "/ayuda",
    ESPACIOS: "/espacio",
    CONTROL: "/control",
    GUARDAR: "/guardar",
    TERMINAR: "/terminar",
}

# Lo que exige administrar (DS-02): órdenes y primera parte del dato de cada botón.
SOLO_ADMIN = {"/personas", "/usuarios", "/invitar", "/revocar", "/ajustes", "/sensible"}
BOTONES_ADMIN = {"per", "inv", "quitar", "quitar_si", "sens", "copias", "copias_si", "prop"}
BOTONES_ADMIN |= {"prop_si", "prop_otro", "prop_luego", "prop_buscar"}
SOLO_ADMINISTRACION = "Eso lo hace la administración del espacio."

VIGENCIA_INVITACION = timedelta(hours=24)
AYUDA_TEXTO = "Envíame fotos, documentos o audios y los guardo cifrados. "
AYUDA_TEXTO += "Usa los botones de abajo, o escribe un nombre o una fecha para buscar.\n"
AYUDA_TEXTO += "📥 Guardar: eliges el espacio y ahí lo que escribas queda como nota.\n"
AYUDA_TEXTO += "💡 Envía las fotos importantes como archivo para no perder calidad.\n"
AYUDA_TEXTO += "Toca un archivo para ver su ficha; desde ahí lo descargas o lo borras.\n"
AYUDA_TEXTO += "🧹 /limpiar borra los mensajes recientes de este chat.\n"
AYUDA_TEXTO += "🗑 /depurar (administración): libera espacio borrando originales que elijas.\n"
AYUDA_TEXTO += "🗄 /exportar (administración): los datos del espacio en JSON Lines.\n"
AYUDA_TEXTO += "🔒 /pin: protege tu archivo con 6 dígitos."
AYUDA_IA = (
    "\n🔎 Leo lo que envías con IA de Google para que lo encuentres por lo que dice; lo de un "
    "espacio sensible no sale de aquí. De los audios guardo la transcripción y borro el audio "
    "cuando compruebo que está completa.\n"
    "🗂 Ordeno solo lo que guardas por tema y fecha. /pendientes: mis dudas. "
    "/deshacer: lo último que organicé. Para corregir algo, responde a su mensaje.\n"
    "Si respondes a un archivo contando qué es, queda guardado con él.\n"
    "📝 Pídeme «hazme el informe de julio» (añade «con evidencias» para el paquete) o "
    "«hazme la tabla de julio».\n"
    "🔌 Para usar Claude, ChatGPT u otra IA: en Espacios, «Conectar una IA», o pídeme «el "
    "informe de julio para mi IA».\n"
    "📐 Añade «con la plantilla resumen» (o actividades, cronología). Para la tuya, guarda un "
    "archivo o nota llamado «plantilla colegio» y pide «con el formato colegio»."
)
TEXTO_EN_UN_MENSAJE = 3500
LOTE_DE_BORRADO, LOTES_DE_BORRADO = 100, 5  # hasta 500 mensajes recientes


class Pantallas:
    def __init__(
        self,
        directorio: Directorio,
        catalogo: Catalogo,
        almacen: Almacen,
        cuentas: Sequence[CuentaDeAlmacen],
        repositorio: RepositorioDeArchivos,
        canal: Canal,
        reloj: Reloj,
        copias_por_defecto: int = 1,
        espacios: Espacios | None = None,
        despertar: Callable[[], None] | None = None,
        control: Control | None = None,
        analiza: bool = False,
        al_cerrar_envio: Callable[[UUID, str], Awaitable[None]] | None = None,
        preguntas: RepositorioDePreguntas | None = None,
        correcciones: PantallasDeCorreccion | None = None,
        interprete: Interprete | None = None,
        significado: PorSignificado | None = None,
        informes: RepositorioDeInformes | None = None,
        depuraciones: Depuraciones | None = None,
        presupuesto: Presupuesto | None = None,
        exportacion: Exportacion | None = None,
        pines: Pines | None = None,
        papelera: PapeleraDeArchivos | None = None,
        temas: Temas | None = None,
        bandeja: BandejaDeEntrada | None = None,
        sugerencias: tuple[Sugerencias, RepositorioDeCorrecciones] | None = None,
        documentos: Documentos | None = None,
        accesos: AccesoExterno | None = None,
        lectura_externa: LecturaExterna | None = None,
        url_publica: str | None = None,
    ) -> None:
        self._directorio = directorio
        self._catalogo = catalogo
        self._almacen = almacen
        self._cuentas = cuentas
        self._repositorio = repositorio
        self._canal = canal
        self._reloj = reloj
        self._copias = copias_por_defecto
        self._control = control
        self._ayuda = AYUDA_TEXTO + (AYUDA_IA if analiza else "")
        self._despertar = despertar
        self._correcciones = correcciones
        self._preguntas = PantallasDePreguntas(preguntas, canal) if preguntas else None
        self._paquete = PantallasDePaquete(catalogo, almacen, canal)
        self._archivos = PantallasDeArchivos(
            catalogo, canal, reloj, interprete, self._paquete, significado
        )
        self._presupuesto = presupuesto
        self._papelera = (
            PantallasDePapelera(papelera, canal, reloj, self._buscar) if papelera else None
        )
        self._archivos.borra = papelera is not None
        self._temas = PantallasDeTemas(temas, catalogo, canal) if temas else None
        self._archivos.renombra_temas = temas is not None
        self._pin = PantallasDePin(pines, canal, reloj) if pines else None
        self._exportacion = PantallasDeExportacion(exportacion, canal) if exportacion else None
        self._depuracion = (
            PantallasDeDepuracion(depuraciones, catalogo, canal, self._paquete, despertar)
            if depuraciones
            else None
        )
        plantillas = Plantillas(catalogo, lectura_externa.fuentes) if lectura_externa else None
        self._informes = (
            PantallasDeInformes(
                informes,
                self._archivos.hallar,
                self._paquete,
                canal,
                catalogo,
                documentos,
                despertar,
                plantillas,
                presupuesto,
            )
            if informes and documentos
            else None
        )
        self.lectura = (
            Lectura(
                lectura_externa,
                catalogo,
                self._archivos.hallar_amplio,
                accesos,
                almacen,
                url_publica or "",
                plantillas,
            )
            if accesos and lectura_externa and plantillas
            else None
        )
        self._conexion = (
            PantallasDeConexion(accesos, self.lectura, canal, url_publica)
            if accesos and self.lectura
            else None
        )
        self._espacios = (
            PantallasDeEspacios(espacios, canal, reloj, despertar) if espacios else None
        )
        if self._espacios:
            self._espacios.conecta = self._conexion is not None
            self._espacios.al_estrenar = self._pedir_proposito  # RQF-15: cada espacio nuevo
            self._espacios.borra_archivos = papelera is not None
            self._espacios.hay_nube = lambda: any(
                not (c.solo_respaldo or c.saliendo) for c in cuentas
            )
        self.al_recibir: Callable[[], None] = lambda: None  # hay algo nuevo que guardar
        self._mover = (
            PantallasDeMover(
                catalogo,
                espacios,
                bandeja,
                papelera,
                canal,
                reloj,
                self._buscar,
                lambda: self.al_recibir(),
            )
            if espacios and bandeja and papelera
            else None
        )
        self._archivos.puede_mover = self._mover.puede if self._mover else None
        self._sugerencias = (
            PantallasDeSugerencias(
                *sugerencias,
                catalogo,
                espacios,
                canal,
                reloj,
                papelera,
                temas,
            )
            if sugerencias and espacios
            else None
        )
        self._guardado = (
            PantallasDeGuardado(espacios, canal, reloj, al_cerrar_envio) if espacios else None
        )

    async def esperando_codigo(self, persona: Persona) -> bool:
        if self._pin and await self._pin.esperando(persona):
            return True
        return await self._control.esperando(persona) if self._control else False

    async def nota(self, persona: Persona, mensaje: Mensaje) -> Adjunto | None:
        """Lo escrito, convertido en nota si la persona está guardando."""
        if self._guardado is None:
            return None
        escrito = mensaje.texto.strip()
        if DEL_MENU.get(escrito, escrito) == "/terminar":
            return None  # lo atiende su orden
        es_orden = escrito.startswith("/") or escrito in DEL_MENU
        return await self._guardado.recibir(persona, mensaje, es_orden)

    async def sobre_un_archivo(self, persona: Persona, mensaje: Mensaje) -> bool:
        """Lo escrito respondiendo a un archivo va con él, no suelto (RQF-84)."""
        escrito = mensaje.texto.strip()
        if self._correcciones is None or mensaje.adjuntos or not escrito:
            return False
        if escrito.startswith("/") or escrito in DEL_MENU:
            return False
        if not await self._correcciones.habla_de_archivos(persona, mensaje):
            return False
        if self._guardado:  # sigue guardando: se renueva el plazo sin crear nota
            await self._guardado.recibir(persona, replace(mensaje, texto=""), False)
        return True

    async def etiqueta(self, persona: Persona) -> str:
        """El nombre del espacio para los avisos, solo si la persona tiene más de uno."""
        return await self._espacios.etiqueta(persona) if self._espacios else ""

    async def _decir(
        self, mensaje: Mensaje, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> None:
        await responder(self._canal, mensaje, texto, botones, menu)

    async def bienvenida(self, persona: Persona, mensaje: Mensaje) -> None:
        if (
            self._espacios
            and persona.rol == ADMINISTRADOR
            and await self._espacios.introduccion_pendiente(persona)
        ):
            await self._directorio.pedir_proposito(persona, None)  # el texto será el nombre
            await self._espacios.introducir(persona, mensaje)
            return
        saludo = f"👋 Hola, {esc(mensaje.nombre)}. Soy tu archivo.\n\n{self._ayuda}"
        await self._decir(mensaje, saludo, menu=menu_de(persona))
        if persona.rol == ADMINISTRADOR:
            espacio = await self._directorio.espacio(persona)
            if espacio.proposito is None and espacio.borrador is not None:
                await self._pedir_proposito(persona, mensaje)

    async def _pedir_proposito(self, persona: Persona, mensaje: Mensaje) -> None:
        await self._directorio.pedir_proposito(persona, "")
        await self._decir(
            mensaje,
            "¿Para qué es este espacio? Escríbelo en una frase.",
            ((Boton("Después", "prop_luego"),),),
        )

    async def texto(self, persona: Persona, mensaje: Mensaje) -> None:
        """Una orden, un botón del menú o texto libre."""
        escrito = mensaje.texto.strip()
        if self._control and await self._control.esperando(persona):
            if escrito.startswith("/") or escrito in DEL_MENU:
                await self._control.cancelar(persona)  # cambió de idea: no era un código
            else:
                await self._control.codigo(persona, mensaje)
                return
        if self._pin and await self._pin.escrito(persona, mensaje):
            return
        orden, _, resto = DEL_MENU.get(escrito, escrito).partition(" ")
        if not await self._con_pin(persona, mensaje, orden):
            return
        if orden == "/start" and resto and self._espacios:
            await self._espacios.canjear(persona, mensaje, resto.strip())
        elif orden == "/start":
            await self.bienvenida(persona, mensaje)
        elif orden.startswith("/"):
            if orden in SOLO_ADMIN and persona.rol != ADMINISTRADOR:
                await self._decir(mensaje, SOLO_ADMINISTRACION)
            else:
                await self._orden(persona, mensaje, orden, resto.strip())
        else:
            await self._texto_libre(persona, mensaje, escrito)

    async def _con_pin(self, persona: Persona, mensaje: Mensaje, orden: str) -> bool:
        """Control tiene su propio código y una invitación trae el suyo: no piden PIN."""
        if self._pin is None or orden in ("/control", "/start"):
            return True
        confirma = not orden.startswith("/") and self._espacios is not None
        destructiva = orden == "/revocar" or (
            confirma and await self._espacios.confirmando(persona)  # type: ignore[union-attr]
        )
        return await self._pin.paso(persona, mensaje, destructiva)

    async def _con_pin_en_toque(self, persona: Persona, mensaje: Mensaje, accion: str) -> bool:
        if self._pin is None or accion in ("pin", "ctl"):
            return True
        return await self._pin.paso(persona, mensaje, es_destructivo(mensaje.dato))

    async def _orden(self, persona: Persona, mensaje: Mensaje, orden: str, resto: str) -> None:
        if await self._orden_de_otra_pantalla(persona, mensaje, orden):
            return
        if orden == "/archivos":
            await self._archivos.resumen(persona, mensaje)
        elif orden == "/estado":
            await self._estado(persona, mensaje)
        elif orden == "/control":
            if self._control:
                await self._control.abrir(persona, mensaje)
        elif orden == "/guardar" and self._guardado:
            await self._guardado.ofrecer(persona, mensaje)
        elif orden == "/terminar" and self._guardado:
            await self._guardado.terminar(persona, mensaje)
        elif orden == "/espacio" and self._espacios:
            await self._espacios.lista(persona, mensaje)
        elif orden in ("/personas", "/usuarios"):
            await self._personas(persona, mensaje)
        elif orden == "/invitar" and self._espacios:
            await self._espacios.toque(persona, mensaje, "inv")
        elif orden == "/revocar":
            await self._quitar(persona, mensaje, resto)
        elif orden == "/limpiar":
            await self._confirmar_limpieza(mensaje)
        elif orden == "/ajustes":
            await self._ajustes(persona, mensaje)
        elif orden == "/sensible":
            await self._sensible(persona, mensaje, resto != "no")
        else:
            await self._decir(mensaje, self._ayuda, menu=menu_de(persona))

    async def _orden_de_otra_pantalla(self, persona: Persona, mensaje: Mensaje, orden: str) -> bool:
        """Las preguntas, la depuración, la exportación y el PIN atienden sus órdenes."""
        for pantalla in (self._preguntas, self._depuracion, self._exportacion, self._pin):
            if pantalla and await pantalla.orden(persona, mensaje, orden):
                return True
        return False

    async def _texto_libre(self, persona: Persona, mensaje: Mensaje, escrito: str) -> None:
        # Responder a algo guardado es corregirlo o contestar, no buscar (RQF-05).
        if self._correcciones and await self._correcciones.atender(persona, mensaje):
            return
        if self._espacios and await self._espacios.nombre(persona, mensaje, escrito):
            return
        if self._temas and await self._temas.texto(persona, mensaje, escrito):
            return
        if persona.rol == ADMINISTRADOR:
            espacio = await self._directorio.espacio(persona)
            if espacio.borrador is not None:
                await self._directorio.pedir_proposito(persona, escrito)
                botones = (Boton("✅ Sí", "prop_si"), Boton("✏️ Otro", "prop_otro"))
                buscar = (Boton("🔎 No, era una búsqueda", "prop_buscar"),)
                pregunta = f"¿Guardo «{escrito}» como propósito del espacio?"
                await self._decir(mensaje, pregunta, (botones, buscar))
                return
        if self._conexion and await self._conexion.pedir(persona, mensaje, escrito):
            return
        if self._informes and await self._informes.pedir(persona, mensaje, escrito):
            return
        await self._archivos.buscar(persona, mensaje, escrito)

    async def _toque_de_un_modo(
        self, persona: Persona, mensaje: Mensaje, accion: str, resto: str
    ) -> bool:
        """Guardar cierra su modo si toca; las preguntas atienden sus botones."""
        if not await self._con_pin_en_toque(persona, mensaje, accion):
            return True  # pide el PIN y lo tocado se descarta
        if self._guardado and await self._guardado.toque(persona, mensaje, accion, resto):
            return True
        if accion in ("aj", "sel"):
            await (
                self._marca(persona, mensaje, resto)
                if accion == "sel"
                else self._ajustes(persona, mensaje)
            )
            return True
        if await self._paquete.toque(persona, mensaje, accion, resto):
            return True
        if self._depuracion and await self._depuracion.toque(persona, mensaje, accion, resto):
            return True
        if self._informes and await self._informes.toque(persona, mensaje, accion, resto):
            return True
        if self._conexion and await self._conexion.toque(persona, mensaje, accion, resto):
            return True
        if self._papelera and await self._papelera.toque(persona, mensaje, accion, resto):
            return True
        if self._temas and await self._temas.toque(persona, mensaje, accion, resto):
            return True
        if self._mover and await self._mover.toque(persona, mensaje, accion, resto):
            return True
        if self._sugerencias and await self._sugerencias.toque(persona, mensaje, accion, resto):
            return True
        return bool(
            self._preguntas and await self._preguntas.toque(persona, mensaje, accion, resto)
        )

    async def toque(self, persona: Persona, mensaje: Mensaje) -> None:
        accion, _, resto = mensaje.dato.partition(":")
        if await self._toque_de_un_modo(persona, mensaje, accion, resto):
            return
        if accion in BOTONES_ADMIN and persona.rol != ADMINISTRADOR:
            await self._decir(mensaje, SOLO_ADMINISTRACION)
        elif accion in ("arc", "arch", "pag"):
            await self._archivos.toque(persona, mensaje, accion, resto)
        elif accion in ("ver", "orig"):  # la ficha primero; el original, al pedirlo
            await (self._ficha if accion == "ver" else self._entregar)(persona, mensaje, resto)
        elif accion == "intro":
            if self._espacios and persona.rol == ADMINISTRADOR:
                await self._espacios.introduccion(persona, mensaje, resto)
        elif accion == "pin":
            await self._tecla(persona, mensaje, resto)
        elif accion == "pinm" and self._pin:
            await self._pin.menu(persona, mensaje, resto)
        elif accion == "limpiar":
            await self._confirmar_limpieza(mensaje)
        elif accion == "limpiar_si":
            await self._limpiar(persona, mensaje)
        elif accion == "ctl":
            if self._control:
                await self._control.toque(persona, mensaje, resto)
        elif accion == "esp" and self._espacios:
            await self._espacios.toque(persona, mensaje, resto)
        elif accion in BOTONES_ADMIN:
            await self._toque_de_admin(persona, mensaje, accion, resto)

    async def _tecla(self, persona: Persona, mensaje: Mensaje, tecla: str) -> None:
        """El mismo teclado sirve para el PIN y para el código de Control."""
        if self._pin and await self._pin.tecla(persona, mensaje, tecla):
            return
        if self._control:
            await self._control.tecla(persona, mensaje, tecla)

    async def _toque_de_admin(
        self, persona: Persona, mensaje: Mensaje, accion: str, resto: str
    ) -> None:
        if accion == "per":
            await self._personas(persona, mensaje)
        elif accion == "inv" and self._espacios:
            await self._espacios.toque(persona, mensaje, "inv")
        elif accion == "quitar":
            botones = (Boton("Sí, quitar", f"quitar_si:{resto}"), Boton("No", "per"))
            await self._decir(mensaje, "¿Seguro que quieres quitar a esta persona?", (botones,))
        elif accion == "quitar_si":
            await self._quitar(persona, mensaje, resto)
        elif accion == "sens":
            await self._sensible(persona, mensaje, resto == "1")
        elif accion in ("copias", "copias_si"):
            await self._elegir_copias(persona, mensaje, resto, accion == "copias_si")
        else:
            await self._proposito(persona, mensaje, accion)

    async def _proposito(self, persona: Persona, mensaje: Mensaje, accion: str) -> None:
        if accion in ("prop", "prop_otro"):
            await self._pedir_proposito(persona, mensaje)
        elif accion == "prop_buscar":
            escrito = (await self._directorio.espacio(persona)).borrador
            await self._directorio.pedir_proposito(persona, None)
            if escrito:
                await self._archivos.buscar(persona, mensaje, escrito)
        elif accion == "prop_luego":
            await self._directorio.pedir_proposito(persona, None)
            await self._decir(mensaje, "Está bien. Lo puedes escribir luego en ⚙️ Ajustes.")
        elif await self._directorio.confirmar_proposito(persona):
            await self._decir(mensaje, "✅ Propósito guardado.", menu=menu_de(persona))

    async def _buscar(self, persona: Persona, identificador: str) -> Guardado | None:
        try:
            buscado = UUID(hex=identificador)
        except ValueError:
            return None
        # Solo lo de su espacio: un identificador ajeno no existe para esta persona.
        for guardado in await self._catalogo.listar(persona):
            if guardado.archivo_id == buscado:
                return guardado
        return None

    async def _ficha(self, persona: Persona, mensaje: Mensaje, identificador: str) -> None:
        guardado = await self._buscar(persona, identificador)
        if guardado is None:
            return
        await self._archivos.ficha(persona, mensaje, guardado)
        await self._ligar(persona, mensaje, guardado, mensaje.id)

    async def _entregar(self, persona: Persona, mensaje: Mensaje, identificador: str) -> None:
        guardado = await self._buscar(persona, identificador)
        if guardado is None:
            return
        detalle = await self._catalogo.detalle(persona, guardado.archivo_id)
        if guardado.depurado:
            await self._depurado(persona, mensaje, guardado, detalle.texto if detalle else "")
            return
        es_nota = guardado.tipo == "nota"
        if detalle and (detalle.descartado or (es_nota and detalle.texto)):
            await self._entregar_texto(persona, mensaje, guardado, detalle.texto)
            return
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "original"
            try:
                await self._almacen.recuperar(persona.espacio_id, guardado.archivo_id, destino)
            except NoRecuperable:
                registro.warning("no_recuperable", exc_info=True)
                await self._decir(mensaje, "⚠️ No pude recuperarlo ahora. Intenta más tarde.")
                return
            if es_nota:  # sin análisis (espacio sensible o aún pendiente)
                texto = destino.read_text(encoding="utf-8")
                await self._entregar_texto(persona, mensaje, guardado, texto)
                return
            pie = f"📅 {fecha_corta(guardado.fecha)} · enviado por {guardado.quien}"
            if guardado.titulo:
                pie = f"{guardado.titulo}\n{pie}"
            if guardado.anterior:
                pie = f"⏳ Versión anterior: hay una más nueva.\n{pie}"
            if detalle and detalle.dicho:
                pie += f"\n\n🗣 {detalle.dicho[:300]}"
            if detalle and detalle.resumen:
                pie += f"\n\n{detalle.resumen[:600]}"
            botones: Filas = ()
            if self._archivos:
                botones = await self._archivos.relacionado.botones(persona, guardado.archivo_id)
            enviado = await self._canal.enviar_archivo(
                mensaje.conversacion, destino, guardado.nombre, pie, botones
            )
            await self._ligar(persona, mensaje, guardado, enviado)

    async def _depurado(
        self, persona: Persona, mensaje: Mensaje, guardado: Guardado, texto: str
    ) -> None:
        aviso = "🗑 El original se depuró para liberar espacio; se conserva su organización."
        await self._decir(mensaje, f"{aviso}\n📄 {esc(guardado.visible)}")
        if texto:
            await self._entregar_texto(persona, mensaje, guardado, texto)

    async def _ligar(
        self, persona: Persona, mensaje: Mensaje, guardado: Guardado, enviado: str
    ) -> None:
        if self._correcciones:
            await self._correcciones.ligar(
                persona, mensaje.conversacion, enviado, guardado.archivo_id
            )

    async def _entregar_texto(
        self, persona: Persona, mensaje: Mensaje, guardado: Guardado, texto: str
    ) -> None:
        """Una nota, o la transcripción de un audio ya borrado (AC-12)."""
        encabezado = f"📝 {guardado.visible} · {fecha_corta(guardado.fecha)}"
        if len(texto) <= TEXTO_EN_UN_MENSAJE:
            entero = f"{esc(encabezado)}\n\n{esc(texto)}"
            enviado = await self._canal.enviar(mensaje.conversacion, entero)
            await self._ligar(persona, mensaje, guardado, enviado)
            return
        nombre = f"{guardado.nombre.rsplit('.', 1)[0]}.txt"
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "transcripcion"
            destino.write_bytes(texto.encode())
            await self._canal.enviar_archivo(mensaje.conversacion, destino, nombre, encabezado)

    async def _estado(self, persona: Persona, mensaje: Mensaje) -> None:
        archivos = len(await self._catalogo.listar(persona))
        pendientes = await self._catalogo.pendientes(persona)
        lineas = [negrita("📊 Estado"), f"📁 {archivos} archivos · ⏳ {pendientes} pendientes"]
        actual = await self._espacios.actual(persona) if self._espacios else None
        if actual is not None:
            lineas.append(f"💾 {gb(actual.ocupado_bytes)} de {gb(actual.tamano_bytes)}")
            lineas.append(barra(actual.ocupado_bytes, actual.tamano_bytes))
            copias = (await self._directorio.espacio(persona)).copias or self._copias
            if copias == 2:
                lineas.append(
                    f"Con doble copia caben unos {gb(actual.tamano_bytes // 2)} de archivos."
                )
        if persona.sistema and self._presupuesto:
            lineas.append(f"🤖 IA este mes: {await self._presupuesto.resumen()}")
        if persona.sistema:  # las nubes son de todo el sistema, no del espacio de quien pregunta
            usado = await self._repositorio.usado()
            lineas.append("")
            for cuenta in self._cuentas:
                nombre = cuenta.nombre.removeprefix("rag-").capitalize()
                ocupado = usado.get(cuenta.nombre, 0)
                tope = "en copias" if cuenta.solo_respaldo else f"de {gb(cuenta.capacidad)}"
                lineas.append(f"☁️ {nombre}: {gb(ocupado)} {tope}")
        await self._decir(mensaje, "\n".join(lineas))

    async def _personas(self, persona: Persona, mensaje: Mensaje) -> None:
        lineas, filas = [negrita("👥 Personas")], []
        for m in await self._directorio.miembros(persona):
            if m.rol == ADMINISTRADOR:
                lineas.append(f"• {esc(m.nombre)} · administración")
                continue
            actividad = (
                f"último envío {fecha_corta(m.ultima_actividad)}"
                if m.ultima_actividad
                else "sin envíos"
            )
            lineas.append(f"• {esc(m.nombre)} ({m.id_en_canal}) · {actividad}")
            filas.append((Boton(f"Quitar a {m.nombre[:30]}", f"quitar:{m.id_en_canal}"),))
        filas.append((Boton("➕ Invitar", "inv"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _quitar(self, persona: Persona, mensaje: Mensaje, remitente: str) -> None:
        if await self._directorio.revocar(persona, mensaje.canal, remitente):
            await self._decir(mensaje, "Listo: ya no atiendo a esa persona. Lo que envió se queda.")
        else:
            await self._decir(mensaje, "No encontré a esa persona. Mira la lista en 👥 Personas.")

    async def _ajustes(self, persona: Persona, mensaje: Mensaje) -> None:
        """Una sola pantalla para el espacio activo; lo que se ve depende de quién sea."""
        espacio = await self._directorio.espacio(persona)
        copias = "Doble" if (espacio.copias or self._copias) == 2 else "Simple"
        suyo = await self._espacios.actual(persona) if self._espacios else None
        lineas = [negrita(f"⚙️ {suyo.nombre}" if suyo else "⚙️ Este espacio")]
        lineas.append(f"Propósito: {esc(espacio.proposito or 'sin escribir')}")
        lineas.append(f"Espacio sensible: {'sí' if espacio.sensible else 'no'}")
        lineas.append(f"Copias: {copias}")
        filas: list[tuple[Boton, ...]] = []
        if persona.rol == ADMINISTRADOR:
            marca = (
                Boton("🔓 Quitar marca sensible", "sens:0")
                if espacio.sensible
                else Boton("🔒 Marcar como sensible", "sens:1")
            )
            nombre = [Boton("✏️ Nombre", "esp:renombrar")] if self._espacios else []
            filas.append((*nombre, Boton("✏️ Propósito", "prop")))
            filas.append((marca, Boton("💾 Copias", "copias")))
        if self._espacios:
            filas += await self._espacios.acciones(persona)
            filas.append((Boton("⬅️ Espacios", "esp:ver"),))
        await self._decir(mensaje, "\n".join(lineas), tuple(filas))

    async def _marca(self, persona: Persona, mensaje: Mensaje, resto: str) -> None:
        """Marcar sensible puede cualquiera del espacio; quitar la marca, quien lo creó."""
        hexa, _, valor = resto.partition(":")
        guardado = await self._buscar(persona, hexa)
        if guardado is None:
            return
        if valor != "1" and persona.rol != ADMINISTRADOR:
            await self._decir(mensaje, SOLO_ADMINISTRACION)
            return
        if not await self._catalogo.marcar_sensible(persona, guardado.archivo_id, valor == "1"):
            await self._decir(mensaje, "Todavía lo estoy organizando. Prueba en unos minutos.")
            return
        await self._ficha(persona, mensaje, hexa)

    async def _confirmar_limpieza(self, mensaje: Mensaje) -> None:
        botones = (Boton("Sí, limpiar", "limpiar_si"), Boton("No", "nada"))
        await self._decir(
            mensaje,
            "🧹 Borro los mensajes recientes de este chat. Telegram solo deja borrar los de "
            "las últimas 48 horas. No toca tus archivos. ¿Limpio?",
            (botones,),
        )

    async def _limpiar(self, persona: Persona, mensaje: Mensaje) -> None:
        """Telegram numera los mensajes en orden: se borran hacia atrás desde el del botón."""
        ultimo = int(mensaje.id) if mensaje.id.isdecimal() else 0
        primero = max(1, ultimo - LOTE_DE_BORRADO * LOTES_DE_BORRADO + 1)
        for tope in range(ultimo, primero - 1, -LOTE_DE_BORRADO):
            ids = range(tope, max(primero, tope - LOTE_DE_BORRADO + 1) - 1, -1)
            try:
                await self._canal.borrar_varios(mensaje.conversacion, list(ids))
            except ErrorDeCanal:
                registro.info("limpieza_parcial", exc_info=True)
        await self._canal.enviar(mensaje.conversacion, "✨ Chat limpio.", menu=menu_de(persona))

    async def _sensible(self, persona: Persona, mensaje: Mensaje, sensible: bool) -> None:
        await self._directorio.marcar_sensible(persona, sensible)
        await self._decir(mensaje, f"Espacio marcado como {'' if sensible else 'no '}sensible.")

    async def _permite_doble(self, persona: Persona) -> bool:
        return await self._espacios.permite_doble(persona) if self._espacios else True

    async def _cambiar_copias(
        self, persona: Persona, mensaje: Mensaje, nuevas: int, confirmado: bool
    ) -> bool:
        """Lo que ya está guardado también cambia: avisa antes y, si cabe, lo encola (RQF-61)."""
        actual = (await self._directorio.espacio(persona)).copias or self._copias
        pendientes = await self._directorio.archivos_por_ajustar(persona, nuevas)
        if nuevas != actual and pendientes and not confirmado:
            cuantos = f"{pendientes} archivo{'' if pendientes == 1 else 's'}"
            if nuevas == 2:
                texto = (
                    f"Para dejar {cuantos} con doble copia, cada uno ocupará el doble de espacio. "
                    "Se copian en segundo plano."
                )
            else:
                texto = (
                    f"Para dejar {cuantos} con una sola copia se borra la copia sobrante. "
                    "Si esa nube falla o se cierra la cuenta, puedes perder el archivo."
                )
            botones = (Boton("Sí, cambiar", f"copias_si:{nuevas}"), Boton("No", "copias"))
            await self._decir(mensaje, f"{texto}\n\n¿Cambiar?", (botones,))
            return False
        try:
            await self._directorio.elegir_copias(persona, nuevas)
        except LimiteExcedido:
            await self._decir(
                mensaje,
                "El doble no cabe en el tamaño de este espacio. "
                "Pídele a la administración más espacio, o libera archivos.",
            )
            return False
        if pendientes and self._despertar is not None:
            self._despertar()  # que la reposición o el retiro empiece ya
        return True

    async def _elegir_copias(
        self, persona: Persona, mensaje: Mensaje, eleccion: str, confirmado: bool = False
    ) -> None:
        permitida = await self._permite_doble(persona)
        if eleccion == "2" and not permitida:
            await self._decir(mensaje, "La administración no te permite guardar con doble copia.")
            return
        if eleccion in ("1", "2"):
            if not await self._cambiar_copias(persona, mensaje, int(eleccion), confirmado):
                return
        elif eleccion:
            return
        actual = (await self._directorio.espacio(persona)).copias or self._copias
        suyo = await self._espacios.actual(persona) if self._espacios else None
        # Lo que cabe es el tamaño de SU espacio, no la suma de las nubes de todo el sistema.
        nubes = sum(c.capacidad for c in self._cuentas if not (c.solo_respaldo or c.saliendo))
        total = suyo.tamano_bytes if suyo else nubes
        doble = total // 2
        simple_marca, doble_marca = ("●", "○") if actual == 1 else ("○", "●")
        texto = (
            "💾 Cómo guardar los archivos\n\n"
            f"{simple_marca} Simple: una copia. Más espacio (unos {gb(total)}).\n"
            f"{doble_marca} Doble: dos nubes distintas. Más seguro (unos {gb(doble)}).\n\n"
            "El cambio se aplica también a lo que ya guardaste, poco a poco."
        )
        if len({c.proveedor for c in self._cuentas if not c.saliendo}) < 2:
            texto += "\n\nAhora solo hay una nube: la segunda copia empieza cuando conectes otra."
        botones = (Boton("Simple", "copias:1"), Boton("Doble", "copias:2"))
        await self._decir(
            mensaje, texto, (botones[:2] if permitida else botones[:1], (Boton("⬅️ Ajustes", "aj"),))
        )
