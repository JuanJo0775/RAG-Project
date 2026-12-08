"""Canal, directorio y bandeja en memoria para probar la recepción sin red ni base."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid7

from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import Miembro, Persona
from rag.puertos.canal import ErrorDeCanal


class RelojFalso:
    def __init__(self) -> None:
        self.hora = datetime(2026, 12, 8, 12, tzinfo=UTC)

    def ahora(self) -> datetime:
        return self.hora

    def avanzar(self, **cuanto: float) -> None:
        self.hora += timedelta(**cuanto)


class CanalFalso:
    def __init__(self) -> None:
        self.enviados: list[tuple[str, str]] = []
        self.archivos: dict[str, bytes] = {}
        self.caido = False

    async def enviar(self, conversacion: str, texto: str) -> None:
        if self.caido:
            raise ErrorDeCanal("sin canal")
        self.enviados.append((conversacion, texto))

    async def descargar(self, adjunto: Adjunto, destino: Path) -> None:
        if self.caido:
            raise ErrorDeCanal("sin canal")
        destino.write_bytes(self.archivos[adjunto.referencia])

    def textos(self, conversacion: str) -> list[str]:
        return [texto for destino, texto in self.enviados if destino == conversacion]


class DirectorioFalso:
    def __init__(self) -> None:
        self.personas: dict[str, Persona] = {}
        self.nombres: dict[str, str] = {}
        self.invitaciones: dict[str, tuple[UUID, datetime]] = {}
        self.fallos: dict[str, int] = {}
        self.bloqueos: dict[str, datetime] = {}
        self.desconocidos: list[str] = []
        self.sensibles: set[UUID] = set()

    async def persona(self, canal: str, remitente: str) -> Persona | None:
        return self.personas.get(remitente)

    async def crear_administrador(self, canal: str, remitente: str, nombre: str) -> Persona:
        persona = Persona(uuid7(), uuid7(), "administrador", None)
        self.nombres[remitente] = nombre
        return self.personas.setdefault(remitente, persona)

    async def guardar_proposito(self, persona: Persona, proposito: str) -> None:
        for remitente, otra in self.personas.items():
            if otra.espacio_id == persona.espacio_id:
                self.personas[remitente] = replace(otra, proposito=proposito)

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None:
        self.invitaciones[huella] = (persona.espacio_id, vence)

    async def canjear(
        self, canal: str, remitente: str, nombre: str, huella: str, ahora: datetime
    ) -> Persona | None:
        invitacion = self.invitaciones.get(huella)
        if invitacion is None or invitacion[1] <= ahora:
            return None
        del self.invitaciones[huella]
        self.nombres[remitente] = nombre
        self.personas[remitente] = Persona(uuid7(), invitacion[0], "miembro", "algo")
        return self.personas[remitente]

    async def bloqueado(self, canal: str, remitente: str, ahora: datetime) -> bool:
        return self.bloqueos.get(remitente, ahora) > ahora

    async def anotar_fallo(self, canal: str, remitente: str, ahora: datetime) -> None:
        self.fallos[remitente] = self.fallos.get(remitente, 0) + 1
        if self.fallos[remitente] >= 5:
            self.fallos[remitente] = 0
            self.bloqueos[remitente] = ahora + timedelta(hours=24)

    async def anotar_desconocido(self, canal: str, remitente: str, ahora: datetime) -> None:
        self.desconocidos.append(remitente)

    async def miembros(self, persona: Persona) -> list[Miembro]:
        return [
            Miembro(remitente, self.nombres.get(remitente, ""), otra.rol, None)
            for remitente, otra in self.personas.items()
            if otra.espacio_id == persona.espacio_id
        ]

    async def revocar(self, persona: Persona, canal: str, remitente: str) -> bool:
        otra = self.personas.get(remitente)
        if otra is None or otra.espacio_id != persona.espacio_id or otra.rol != "miembro":
            return False
        del self.personas[remitente]
        return True

    async def marcar_sensible(self, persona: Persona, sensible: bool) -> None:
        (self.sensibles.add if sensible else self.sensibles.discard)(persona.espacio_id)


class BandejaDeEntradaFalsa:
    def __init__(self) -> None:
        self.recibidos: dict[tuple[str, str], tuple[Mensaje, tuple[Adjunto, ...]]] = {}

    async def registrar(
        self, persona: Persona, mensaje: Mensaje, por_conservar: tuple[Adjunto, ...]
    ) -> bool:
        clave = (mensaje.conversacion, mensaje.id)
        if clave in self.recibidos:
            return False
        self.recibidos[clave] = (mensaje, por_conservar)
        return True
