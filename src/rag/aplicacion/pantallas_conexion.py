"""Conectar un chat de IA desde el bot, o llevarle las fuentes en un archivo (RQF-37)."""

import hashlib
import re
import tempfile
from pathlib import Path
from uuid import UUID

from rag.aplicacion.acceso_externo import MAXIMO_DE_CLAVES, AccesoExterno
from rag.aplicacion.lectura_externa import Lectura
from rag.aplicacion.respuesta import responder
from rag.dominio.formato import codigo, esc, negrita
from rag.dominio.informe import pide_plantilla
from rag.dominio.mensaje import Boton, Mensaje
from rag.dominio.persona import Persona
from rag.puertos.canal import Canal

_PARA_UNA_IA = re.compile(r"\bpara\s+(?:mi|una|otra|la)\s+(?:ia|chat)\b\s*:?", re.IGNORECASE)
# Lo que envuelve el tema: «dame el informe de …», «las fuentes sobre …», «lo de …».
_ENVOLTORIO = re.compile(
    r"^(?:(?:hazme|haz|dame|arma(?:me)?|prepara(?:me)?|quiero|necesito|env[ií]ame|p[aá]same)\s+)?"
    r"(?:(?:el|un)\s+)?(?:(?:informe|reporte|resumen|fuentes|material|lo|todo)\b\s*)?"
    r"(?:(?:de|del|sobre|acerca de)\b\s*)?",
    re.IGNORECASE,
)
_VOLVER = Boton("⬅️ Ajustes", "aj")
_SENSIBLE = "Este espacio está marcado como sensible: nada de él sale hacia una IA."

_COMO = (
    "\n\n"
    + negrita("Claude, Perplexity, Mistral")
    + "\nAñade un conector personalizado con esa dirección y elige «API key» → "
    "«Authorization: Bearer» (o «OAuth» y pega la clave cuando se te pida).\n"
    + negrita("ChatGPT y Gemini")
    + "\nAñade la dirección como app o servidor MCP con «OAuth»; en la página que se abre, "
    "pega la clave.\n"
    + negrita("opencode, Kimi Code, Cursor y otros")
    + "\nServidor MCP remoto con la cabecera Authorization: Bearer y la clave.\n"
    + negrita("Chats sin conectores (Kimi, DeepSeek, Qwen…)")
    + "\nEscríbeme «el informe de julio para mi IA» y sube el archivo que te envío."
)


def marca_de(nombre: str) -> str:
    """El nombre de un chat no cabe siempre en los datos de un botón."""
    return hashlib.sha256(nombre.encode()).hexdigest()[:12]


def tema_para_ia(escrito: str) -> str | None:
    """De qué son las fuentes pedidas para una IA; None si no se pide eso."""
    if not _PARA_UNA_IA.search(escrito):
        return None
    consulta = " ".join(_PARA_UNA_IA.sub(" ", escrito).split()).strip(" .,:;")
    return _ENVOLTORIO.sub("", consulta).strip(" .,:;")


