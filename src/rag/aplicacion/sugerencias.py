"""Un chat de IA propone un cambio y la persona lo confirma en el bot (ADR-045).

El chat lee contenido de terceros: nada de lo que pida se hace sin que la persona lo vea y lo toque.
"""

from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import date, timedelta
from uuid import UUID

from rag.aplicacion.lectura_externa import Lectura, NoEncontrado
from rag.aplicacion.respuesta import responder
from rag.dominio.correccion import Correccion
from rag.dominio.formato import esc
from rag.dominio.mensaje import Boton, Filas, Mensaje
from rag.dominio.organizacion import LARGO_DEL_TITULO, Resolucion, clave, resolver
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.canal import Canal
from rag.puertos.catalogo import Catalogo
from rag.puertos.correccion import RepositorioDeCorrecciones
from rag.puertos.espacios import Espacios
from rag.puertos.papelera import DIAS_EN_LA_PAPELERA, PapeleraDeArchivos
from rag.puertos.reloj import Reloj
from rag.puertos.sugerencias import Sugerencia, Sugerencias
from rag.puertos.temas import Temas

CAMBIOS = ("titulo", "fecha", "borrar", "tema")
_YA_NO = "Esa propuesta ya no está: se contestó o venció."

Enviar = Callable[[str, str, Filas], Awaitable[str]]


def leer_fecha(valor: str) -> tuple[date, str]:
    """2026, 2026-07 o 2026-07-10, con su precisión; levanta ValueError si no es nada de eso."""
    partes = valor.split("-")
    precision = {1: "anio", 2: "mes", 3: "dia"}[len(partes)] if len(partes) <= 3 else ""
    if not precision or len(partes[0]) != 4:
        raise ValueError(valor)
    cuando = date.fromisoformat("-".join([*partes, *["01"] * (3 - len(partes))]))
    return cuando, precision


class Proponedor:
    def __init__(
        self, sugerencias: Sugerencias, lectura: Lectura, catalogo: Catalogo, enviar: Enviar
    ) -> None:
        self._sugerencias = sugerencias
        self._lectura = lectura
        self._catalogo = catalogo
        self._enviar = enviar

    async def proponer(self, persona: Persona, cambio: str, id_: str, valor: str) -> str:
        """Levanta NoEncontrado o ValueError; devuelve lo que se le dice al chat."""
        if cambio not in CAMBIOS:
            raise ValueError(cambio)
        valor = " ".join(valor.split())[:LARGO_DEL_TITULO]
        if cambio != "borrar" and not valor:
            raise ValueError("falta el valor")
        if cambio == "fecha":
            leer_fecha(valor)
        objetivo, de_que = await self._objetivo(persona, cambio, id_)
        chat = await self._sugerencias.conversacion(persona.usuario_id)
        nueva = await self._sugerencias.proponer(persona, cambio, objetivo, valor)
        if nueva is None or chat is None:
            return "No se pudo proponer: hay demasiadas propuestas sin contestar en el bot."
        si = f"sug:b:{nueva.hex}" if cambio == "borrar" else f"sug:si:{nueva.hex}"
        botones = ((Boton("✅ Sí", si), Boton("✖ No", f"sug:no:{nueva.hex}")),)
        texto = f"🤖 Tu chat de IA propone {_describir(cambio, de_que, valor)}. ¿Lo hago?"
        await self._enviar(chat, texto, botones)
        return (
            "Propuesta enviada a la persona. No ha cambiado nada: solo se hará si la confirma "
            "en el bot."
        )

    async def _objetivo(self, persona: Persona, cambio: str, id_: str) -> tuple[UUID, str]:
        if cambio == "tema":
            nombres = await self._catalogo.nombres_de_temas(persona)
            tema = next((t for t, n in nombres.items() if clave(n) == clave(id_)), None)
            if tema is None:
                raise NoEncontrado
            return tema, nombres[tema]
        fuente = await self._lectura.fuente(persona, id_)  # lo sensible no existe para el chat
        return fuente.archivo_id, fuente.titulo


