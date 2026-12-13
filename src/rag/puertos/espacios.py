"""Los espacios de una persona: crearlos, repartirles nube y elegir en cuál trabaja (AMP-002 §3)."""

from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from rag.dominio.espacios import Reparto
from rag.dominio.persona import Cupo, Persona, Resumen


class LimiteExcedido(Exception):  # noqa: N818 - es una regla de negocio, no un fallo
    """`motivo`: espacios, minimo, asignacion, ocupado, dueno o personas."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


class Espacios(Protocol):
    async def listar(self, persona: Persona) -> list[Resumen]: ...

    async def cupo(self, persona: Persona) -> Cupo: ...

    async def crear(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        """Levanta `LimiteExcedido` si no cabe en la asignación o ya tiene el máximo."""
        ...

    async def vista_previa(self, persona: Persona, tamano_bytes: int) -> Reparto | None:
        """Cómo quedaría la nube al crear un espacio de ese tamaño; no cambia nada."""
        ...

    async def crear_con_reparto(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        """Encoge lo que haga falta y crea, todo junto; `LimiteExcedido` si no se puede."""
        ...

    async def por_confirmar(self, persona: Persona) -> tuple[str, int] | None:
        """Nombre y tamaño del espacio que espera confirmación."""
        ...

    async def pedir_visto_bueno(self, persona: Persona, nombre: str, tamano_bytes: int) -> None: ...

    async def redimensionar(self, persona: Persona, tamano_bytes: int) -> None:
        """Solo el dueño; nunca bajo lo ocupado ni sobre la asignación."""
        ...

    async def activar(self, persona: Persona, espacio_id: UUID) -> Persona | None:
        """None si la persona no es miembro de ese espacio."""
        ...

    async def pedir_nombre(self, persona: Persona, tamano_bytes: int | None) -> None:
        """Deja anotado que lo próximo que escriba es el nombre de un espacio de ese tamaño."""
        ...

    async def pendiente(self, persona: Persona) -> int | None: ...

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None:
        """Solo el dueño, y solo si caben más personas (`LimiteExcedido("personas")`)."""
        ...

    async def renombrar(self, persona: Persona, nombre: str) -> None:
        """Solo el dueño del espacio activo; los demás no cambian nada."""
        ...

    async def introduccion_vista(self, usuario_id: UUID) -> bool: ...

    async def marcar_introduccion(self, usuario_id: UUID) -> None: ...

    async def pedir_renombre(self, persona: Persona, esperando: bool) -> None: ...

    async def esperando_renombre(self, persona: Persona) -> bool: ...

    async def pedir_primer_nombre(self, persona: Persona, esperando: bool) -> None: ...

    async def esperando_primer_nombre(self, persona: Persona) -> bool: ...

    async def dueno_de(self, espacio_id: UUID) -> tuple[str, str] | None:
        """Canal e identificador del dueño, para avisarle; None si no se sabe."""
        ...

    async def canjear(self, usuario_id: UUID, huella: str, ahora: datetime) -> UUID | None:
        """El espacio al que entró, o None si no sirve: solo entra un usuario activo."""
        ...

    async def salir(self, persona: Persona) -> bool:
        """Falso para el dueño o si ya no es miembro; lo que subió se queda."""
        ...

    async def guardar_hasta(self, persona: Persona, hasta: datetime | None) -> None:
        """Abre el modo «Guardar» en su espacio actual, o con None lo cierra."""
        ...

    async def guardando_hasta(self, persona: Persona) -> datetime | None:
        """Hasta cuándo está abierto en el espacio actual; None si no lo está."""
        ...

    async def pedir_confirmacion(
        self, persona: Persona, accion: Literal["borrar", "vaciar"] | None
    ) -> None:
        """Deja anotado que lo próximo que escriba es el nombre que confirma esa acción."""
        ...

    async def confirmacion(
        self, persona: Persona
    ) -> tuple[Literal["borrar", "vaciar"], UUID] | None:
        """La acción que espera su nombre y el espacio al que se pidió."""
        ...

    async def borrar(self, persona: Persona, escrito: str, ahora: datetime) -> None:
        """Manda el espacio activo a la papelera; `LimiteExcedido` con dueno, unico o nombre."""
        ...

    async def recuperar(self, persona: Persona, espacio_id: UUID, ahora: datetime) -> bool:
        """Falso si no es suyo, no está en la papelera o ya venció; `LimiteExcedido("espacios")`."""
        ...

    async def papelera(self, persona: Persona) -> list[Resumen]: ...

    async def vaciar(self, persona: Persona, escrito: str) -> None:
        """Marca el espacio activo para vaciarlo; `LimiteExcedido` con dueno o nombre."""
        ...
