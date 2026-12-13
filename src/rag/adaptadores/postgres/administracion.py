"""La administración del sistema sobre PostgreSQL: solo cifras de los demás (ADR-020, RNF-45)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.directorio import DirectorioPostgres
from rag.dominio.persona import Persona
from rag.puertos.administracion import Nube, ResumenEspacioAjeno, ResumenUsuario


class AdministracionPostgres:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    async def usuarios(self) -> list[ResumenUsuario]:
        usuarios, espacios = await sistema.usuarios_resumen(self._url)
        resumen = []
        for usuario_id, nombre, estado, asignacion, max_e, max_p, maximo, doble in usuarios:
            propios = [e for e in espacios if e[0] == usuario_id]
            resumen.append(
                ResumenUsuario(
                    usuario_id,
                    nombre,
                    estado,
                    int(asignacion),
                    sum(int(e[3]) for e in propios),
                    sum(int(e[4]) for e in propios),
                    tuple(
                        ResumenEspacioAjeno(e[1], e[2], int(e[3]), int(e[4]), int(e[5]), e[6], e[7])
                        for e in propios
                    ),
                    max_e,
                    max_p,
                    int(maximo),
                    doble,
                )
            )
        return resumen

    async def fijar_parte_ia(self, espacio_id: UUID, parte: int | None, *, por: UUID) -> None:
        await sistema.fijar_parte_ia(self._url, espacio_id, parte, por)

    async def fijar_limites(
        self,
        usuario_id: UUID,
        *,
        por: UUID,
        asignacion_bytes: int | None = None,
        max_espacios: int | None = None,
        max_personas: int | None = None,
        tamano_max: int | None = None,
        permite_2_copias: bool | None = None,
    ) -> None:
        cambios = {
            "asignacion_bytes": asignacion_bytes,
            "max_espacios": max_espacios,
            "max_personas": max_personas,
            "tamano_max": tamano_max,
            "permite_2_copias": permite_2_copias,
        }
        await sistema.fijar_limites(
            self._url, usuario_id, por, {k: v for k, v in cambios.items() if v is not None}
        )

    async def cambiar_estado(
        self, usuario_id: UUID, estado: Literal["activo", "suspendido", "revocado"], *, por: UUID
    ) -> bool:
        return await sistema.cambiar_estado_usuario(self._url, usuario_id, estado, por)

    async def nube(self, capacidad: int) -> Nube:
        asignado, ocupado = await sistema.uso_de_nube(self._url)
        return Nube(asignado, ocupado, capacidad)

    async def invitar_persona(self, huella: str, emitida_por: UUID, vence: datetime) -> None:
        await sistema.invitar_persona(self._url, huella, emitida_por, vence)

    async def canjear_persona(
        self, canal: str, id_en_canal: str, nombre: str, huella: str, ahora: datetime
    ) -> Persona | None:
        if await sistema.usuario_de(self._url, canal, id_en_canal) is not None:
            return None  # quien ya usa el sistema no entra por aquí
        if not await sistema.gastar_invitacion_persona(self._url, huella, ahora):
            return None
        # Un usuario nuevo nace activo, con su espacio privado y toda la asignación.
        return await DirectorioPostgres(self._url).crear_administrador(canal, id_en_canal, nombre)