def _describir(cambio: str, de_que: str, valor: str) -> str:
    if cambio == "borrar":
        return f"borrar «{esc(de_que)}» (queda {DIAS_EN_LA_PAPELERA} días en la papelera)"
    if cambio == "tema":
        return f"cambiar el nombre del tema «{esc(de_que)}» a «{esc(valor)}»"
    cual = "el título" if cambio == "titulo" else "la fecha"
    return f"cambiar {cual} de «{esc(de_que)}» a «{esc(valor)}»"


class PantallasDeSugerencias:
    def __init__(
        self,
        sugerencias: Sugerencias,
        correcciones: RepositorioDeCorrecciones,
        catalogo: Catalogo,
        espacios: Espacios,
        canal: Canal,
        reloj: Reloj,
        papelera: PapeleraDeArchivos | None,
        temas: Temas | None,
    ) -> None:
        self._sugerencias = sugerencias
        self._correcciones = correcciones
        self._catalogo = catalogo
        self._espacios = espacios
        self._canal = canal
        self._reloj = reloj
        self._papelera = papelera
        self._temas = temas

    async def toque(self, persona: Persona, mensaje: Mensaje, accion: str, resto: str) -> bool:
        if accion != "sug":
            return False
        respuesta, _, hexa = resto.partition(":")
        try:
            identificador = UUID(hex=hexa)
        except ValueError:
            return True
        sugerencia = await self._sugerencias.tomar(
            persona.usuario_id, identificador, respuesta != "no"
        )
        if sugerencia is None:
            texto = _YA_NO
        elif respuesta == "no":
            texto = "Está bien, no cambié nada."
        else:
            texto = await self._hacer(persona, sugerencia)
        await responder(self._canal, mensaje, texto)
        return True

    async def _hacer(self, persona: Persona, sugerencia: Sugerencia) -> str:
        suyo = next(
            (
                r
                for r in await self._espacios.listar(persona)
                if r.espacio_id == sugerencia.espacio_id and r.estado == "activo"
            ),
            None,
        )
        if suyo is None:
            return "Ya no tienes ese espacio."
        allí = replace(persona, espacio_id=suyo.espacio_id, rol=suyo.rol)
        if sugerencia.tipo == "borrar":
            return await self._borrar(allí, sugerencia.objetivo)
        if sugerencia.tipo == "tema":
            return await self._renombrar(allí, sugerencia)
        elemento = await self._catalogo.elemento(allí, sugerencia.objetivo)
        if elemento is None:
            return "Ese archivo ya no está."
        if sugerencia.tipo == "titulo":
            correccion = Correccion(titulo=sugerencia.valor)
        else:
            cuando, precision = leer_fecha(sugerencia.valor)
            correccion = Correccion(fecha=cuando, precision=precision)

        def sin_temas(catalogo: object) -> Resolucion:
            return resolver(catalogo, ())  # type: ignore[arg-type]

        origen = "propuesto por un chat de IA y confirmado"
        await self._correcciones.corregir(allí, [elemento], correccion, origen, sin_temas)
        return f"✅ Listo: «{esc(sugerencia.valor)}»."

    async def _borrar(self, persona: Persona, archivo_id: UUID) -> str:
        cuando = self._reloj.ahora() + timedelta(days=DIAS_EN_LA_PAPELERA)
        de_todos = persona.rol == ADMINISTRADOR
        if self._papelera and await self._papelera.borrar(persona, archivo_id, cuando, de_todos):
            return "🗑 Está en la papelera; se recupera en ⚙️ Ajustes → 🗂 Archivos borrados."
        return "No se pudo borrar: ya no está o no lo enviaste tú."

    async def _renombrar(self, persona: Persona, sugerencia: Sugerencia) -> str:
        if self._temas is None:
            return "Ahora no puedo renombrar temas."
        if await self._temas.mismo_nombre(persona, sugerencia.objetivo, sugerencia.valor):
            return "Ya hay un tema con ese nombre: si quieres unirlos, hazlo desde el tema."
        if not await self._temas.renombrar(persona, sugerencia.objetivo, sugerencia.valor):
            return "Ese tema ya no está."
        return f"✅ Ahora se llama «{esc(sugerencia.valor)}»."
