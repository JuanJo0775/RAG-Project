"""Conectar un chat de IA desde el bot, o llevarle las fuentes en un archivo (RQF-37)."""

import re
import tempfile
from pathlib import Path

from rag.aplicacion.acceso_externo import AccesoExterno
from rag.aplicacion.lectura_externa import Lectura
from rag.aplicacion.respuesta import responder
from rag.dominio.formato import codigo, negrita
from rag.dominio.informe import pide_plantilla
from rag.dominio.mensaje import Boton, Filas, Mensaje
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
_VOLVER = Boton("⬅️ Espacios", "esp:ver")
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
        if resto == "crear":
            await self._crear(persona, mensaje)
        elif resto == "ok":
            texto = "🔌 Clave creada. Si la pierdes, crea otra: la anterior deja de valer."
            await responder(self._canal, mensaje, texto, ((_VOLVER,),))
        elif resto == "quitar":
            quitada = await self._acceso.revocar(persona)
            texto = (
                "⛔ Acceso quitado: ningún chat puede leer este espacio."
                if quitada
                else "No había ningún acceso."
            )
            await responder(self._canal, mensaje, texto, ((_VOLVER,),))
        else:
            await self._estado(persona, mensaje)
        return True

    async def _estado(self, persona: Persona, mensaje: Mensaje) -> None:
        titulo = negrita("🔌 Conectar una IA")
        if self._url is None:
            texto = f"{titulo}\nEsta instalación no tiene dirección pública todavía."
            await responder(self._canal, mensaje, texto, ((_VOLVER,),))
            return
        desde = await self._acceso.clave_desde(persona)
        botones: Filas
        if desde is None:
            texto = (
                f"{titulo}\nTu chat de IA (Claude, ChatGPT u otro) podrá buscar y leer lo de "
                "este espacio. Si le pides un cambio solo lo propone: se hace cuando tú tocas Sí.\n"
                "Lo sensible no se comparte. Lo que lea pasa "
                "a la empresa de ese chat."
            )
            botones = ((Boton("🔑 Crear clave", "ia:crear"),), (_VOLVER,))
        else:
            texto = (
                f"{titulo}\nHay una clave activa desde el {desde:%d/%m/%Y} para este espacio."
                f"\nDirección: {codigo(f'{self._url}/mcp')}"
            )
            botones = (
                (Boton("🔁 Clave nueva", "ia:crear"), Boton("⛔ Quitar acceso", "ia:quitar")),
                (_VOLVER,),
            )
        await responder(self._canal, mensaje, texto, botones)

    async def _crear(self, persona: Persona, mensaje: Mensaje) -> None:
        clave = await self._acceso.crear_clave(persona) if self._url else None
        if clave is None:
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