class PantallasDeConexion:
    def __init__(
        self, acceso: AccesoExterno, lectura: Lectura, canal: Canal, url_publica: str | None
    ) -> None:
        self._acceso = acceso
        self._lectura = lectura
        self._canal = canal
        self._url = url_publica

    async def pedir(self, persona: Persona, mensaje: Mensaje, escrito: str) -> bool:
        """«… para mi IA»: las fuentes en un archivo. Falso si no es eso."""
        formato, sin_formato = pide_plantilla(escrito)
        tema = tema_para_ia(sin_formato)
        if tema is None:
            return False
        if not await self._acceso.puede_compartir(persona):
            await responder(self._canal, mensaje, _SENSIBLE)
            return True
        texto, cuantas = await self._lectura.documento(persona, tema, formato or "")
        if not cuantas:
            await responder(self._canal, mensaje, "No encontré nada que se pueda llevar con eso.")
            return True
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "fuentes.md"
            destino.write_text(texto, encoding="utf-8")
            pie = (
                f"🧠 {cuantas} fuente{'' if cuantas == 1 else 's'}. Súbelo a tu chat de IA y "
                "pídele lo que necesites: lleva las reglas para citar."
            )
            await self._canal.enviar_archivo(
                mensaje.conversacion, destino, "fuentes-para-ia.md", pie
            )
        return True

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion != "ia":
            return False
        que, _, hexa = resto.partition(":")
        if que == "crear":
            await self._crear(persona, mensaje)
        elif que == "ok":
            texto = "🔌 Clave creada. Si la pierdes, renuévala desde aquí."
            await responder(self._canal, mensaje, texto, ((_VOLVER,),))
        elif que == "quitar":  # un botón de un mensaje viejo: quita todas
            quitada = await self._acceso.revocar(persona)
            texto = (
                "⛔ Acceso quitado: ningún chat puede leer este espacio."
                if quitada
                else "No había ningún acceso."
            )
            await responder(self._canal, mensaje, texto, ((_VOLVER,),))
        elif que in ("ren", "qui", "rensi", "quisi"):
            await self._cambiar(persona, mensaje, que, hexa)
        elif que in ("des", "dessi"):
            await self._desconectar(persona, mensaje, que, hexa)
        else:
            await self._estado(persona, mensaje)
        return True

    async def _cambiar(self, persona: Persona, mensaje: Mensaje, que: str, hexa: str) -> None:
        """Renovar o quitar una clave, avisando antes de qué pierde el acceso."""
        clave = next((c for c in await self._acceso.claves(persona) if c.id.hex == hexa), None)
        if clave is None:
            await self._estado(persona, mensaje)
        elif que == "rensi":
            await self._crear(persona, mensaje, clave.id)
        elif que == "quisi":
            await self._acceso.revocar(persona, clave.id)
            await self._estado(persona, mensaje)
        else:
            verbo = "renovar" if que == "ren" else "quitar"
            quienes = f" ({esc(', '.join(clave.ias))})" if clave.ias else ""
            texto = (
                f"Al {verbo} la Clave {clave.numero}, lo que la use{quienes} pierde el acceso"
                f"{' hasta que le pongas la nueva' if que == 'ren' else ''}. ¿Seguro?"
            )
            botones = ((Boton(f"Sí, {verbo}", f"ia:{que}si:{hexa}"), Boton("✖ No", "ia:ver")),)
            await responder(self._canal, mensaje, texto, botones)

    async def _desconectar(self, persona: Persona, mensaje: Mensaje, que: str, marca: str) -> None:
        claves = await self._acceso.claves(persona)
        nombre = next((ia for c in claves for ia in c.ias if marca_de(ia) == marca), None)
        if nombre is None or que == "dessi":
            if nombre is not None:
                await self._acceso.desconectar(persona, nombre)
            await self._estado(persona, mensaje)
            return
        texto = (
            f"Al desconectar {esc(nombre)} deja de leer este espacio. Las claves siguen: si ahí "
            "conservan una, pueden volver a conectarlo; para impedirlo, renuévala. Los enlaces "
            "de descarga que ya pidió siguen sirviendo hasta 30 minutos. ¿Seguro?"
        )
        botones = ((Boton("Sí, desconectar", f"ia:dessi:{marca}"), Boton("✖ No", "ia:ver")),)
        await responder(self._canal, mensaje, texto, botones)

    async def _estado(self, persona: Persona, mensaje: Mensaje) -> None:
        titulo = negrita("🔌 Conectar una IA")
        if self._url is None:
            texto = f"{titulo}\nEsta instalación no tiene dirección pública todavía."
            await responder(self._canal, mensaje, texto, ((_VOLVER,),))
            return
        claves = await self._acceso.claves(persona)
        botones: list[tuple[Boton, ...]] = []
        if not claves:
            texto = (
                f"{titulo}\nTu chat de IA (Claude, ChatGPT u otro) podrá buscar y leer lo de "
                "este espacio. Si le pides un cambio solo lo propone: se hace cuando tú tocas Sí.\n"
                "Lo sensible no se comparte. Lo que lea pasa a la empresa de ese chat."
            )
            botones.append((Boton("🔑 Crear clave", "ia:crear"),))
        else:
            lineas = []
            for clave in claves:
                usada = f" · conectada: {esc(', '.join(clave.ias))}" if clave.ias else ""
                lineas.append(f"• Clave {clave.numero} · desde {clave.creada:%d/%m/%Y}{usada}")
                hexa = clave.id.hex
                botones.append(
                    (
                        Boton(f"🔁 Renovar {clave.numero}", f"ia:ren:{hexa}"),
                        Boton(f"⛔ Quitar {clave.numero}", f"ia:qui:{hexa}"),
                    )
                )
            chats = sorted({ia for c in claves for ia in c.ias})
            if chats:
                lineas.append(f"Chats conectados: {esc(', '.join(chats))}")
                botones.extend(
                    (Boton(f"⛔ Desconectar {ia[:30]}", f"ia:des:{marca_de(ia)}"),) for ia in chats
                )
            texto = (
                f"{titulo}\n" + "\n".join(lineas) + "\nUna misma clave sirve en varias IA. Si "
                "la renuevas o la quitas, las que la usen pierden el acceso. Las que entran "
                "con la clave directa no salen en la lista: se cortan renovándola."
                f"\nDirección: {codigo(f'{self._url}/mcp')}"
            )
            if len(claves) < MAXIMO_DE_CLAVES:
                botones.append((Boton("➕ Otra clave", "ia:crear"),))
        botones.append((_VOLVER,))
        await responder(self._canal, mensaje, texto, tuple(botones))

    async def _crear(self, persona: Persona, mensaje: Mensaje, renovar: UUID | None = None) -> None:
        clave = await self._acceso.crear_clave(persona, renovar) if self._url else None
        if clave is None:
            if await self._acceso.puede_compartir(persona):
                await self._estado(persona, mensaje)  # ya hay demasiadas, o no hay dirección
            else:
                await responder(self._canal, mensaje, _SENSIBLE, ((_VOLVER,),))
            return
        texto = (
            f"{negrita('🔑 Tu clave')} (no la compartas)\n{codigo(clave)}\n\n"
            f"Dirección:\n{codigo(f'{self._url}/mcp')}{_COMO}"
        )
        await responder(
            self._canal,
            mensaje,
            texto,
            ((Boton("✅ Ya la copié (quitarla del chat)", "ia:ok"),),),
        )
