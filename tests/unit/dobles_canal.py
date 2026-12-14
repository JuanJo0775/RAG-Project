"""Canal, directorio y bandeja en memoria para probar la recepción sin red ni base."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid7

from rag.dominio.archivo import Detalle, Guardado
from rag.dominio.busqueda import llano
from rag.dominio.consulta_de_datos import Afirmacion
from rag.dominio.correccion import Correccion
from rag.dominio.cuota import LIMITE_DEL_CANAL, Limites, decidir, fisico
from rag.dominio.espacios import (
    DIAS_DE_PAPELERA,
    Reparto,
    motivo_de_borrado,
    motivo_de_creacion,
    motivo_de_tamano,
    motivo_de_vaciado,
    plan_de_reparto,
)
from rag.dominio.mensaje import Adjunto, Filas, Mensaje, Menu
from rag.dominio.persona import Cupo, Espacio, Miembro, Persona, Resumen, transicion_valida
from rag.dominio.pin import Pin
from rag.puertos.administracion import Nube, ResumenEspacioAjeno, ResumenUsuario
from rag.puertos.bandeja import Admision
from rag.puertos.canal import ErrorDeCanal
from rag.puertos.espacios import LimiteExcedido
from rag.puertos.papelera import Vencido
from rag.puertos.segundo_paso import Factor
from rag.puertos.sesiones import CONTROL, MI_ESPACIO
from rag.puertos.sugerencias import Sugerencia


class RelojFalso:
    def __init__(self) -> None:
        self.hora = datetime(2026, 12, 8, 12, tzinfo=UTC)

    def ahora(self) -> datetime:
        return self.hora

    def avanzar(self, **cuanto: float) -> None:
        self.hora += timedelta(**cuanto)


class CanalFalso:
    def __init__(self) -> None:
        self.maximo_de_entrada = 20 * 1024 * 1024
        self.enviados: list[tuple[str, str]] = []
        self.botones: dict[str, list[str]] = {}
        self.menus: dict[str, list[str]] = {}
        self.editados: list[tuple[str, str]] = []
        self.nuevos: list[tuple[str, str]] = []  # solo los mensajes que se enviaron
        self.no_edita = False
        self.acciones: list[str] = []  # conversaciones marcadas como «escribiendo»
        self.lotes: list[list[int]] = []  # borrados en bloque
        self.no_borra_en_bloque = False
        self.vistos: list[tuple[str, str]] = []  # enviados y editados, en orden
        self.entregados: list[tuple[str, str, bytes]] = []
        self.toques: list[str] = []
        self.archivos: dict[str, bytes] = {}
        self.caido = False
        self.borrados: list[tuple[str, str]] = []
        self.no_borra = False
        self.sin_entrega: set[str] = set()  # conversaciones donde enviar falla

    def _comprobar(self) -> None:
        if self.caido:
            raise ErrorDeCanal("sin canal")

    async def enviar(
        self, conversacion: str, texto: str, botones: Filas = (), menu: Menu = ()
    ) -> str:
        self._comprobar()
        if conversacion in self.sin_entrega:
            raise ErrorDeCanal("sin entrega")
        self.enviados.append((conversacion, texto))
        self.nuevos.append((conversacion, texto))
        self.vistos.append((conversacion, texto))
        self.botones[conversacion] = [b.dato for fila in botones for b in fila]
        if menu:
            self.menus[conversacion] = [opcion for fila in menu for opcion in fila]
        return str(len(self.enviados))

    async def borrar_varios(self, conversacion: str, ids: Sequence[int]) -> None:
        if self.no_borra_en_bloque:
            raise ErrorDeCanal("no se puede borrar")
        self.lotes.append(list(ids))

    async def escribiendo(self, conversacion: str) -> None:
        self.acciones.append(conversacion)

    async def editar(
        self, conversacion: str, mensaje_id: str, texto: str, botones: Filas = ()
    ) -> None:
        self._comprobar()
        if self.no_edita:
            raise ErrorDeCanal("no se puede editar")
        self.editados.append((mensaje_id, texto))
        self.vistos.append((conversacion, texto))
        self.botones[conversacion] = [b.dato for fila in botones for b in fila]

    async def enviar_archivo(
        self, conversacion: str, ruta: Path, nombre: str, pie: str, botones: Filas = ()
    ) -> str:
        self._comprobar()
        if botones:
            self.botones[conversacion] = [b.dato for fila in botones for b in fila]
        self.entregados.append((conversacion, nombre, ruta.read_bytes()))
        return f"doc{len(self.entregados)}"

    async def borrar(self, conversacion: str, mensaje_id: str) -> None:
        self._comprobar()
        if self.no_borra:
            raise ErrorDeCanal("sin permiso para borrar")
        self.borrados.append((conversacion, mensaje_id))

    async def atender_toque(self, toque: str) -> None:
        self.toques.append(toque)

    async def enlace_de_invitacion(self, codigo: str) -> str:
        return f"https://t.me/mi_bot?start={codigo}"

    async def descargar(self, adjunto: Adjunto, destino: Path) -> None:
        self._comprobar()
        destino.write_bytes(self.archivos[adjunto.referencia])

    def textos(self, conversacion: str) -> list[str]:
        return [texto for destino, texto in self.enviados if destino == conversacion]

    def pantalla(self, conversacion: str) -> list[str]:
        """Lo que la persona ve: lo enviado y lo editado, en orden."""
        return [texto for destino, texto in self.vistos if destino == conversacion]


class DirectorioFalso:
    def __init__(self) -> None:
        self.personas: dict[str, Persona] = {}
        self.nombres: dict[str, str] = {}
        self.espacios: dict[UUID, Espacio] = {}
        self.fallos: dict[str, int] = {}
        self.bloqueos: dict[str, datetime] = {}
        self.desconocidos: list[str] = []
        self.por_ajustar = 0
        self.no_cabe = False

    async def persona(self, canal: str, remitente: str) -> Persona | None:
        return self.personas.get(remitente)

    async def crear_administrador(self, canal: str, remitente: str, nombre: str) -> Persona:
        persona = self.personas.setdefault(remitente, Persona(uuid7(), uuid7(), "administrador"))
        self.nombres[remitente] = nombre
        self.espacios.setdefault(persona.espacio_id, Espacio(None, "", False, None))
        return persona

    async def espacio(self, persona: Persona) -> Espacio:
        return self.espacios[persona.espacio_id]

    def _cambiar(self, persona: Persona, **cambios: object) -> None:
        actual = self.espacios[persona.espacio_id]
        self.espacios[persona.espacio_id] = replace(actual, **cambios)  # type: ignore[arg-type]

    async def pedir_proposito(self, persona: Persona, borrador: str | None) -> None:
        self._cambiar(persona, borrador=borrador)

    async def confirmar_proposito(self, persona: Persona) -> str | None:
        borrador = self.espacios[persona.espacio_id].borrador
        if borrador:
            self._cambiar(persona, proposito=borrador, borrador=None)
        return borrador or None

    async def marcar_sensible(self, persona: Persona, sensible: bool) -> None:
        self._cambiar(persona, sensible=sensible)

    async def archivos_por_ajustar(self, persona: Persona, copias: int) -> int:
        return self.por_ajustar

    async def elegir_copias(self, persona: Persona, copias: int) -> None:
        if self.no_cabe and copias == 2:
            raise LimiteExcedido("ocupado")
        self._cambiar(persona, copias=copias)

    async def bloqueado(self, canal: str, remitente: str, ahora: datetime) -> bool:
        return self.bloqueos.get(remitente, ahora) > ahora

    async def anotar_fallo(self, canal: str, remitente: str, ahora: datetime) -> bool:
        self.fallos[remitente] = self.fallos.get(remitente, 0) + 1
        if self.fallos[remitente] < 5:
            return False
        self.fallos[remitente] = 0
        self.bloqueos[remitente] = ahora + timedelta(hours=24)
        return True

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


class CatalogoFalso:
    def __init__(self) -> None:
        self.guardados: dict[UUID, list[Guardado]] = {}
        self.en_espera = 0
        self.contenido: dict[UUID, Detalle] = {}
        self.temas_: dict[UUID, set[UUID]] = {}
        self.datos: list[Afirmacion] = []
        self.llamados: dict[UUID, str] = {}
        self.cadenas: dict[UUID, list[UUID]] = {}
        self.dentro: dict[UUID, list[tuple[str, str]]] = {}
        self.originales: dict[UUID, tuple[Adjunto, str]] = {}

    async def elemento(self, persona: Persona, archivo_id: UUID) -> UUID | None:
        return archivo_id  # en las pruebas, el mismo identificador

    async def original(self, persona: Persona, archivo_id: UUID) -> tuple[Adjunto, str] | None:
        return self.originales.get(archivo_id)

    async def versiones(self, persona: Persona, archivo_id: UUID) -> list[UUID]:
        return self.cadenas.get(archivo_id, [])

    async def nombres_de_temas(self, persona: Persona) -> dict[UUID, str]:
        return self.llamados

    async def afirmaciones(self, persona: Persona) -> list[Afirmacion]:
        return self.datos

    async def temas(self, persona: Persona) -> dict[UUID, set[UUID]]:
        return self.temas_

    async def marcar_sensible(self, persona: Persona, archivo_id: UUID, sensible: bool) -> bool:
        if archivo_id not in self.contenido:
            return False
        self.contenido[archivo_id] = replace(self.contenido[archivo_id], sensible=sensible)
        return True

    async def detalle(self, persona: Persona, archivo_id: UUID) -> Detalle | None:
        return self.contenido.get(archivo_id)

    async def dentro_de(
        self, persona: Persona, archivos: Sequence[UUID]
    ) -> dict[UUID, list[tuple[str, str]]]:
        return {i: self.dentro[i] for i in archivos if i in self.dentro}

    async def con_palabra(self, persona: Persona, palabra: str) -> set[UUID]:
        return {
            archivo_id
            for archivo_id, d in self.contenido.items()
            if palabra in llano(f"{d.resumen} {d.texto}")
        }

    async def listar(self, persona: Persona) -> list[Guardado]:
        return list(self.guardados.get(persona.espacio_id, []))

    async def pendientes(self, persona: Persona) -> int:
        return self.en_espera


class BandejaDeEntradaFalsa:
    def __init__(self, limites: Limites | None = None) -> None:
        self.limites = limites or Limites(5 * 10**9, 1, None, 50 * 1024 * 1024)
        self.ocupado = 0
        self.recibidos: dict[tuple[str, str], tuple[Mensaje, tuple[Adjunto, ...]]] = {}

    async def registrar(
        self, persona: Persona, mensaje: Mensaje, adjuntos: tuple[Adjunto, ...]
    ) -> Admision:
        clave = (mensaje.conversacion, mensaje.id)
        if clave in self.recibidos:
            return Admision(False, (), ())
        admitidos, rechazos = decidir(self.limites, self.ocupado, adjuntos)
        self.ocupado += sum(fisico(a.tamano, self.limites.copias) for a in admitidos)
        self.recibidos[clave] = (mensaje, tuple(admitidos))
        maximo = min(self.limites.tamano_max, LIMITE_DEL_CANAL)
        return Admision(
            True, tuple(admitidos), tuple(rechazos), self.ocupado, self.limites.tamano_bytes, maximo
        )


class EspaciosFalso:
    """Los espacios de cada usuario en memoria, con las mismas reglas que la base."""

    def __init__(self, directorio: DirectorioFalso, asignacion: int = 5 * 10**9) -> None:
        self.directorio = directorio
        self.asignacion = asignacion
        self.maximo = 2
        self.todos: dict[UUID, list[Resumen]] = {}
        self.nombre_pendiente: dict[UUID, int | None] = {}
        self.invitaciones: dict[str, tuple[UUID, datetime]] = {}
        self.max_personas = 3
        self.doble = True
        self.confirmaciones: dict[UUID, tuple[Literal["borrar", "vaciar"], UUID] | None] = {}
        self.vaciados: list[UUID] = []
        self.visto_bueno: dict[UUID, tuple[str, int]] = {}
        self.sin_ver: set[UUID] = set()  # quien todavía no vio la introducción
        self.primer_nombre: set[UUID] = set()
        self.renombres: set[UUID] = set()
        self.en_guardado: dict[UUID, tuple[UUID, datetime]] = {}

    def _de(self, persona: Persona) -> list[Resumen]:
        """Todo usuario nace con su espacio privado, con toda la asignación."""
        return self.todos.setdefault(
            persona.usuario_id,
            [
                Resumen(
                    persona.espacio_id,
                    "Mi espacio",
                    "privado",
                    persona.rol,
                    self.asignacion,
                    0,
                    1,
                )
            ],
        )

    async def listar(self, persona: Persona) -> list[Resumen]:
        return [r for r in self._de(persona) if r.estado == "activo"]

    async def cupo(self, persona: Persona) -> Cupo:
        propios = [r for r in self._de(persona) if r.rol == "administrador"]
        return Cupo(
            self.asignacion,
            sum(r.tamano_bytes for r in propios),
            sum(r.estado == "activo" for r in propios),
            self.maximo,
            self.doble,
        )

    async def crear(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        lista = self._de(persona)
        tamanos = [r.tamano_bytes for r in lista if r.rol == "administrador"]
        if motivo := motivo_de_creacion(self.asignacion, self.maximo, tamanos, tamano_bytes):
            raise LimiteExcedido(motivo)
        nuevo = uuid7()
        lista.append(Resumen(nuevo, nombre, "privado", "administrador", tamano_bytes, 0, 1))
        self.directorio.espacios[nuevo] = Espacio(None, "", False, None)
        return nuevo

    async def vista_previa(self, persona: Persona, tamano_bytes: int) -> Reparto | None:
        propios = [r for r in self._de(persona) if r.rol == "administrador"]
        activos = [
            (r.espacio_id, r.nombre, r.tamano_bytes, r.ocupado_bytes)
            for r in propios
            if r.estado == "activo"
        ]
        papelera = sum(r.tamano_bytes for r in propios if r.estado != "activo")
        return plan_de_reparto(activos, self.asignacion - papelera, tamano_bytes)

    async def crear_con_reparto(self, persona: Persona, nombre: str, tamano_bytes: int) -> UUID:
        lista = self._de(persona)
        if sum(r.rol == "administrador" and r.estado == "activo" for r in lista) >= self.maximo:
            raise LimiteExcedido("espacios")
        plan = await self.vista_previa(persona, tamano_bytes)
        if plan is None:
            raise LimiteExcedido("asignacion")
        nuevos = {ident: tamano for ident, _, tamano in plan.despues}
        lista[:] = [
            replace(r, tamano_bytes=nuevos.get(r.espacio_id, r.tamano_bytes)) for r in lista
        ]
        nuevo = uuid7()
        lista.append(Resumen(nuevo, nombre, "privado", "administrador", tamano_bytes, 0, 1))
        self.directorio.espacios[nuevo] = Espacio(None, "", False, None)
        return nuevo

    async def pedir_visto_bueno(self, persona: Persona, nombre: str, tamano_bytes: int) -> None:
        self.nombre_pendiente[persona.usuario_id] = None
        self.visto_bueno[persona.usuario_id] = (nombre, tamano_bytes)

    async def por_confirmar(self, persona: Persona) -> tuple[str, int] | None:
        return self.visto_bueno.get(persona.usuario_id)

    async def redimensionar(self, persona: Persona, tamano_bytes: int) -> None:
        lista = self._de(persona)
        actual = next(r for r in lista if r.espacio_id == persona.espacio_id)
        if actual.rol != "administrador":
            raise LimiteExcedido("dueno")
        otros = sum(r.tamano_bytes for r in lista if r.rol == "administrador" and r is not actual)
        if motivo := motivo_de_tamano(self.asignacion, otros, actual.ocupado_bytes, tamano_bytes):
            raise LimiteExcedido(motivo)
        lista[lista.index(actual)] = replace(actual, tamano_bytes=tamano_bytes)

    async def activar(self, persona: Persona, espacio_id: UUID) -> Persona | None:
        propio = next((r for r in self._de(persona) if r.espacio_id == espacio_id), None)
        if propio is None:
            return None
        nueva = Persona(persona.usuario_id, espacio_id, propio.rol, persona.sistema)
        for remitente, otra in self.directorio.personas.items():
            if otra.usuario_id == persona.usuario_id:
                self.directorio.personas[remitente] = nueva
        return nueva

    async def guardar_hasta(self, persona: Persona, hasta: datetime | None) -> None:
        if hasta is None:
            self.en_guardado.pop(persona.usuario_id, None)
        else:
            self.en_guardado[persona.usuario_id] = (persona.espacio_id, hasta)

    async def guardando_hasta(self, persona: Persona) -> datetime | None:
        espacio, hasta = self.en_guardado.get(persona.usuario_id, (None, None))
        return hasta if espacio == persona.espacio_id else None

    async def pedir_nombre(self, persona: Persona, tamano_bytes: int | None) -> None:
        self.visto_bueno.pop(persona.usuario_id, None)  # la base guarda un solo pendiente
        self.nombre_pendiente[persona.usuario_id] = tamano_bytes

    async def pendiente(self, persona: Persona) -> int | None:
        return self.nombre_pendiente.get(persona.usuario_id)

    async def pedir_confirmacion(
        self, persona: Persona, accion: Literal["borrar", "vaciar"] | None
    ) -> None:
        self.confirmaciones[persona.usuario_id] = (
            None if accion is None else (accion, persona.espacio_id)
        )

    async def confirmacion(
        self, persona: Persona
    ) -> tuple[Literal["borrar", "vaciar"], UUID] | None:
        return self.confirmaciones.get(persona.usuario_id)

    def _propio(self, persona: Persona) -> Resumen:
        return next(r for r in self._de(persona) if r.espacio_id == persona.espacio_id)

    async def borrar(self, persona: Persona, escrito: str, ahora: datetime) -> None:
        lista = self._de(persona)
        actual = self._propio(persona)
        activos = sum(r.rol == "administrador" and r.estado == "activo" for r in lista)
        if motivo := motivo_de_borrado(
            actual.nombre, escrito, actual.rol == "administrador", activos
        ):
            raise LimiteExcedido(motivo)
        lista[lista.index(actual)] = replace(
            actual, estado="en_papelera", borrar_en=ahora + timedelta(days=DIAS_DE_PAPELERA)
        )

    async def recuperar(self, persona: Persona, espacio_id: UUID, ahora: datetime) -> bool:
        lista = self._de(persona)
        buscado = next((r for r in lista if r.espacio_id == espacio_id), None)
        if (
            buscado is None
            or buscado.estado != "en_papelera"
            or buscado.borrar_en is None
            or buscado.borrar_en <= ahora
        ):
            return False
        activos = sum(r.rol == "administrador" and r.estado == "activo" for r in lista)
        if activos >= self.maximo:
            raise LimiteExcedido("espacios")
        lista[lista.index(buscado)] = replace(buscado, estado="activo", borrar_en=None)
        return True

    async def papelera(self, persona: Persona) -> list[Resumen]:
        return [r for r in self._de(persona) if r.estado == "en_papelera"]

    async def vaciar(self, persona: Persona, escrito: str) -> None:
        actual = self._propio(persona)
        if motivo := motivo_de_vaciado(actual.nombre, escrito, actual.rol == "administrador"):
            raise LimiteExcedido(motivo)
        self.vaciados.append(persona.espacio_id)

    def _personas(self, espacio_id: UUID) -> int:
        return sum(any(r.espacio_id == espacio_id for r in lista) for lista in self.todos.values())

    async def invitar(self, persona: Persona, huella: str, vence: datetime) -> None:
        self._de(persona)
        if persona.rol != "administrador":
            raise LimiteExcedido("dueno")
        if self._personas(persona.espacio_id) >= self.max_personas:
            raise LimiteExcedido("personas")
        self.invitaciones[huella] = (persona.espacio_id, vence)

    async def renombrar(self, persona: Persona, nombre: str) -> None:
        lista = self.todos.get(persona.usuario_id, [])
        for n, r in enumerate(lista):
            if r.espacio_id == persona.espacio_id and r.rol == "administrador":
                lista[n] = replace(r, nombre=nombre)

    async def introduccion_vista(self, usuario_id: UUID) -> bool:
        return usuario_id not in self.sin_ver

    async def marcar_introduccion(self, usuario_id: UUID) -> None:
        self.sin_ver.discard(usuario_id)

    async def pedir_renombre(self, persona: Persona, esperando: bool) -> None:
        (self.renombres.add if esperando else self.renombres.discard)(persona.usuario_id)

    async def esperando_renombre(self, persona: Persona) -> bool:
        return persona.usuario_id in self.renombres

    async def pedir_primer_nombre(self, persona: Persona, esperando: bool) -> None:
        (self.primer_nombre.add if esperando else self.primer_nombre.discard)(persona.usuario_id)

    async def esperando_primer_nombre(self, persona: Persona) -> bool:
        return persona.usuario_id in self.primer_nombre

    async def dueno_de(self, espacio_id: UUID) -> tuple[str, str] | None:
        for remitente, persona in self.directorio.personas.items():
            if persona.espacio_id == espacio_id and persona.rol == "administrador":
                return ("telegram", remitente)
        return None

    async def canjear(self, usuario_id: UUID, huella: str, ahora: datetime) -> UUID | None:
        invitacion = self.invitaciones.get(huella)
        conocida = next(
            (p for p in self.directorio.personas.values() if p.usuario_id == usuario_id), None
        )
        if invitacion is None or invitacion[1] <= ahora or conocida is None:
            return None
        self._de(conocida)
        espacio_id = invitacion[0]
        del self.invitaciones[huella]
        dueno = next(
            r
            for lista in self.todos.values()
            for r in lista
            if r.espacio_id == espacio_id and r.rol == "administrador"
        )
        total = self._personas(espacio_id) + 1
        for lista in self.todos.values():
            for n, r in enumerate(lista):
                if r.espacio_id == espacio_id:
                    lista[n] = replace(r, tipo="compartido", miembros=total)
        self.todos[usuario_id].append(
            replace(dueno, rol="miembro", tipo="compartido", miembros=total)
        )
        return espacio_id

    async def salir(self, persona: Persona) -> bool:
        lista = self._de(persona)
        propio = next((r for r in lista if r.espacio_id == persona.espacio_id), None)
        if propio is None or propio.rol == "administrador":
            return False
        lista.remove(propio)
        return True


class SegundoPasoFalso:
    """El factor en memoria, con las mismas reglas que la base."""

    def __init__(self) -> None:
        self.factores: dict[UUID, Factor] = {}
        self.fallos: dict[UUID, int] = {}

    async def abrir(self, usuario_id: UUID) -> Factor | None:
        return self.factores.get(usuario_id)

    @staticmethod
    def _bloqueado(factor: Factor, ahora: datetime) -> bool:
        return factor.bloqueado_hasta is not None and factor.bloqueado_hasta > ahora

    async def aceptar(self, usuario_id: UUID, paso: int, ahora: datetime) -> bool:
        factor = self.factores[usuario_id]
        if paso <= factor.ultimo_paso or self._bloqueado(factor, ahora):
            return False
        self.factores[usuario_id] = replace(factor, ultimo_paso=paso, bloqueado_hasta=None)
        self.fallos[usuario_id] = 0
        return True

    async def gastar_respaldo(self, usuario_id: UUID, huella: str, ahora: datetime) -> bool:
        factor = self.factores[usuario_id]
        if huella not in factor.respaldo or self._bloqueado(factor, ahora):
            return False
        quedan = tuple(h for h in factor.respaldo if h != huella)
        self.factores[usuario_id] = replace(factor, respaldo=quedan, bloqueado_hasta=None)
        self.fallos[usuario_id] = 0
        return True

    async def fallar(self, usuario_id: UUID, ahora: datetime) -> bool:
        if self._bloqueado(self.factores[usuario_id], ahora):
            return False
        self.fallos[usuario_id] = self.fallos.get(usuario_id, 0) + 1
        if self.fallos[usuario_id] < 5:
            return False
        self.fallos[usuario_id] = 0
        factor = self.factores[usuario_id]
        self.factores[usuario_id] = replace(factor, bloqueado_hasta=ahora + timedelta(hours=24))
        return True

    async def guardar(self, usuario_id: UUID, secreto: str, respaldo: Sequence[str]) -> None:
        self.factores[usuario_id] = Factor(secreto, 0, tuple(respaldo), None)


class SesionesFalso:
    def __init__(self) -> None:
        self.modos: dict[UUID, tuple[str, datetime | None]] = {}
        self.codigo: set[UUID] = set()
        self.digitos: dict[UUID, str] = {}

    async def modo(self, usuario_id: UUID) -> tuple[str, datetime | None]:
        return self.modos.get(usuario_id, (MI_ESPACIO, None))

    async def entrar_control(self, usuario_id: UUID, hasta: datetime) -> None:
        self.modos[usuario_id] = (CONTROL, hasta)

    async def tocar(self, usuario_id: UUID, ahora: datetime) -> bool:
        modo, hasta = await self.modo(usuario_id)
        if modo == CONTROL and hasta is not None and hasta > ahora:
            self.modos[usuario_id] = (CONTROL, ahora + timedelta(minutes=15))
            return True
        self.modos[usuario_id] = (MI_ESPACIO, None)
        return False

    async def salir(self, usuario_id: UUID) -> None:
        self.modos[usuario_id] = (MI_ESPACIO, None)

    async def esperar_codigo(self, usuario_id: UUID, esperando: bool) -> None:
        (self.codigo.add if esperando else self.codigo.discard)(usuario_id)
        self.digitos.pop(usuario_id, None)

    async def teclear(self, usuario_id: UUID, tecla: str) -> str | None:
        actual = self.digitos.get(usuario_id, "")
        if usuario_id not in self.codigo or (tecla != "b" and len(actual) >= 6):
            return None
        self.digitos[usuario_id] = actual[:-1] if tecla == "b" else actual + tecla
        return self.digitos[usuario_id]

    async def esperando_codigo(self, usuario_id: UUID) -> bool:
        return usuario_id in self.codigo


class AdministracionFalsa:
    """Los usuarios del sistema en memoria, a partir de las personas y espacios de los dobles."""

    def __init__(self, directorio: DirectorioFalso, espacios: EspaciosFalso) -> None:
        self.partes: dict[UUID, int | None] = {}
        self.directorio = directorio
        self.espacios = espacios
        self.limites: dict[UUID, dict[str, int | bool]] = {}
        self.invitaciones: dict[str, tuple[UUID, datetime]] = {}
        self.eventos: list[tuple[UUID, UUID, dict[str, object]]] = []
        self.estados: dict[UUID, str] = {}

    async def fijar_parte_ia(self, espacio_id: UUID, parte: int | None, *, por: UUID) -> None:
        self.partes[espacio_id] = parte

    def _de(self, usuario_id: UUID) -> dict[str, int | bool]:
        return self.limites.setdefault(
            usuario_id,
            {
                "asignacion_bytes": 5 * 10**9,
                "max_espacios": 2,
                "max_personas": 3,
                "tamano_max": 52428800,
                "permite_2_copias": True,
            },
        )

    async def usuarios(self) -> list[ResumenUsuario]:
        vistos: dict[UUID, ResumenUsuario] = {}
        for remitente, persona in self.directorio.personas.items():
            if persona.usuario_id in vistos:
                continue
            lim = self._de(persona.usuario_id)
            propios = [r for r in self.espacios._de(persona) if r.rol == "administrador"]
            vistos[persona.usuario_id] = ResumenUsuario(
                persona.usuario_id,
                self.directorio.nombres.get(remitente, ""),
                self.estados.get(persona.usuario_id, "activo"),
                int(lim["asignacion_bytes"]),
                sum(r.tamano_bytes for r in propios),
                sum(r.ocupado_bytes for r in propios),
                tuple(
                    ResumenEspacioAjeno(
                        r.nombre,
                        r.tipo,
                        r.tamano_bytes,
                        r.ocupado_bytes,
                        r.miembros,
                        r.espacio_id,
                        self.partes.get(r.espacio_id),
                    )
                    for r in propios
                ),
                int(lim["max_espacios"]),
                int(lim["max_personas"]),
                int(lim["tamano_max"]),
                bool(lim["permite_2_copias"]),
            )
        return list(vistos.values())

    async def fijar_limites(
        self, usuario_id: UUID, *, por: UUID, **cambios: int | bool | None
    ) -> None:
        hechos = {k: v for k, v in cambios.items() if v is not None}
        self._de(usuario_id).update(hechos)
        self.eventos.append((por, usuario_id, dict(hechos)))

    async def cambiar_estado(
        self, usuario_id: UUID, estado: Literal["activo", "suspendido", "revocado"], *, por: UUID
    ) -> bool:
        if usuario_id == por or not transicion_valida(
            self.estados.get(usuario_id, "activo"), estado
        ):
            return False
        self.estados[usuario_id] = estado
        return True

    async def nube(self, capacidad: int) -> Nube:
        await self.usuarios()  # que todos tengan sus límites
        asignado = sum(int(lim["asignacion_bytes"]) for lim in self.limites.values())
        return Nube(asignado, 0, capacidad)

    async def invitar_persona(self, huella: str, emitida_por: UUID, vence: datetime) -> None:
        self.invitaciones[huella] = (emitida_por, vence)

    async def canjear_persona(
        self, canal: str, id_en_canal: str, nombre: str, huella: str, ahora: datetime
    ) -> Persona | None:
        invitacion = self.invitaciones.get(huella)
        if invitacion is None or invitacion[1] <= ahora or id_en_canal in self.directorio.personas:
            return None
        del self.invitaciones[huella]
        persona = Persona(uuid7(), uuid7(), "administrador")
        self.directorio.personas[id_en_canal] = persona
        self.directorio.nombres[id_en_canal] = nombre
        self.directorio.espacios[persona.espacio_id] = Espacio(None, "", False, None)
        self.espacios._de(persona)
        self.espacios.sin_ver.add(persona.usuario_id)
        return persona


class PinesFalso:
    """El PIN en memoria, con las mismas reglas que la base."""

    def __init__(self) -> None:
        self.filas: dict[UUID, Pin] = {}
        self.digitos: dict[UUID, str] = {}
        self.fallos: dict[UUID, int] = {}

    async def leer(self, usuario_id: UUID) -> Pin | None:
        return self.filas.get(usuario_id)

    async def esperar(self, usuario_id: UUID, sal: bytes, que: str | None) -> None:
        self.filas[usuario_id] = replace(self.filas.get(usuario_id, Pin(sal)), esperando=que)
        self.digitos[usuario_id] = ""

    async def teclear(self, usuario_id: UUID, tecla: str) -> str | None:
        actual = self.digitos.get(usuario_id, "")
        if tecla != "b" and len(actual) >= 6:
            return None
        self.digitos[usuario_id] = actual[:-1] if tecla == "b" else actual + tecla
        return self.digitos[usuario_id]

    async def proponer(self, usuario_id: UUID, huella: bytes) -> None:
        self.filas[usuario_id] = replace(self.filas[usuario_id], propuesta=huella)

    async def fijar(self, usuario_id: UUID, ahora: datetime, hasta: datetime) -> None:
        fila = self.filas[usuario_id]
        self.filas[usuario_id] = replace(fila, huella=fila.propuesta, propuesta=None)
        await self.confirmar(usuario_id, ahora, hasta)

    async def confirmar(self, usuario_id: UUID, ahora: datetime, hasta: datetime) -> None:
        self.fallos[usuario_id] = 0
        self.filas[usuario_id] = replace(
            self.filas[usuario_id], bloqueado_hasta=None, visto=ahora, confirmado_hasta=hasta
        )

    async def ver(self, usuario_id: UUID, ahora: datetime) -> None:
        self.filas[usuario_id] = replace(self.filas[usuario_id], visto=ahora)

    async def fallar(self, usuario_id: UUID, ahora: datetime) -> bool:
        self.fallos[usuario_id] = self.fallos.get(usuario_id, 0) + 1
        if self.fallos[usuario_id] < 5:
            return False
        self.fallos[usuario_id] = 0
        hasta = ahora + timedelta(hours=24)
        self.filas[usuario_id] = replace(self.filas[usuario_id], bloqueado_hasta=hasta)
        return True

    async def quitar(self, usuario_id: UUID) -> None:
        self.filas.pop(usuario_id, None)


class PapeleraFalsa:
    """Mueve lo borrado fuera del catálogo; recuerda quién lo envió."""

    def __init__(self, catalogo: CatalogoFalso) -> None:
        self.catalogo = catalogo
        self.borrados: dict[UUID, tuple[UUID, Guardado, datetime]] = {}
        self.enviado_por: dict[UUID, UUID] = {}

    async def borrar(
        self, persona: Persona, archivo_id: UUID, purgar_en: datetime, de_todos: bool
    ) -> bool:
        lista = self.catalogo.guardados.get(persona.espacio_id, [])
        hallado = next((g for g in lista if g.archivo_id == archivo_id), None)
        if hallado is None or not (de_todos or self._es_suyo(persona, archivo_id)):
            return False
        lista.remove(hallado)
        self.borrados[archivo_id] = (persona.espacio_id, hallado, purgar_en)
        return True

    def _es_suyo(self, persona: Persona, archivo_id: UUID) -> bool:
        return self.enviado_por.get(archivo_id) == persona.usuario_id

    async def restaurar(self, persona: Persona, archivo_id: UUID, de_todos: bool) -> bool:
        borrado = self.borrados.get(archivo_id)
        if borrado is None or borrado[0] != persona.espacio_id:
            return False
        if not (de_todos or self._es_suyo(persona, archivo_id)):
            return False
        del self.borrados[archivo_id]
        self.catalogo.guardados[persona.espacio_id].append(borrado[1])
        return True

    async def vencidos(self, ahora: datetime) -> list[Vencido]:
        return [Vencido(e, i, ()) for i, (e, _, c) in self.borrados.items() if c <= ahora]

    async def purgar(self, vencido: Vencido) -> None:
        del self.borrados[vencido.archivo_id]

    async def listar(self, persona: Persona, de_todos: bool) -> list[tuple[UUID, str, datetime]]:
        return [
            (i, g.nombre, cuando)
            for i, (espacio, g, cuando) in self.borrados.items()
            if espacio == persona.espacio_id and (de_todos or self._es_suyo(persona, i))
        ]


class TemasFalso:
    def __init__(self, catalogo: CatalogoFalso) -> None:
        self.catalogo = catalogo
        self.pendientes: dict[UUID, tuple[UUID, UUID | None]] = {}

    async def pedir(self, persona: Persona, tema: UUID | None, destino: UUID | None = None) -> None:
        if tema is None:
            self.pendientes.pop(persona.usuario_id, None)
        else:
            self.pendientes[persona.usuario_id] = (tema, destino)

    async def pendiente(self, persona: Persona) -> tuple[UUID, UUID | None] | None:
        return self.pendientes.get(persona.usuario_id)

    async def mismo_nombre(
        self, persona: Persona, tema: UUID, nombre: str
    ) -> tuple[UUID, str] | None:
        pedido = nombre.strip().lower()
        return next(
            (
                (i, n)
                for i, n in self.catalogo.llamados.items()
                if i != tema and n.lower() == pedido
            ),
            None,
        )

    async def renombrar(self, persona: Persona, tema: UUID, nombre: str) -> bool:
        if tema not in self.catalogo.llamados:
            return False
        self.catalogo.llamados[tema] = nombre
        return True

    async def unir(self, persona: Persona, tema: UUID, destino: UUID) -> bool:
        if self.catalogo.llamados.pop(tema, None) is None:
            return False
        for suyos in self.catalogo.temas_.values():
            if tema in suyos:
                suyos.remove(tema)
                suyos.add(destino)
        return True


class SugerenciasFalsas:
    def __init__(self) -> None:
        self.guardadas: dict[UUID, Sugerencia] = {}

    async def proponer(
        self, persona: Persona, tipo: str, objetivo: UUID, valor: str
    ) -> UUID | None:
        if len(self.guardadas) >= 10:
            return None
        nueva = Sugerencia(uuid7(), persona.espacio_id, persona.usuario_id, tipo, objetivo, valor)
        self.guardadas[nueva.id] = nueva
        return nueva.id

    async def tomar(self, usuario_id: UUID, sugerencia_id: UUID, hecha: bool) -> Sugerencia | None:
        sugerencia = self.guardadas.get(sugerencia_id)
        if sugerencia is None or sugerencia.usuario_id != usuario_id:
            return None
        return self.guardadas.pop(sugerencia_id)

    async def conversacion(self, usuario_id: UUID) -> str | None:
        return self.chats.get(usuario_id)

    chats: dict[UUID, str] = {}


class CorreccionesDeSugerencias:
    def __init__(self) -> None:
        self.hechas: list[tuple[UUID, Correccion]] = []

    async def corregir(
        self,
        persona: Persona,
        elementos: Sequence[UUID],
        correccion: Correccion,
        texto: str,
        resolver: object,
    ) -> None:
        self.hechas += [(e, correccion) for e in elementos]
