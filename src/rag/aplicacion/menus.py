"""Los botones fijos de cada persona, según su rol en el espacio donde trabaja (C07 §6)."""

from rag.dominio.mensaje import Menu
from rag.dominio.persona import ADMINISTRADOR, Persona

ARCHIVOS, ESTADO, PERSONAS = "📁 Mis archivos", "📊 Estado", "👥 Compartir"
AJUSTES, AYUDA, ESPACIOS = "⚙️ Ajustes", "❓ Ayuda", "📂 Espacios"
CONTROL = "🛠 Control"
GUARDAR, TERMINAR = "📥 Guardar", "✅ Terminar"
MENU_GUARDANDO: Menu = ((TERMINAR,),)  # mientras se guarda no hay más: así se ve el modo
MENU_DUENO: Menu = ((GUARDAR,), (ARCHIVOS, ESTADO), (ESPACIOS, PERSONAS), (AJUSTES,))
MENU_MIEMBRO: Menu = ((GUARDAR,), (ARCHIVOS, ESTADO), (ESPACIOS, AYUDA))


def menu_de(persona: Persona) -> Menu:
    """Dueño del espacio o invitado; la administración del sistema suma su entrada a Control."""
    base = MENU_DUENO if persona.rol == ADMINISTRADOR else MENU_MIEMBRO
    return (*base, (CONTROL,)) if persona.sistema else base
