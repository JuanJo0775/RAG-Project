"""«/exportar»: la organización y los textos del espacio en JSON Lines (RQF-47)."""

import tempfile
import zipfile
from pathlib import Path

from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import ADMINISTRADOR, Persona
from rag.puertos.canal import Canal
from rag.puertos.exportacion import Exportacion


class PantallasDeExportacion:
    def __init__(self, datos: Exportacion, canal: Canal) -> None:
        self._datos = datos
        self._canal = canal

    async def orden(self, persona: Persona, mensaje: Mensaje, orden: str) -> bool:
        if orden != "/exportar":
            return False
        if persona.rol != ADMINISTRADOR:
            aviso = "Exportar lo hace la administración del espacio."
            await self._canal.enviar(mensaje.conversacion, aviso)
            return True
        await self._canal.escribiendo(mensaje.conversacion)
        tablas = await self._datos.filas(persona)
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "datos.zip"
            with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as comprimido:
                for tabla, lineas in tablas.items():
                    comprimido.writestr(f"{tabla}.jsonl", "".join(f"{x}\n" for x in lineas))
            pie = "🗄 Datos del espacio en JSON Lines. Los originales no van aquí."
            await self._canal.enviar_archivo(
                mensaje.conversacion, destino, "datos-del-espacio.zip", pie
            )
        return True
