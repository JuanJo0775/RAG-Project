"""La página donde la administración escribe las claves de la nube que conecta (RQF-78)."""

from html import escape

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from rag.adaptadores.oauth import formulario, pagina
from rag.aplicacion.conexion_de_cuentas import PROVEEDORES, ConexionDeCuentas

# proveedor -> (ayuda, rótulo de la clave)
FORMULARIOS = {
    "koofr": (
        "Usa una <b>contraseña de aplicación</b>, no la de tu cuenta: en Koofr, "
        "Preferences → Password → App passwords.",
        "Contraseña de aplicación",
    ),
    "mega": (
        "Se usa la contraseña de la cuenta, así que conviene una cuenta solo para esto. "
        "No funciona si tiene activada la verificación en dos pasos.",
        "Contraseña de MEGA",
    ),
}
VENCIDO = "<p>El enlace venció o ya se usó. Pide otro en el bot: Control → Nubes.</p>"


class PaginaDeCuentas:
    def __init__(self, conexion: ConexionDeCuentas) -> None:
        self._conexion = conexion

    def rutas(self) -> list[Route]:
        return [Route("/cuenta/{ficha}", self._cuenta, methods=["GET", "POST"])]

    async def _cuenta(self, pedido: Request) -> Response:
        ficha = pedido.path_params["ficha"]
        proveedor = self._conexion.pendiente(ficha)
        if proveedor is None:
            return pagina(VENCIDO, 404)
        aviso = ""
        if pedido.method == "POST":
            datos = await formulario(pedido)
            hecho = await self._conexion.conectar(
                ficha, datos.get("usuario", ""), datos.get("clave", "")
            )
            if hecho == "lista":
                return pagina(
                    f"<p>Quedó conectada tu cuenta de {PROVEEDORES[proveedor]}. "
                    "Puedes cerrar esta página.</p>"
                )
            if hecho == "vencido":
                return pagina(VENCIDO, 404)
            aviso = '<p class="aviso">No pude entrar con esos datos. Revísalos.</p>'
        ayuda, rotulo = FORMULARIOS[proveedor]
        return pagina(
            f"<p>Conectar tu cuenta de <b>{PROVEEDORES[proveedor]}</b> para guardar ahí.</p>"
            f"<p>{ayuda}</p>{aviso}"
            f'<form method=post action="/cuenta/{escape(ficha)}">'
            '<label>Correo<input type="email" name="usuario" required autocomplete="off"></label>'
            f"<label>{rotulo}"
            '<input type="password" name="clave" required autocomplete="off"></label>'
            "<button>Conectar</button></form>"
        )
