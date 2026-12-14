"""La página donde la administración escribe las claves de la nube que conecta (RQF-78)."""

from html import escape

from starlette.requests import Request
from starlette.responses import RedirectResponse, Response
from starlette.routing import Route

from rag.adaptadores.oauth import SIN_CACHE, formulario, pagina
from rag.aplicacion.conexion_de_cuentas import CON_PERMISO, PROVEEDORES, ConexionDeCuentas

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
# Lo que la persona hace una vez en la web del proveedor
APLICACIONES = {
    "google": "En console.cloud.google.com: activa la API de Google Drive, crea un cliente OAuth "
    "de tipo <b>Aplicación web</b> y publica la aplicación (en modo de prueba el permiso vence a "
    "los 7 días).",
    "box": "En app.box.com/developers/console: crea una aplicación con <b>OAuth 2.0</b> y permiso "
    "para leer y escribir archivos.",
}
VENCIDO = "<p>El enlace venció o ya se usó. Pide otro en el bot: Control → Nubes.</p>"
LISTA = "<p>Quedó conectada tu cuenta de {}. Puedes cerrar esta página.</p>"


class PaginaDeCuentas:
    def __init__(self, conexion: ConexionDeCuentas) -> None:
        self._conexion = conexion

    def rutas(self) -> list[Route]:
        return [
            Route("/cuenta/autorizado", self._autorizado),
            Route("/cuenta/{ficha}", self._cuenta, methods=["GET", "POST"]),
        ]

    async def _autorizado(self, pedido: Request) -> Response:
        """La vuelta desde Google o Box."""
        estado = pedido.query_params.get("state", "")
        proveedor = self._conexion.esperado(estado)
        if proveedor is None:
            return pagina(VENCIDO, 404)
        codigo = pedido.query_params.get("code", "")
        if not codigo:
            return pagina("<p>No se autorizó. Vuelve a abrir el enlace que te dio el bot.</p>")
        hecho = await self._conexion.volver(estado, codigo)
        if hecho == "lista":
            return pagina(LISTA.format(PROVEEDORES[proveedor]))
        if hecho == "vencido":
            return pagina(VENCIDO, 404)
        return pagina(
            '<p class="aviso">No pude entrar con ese permiso. Revisa el ID, el secreto y la '
            "dirección de vuelta, y vuelve a abrir el enlace del bot.</p>"
        )

    async def _con_permiso(self, pedido: Request, ficha: str, proveedor: str) -> Response:
        aviso = ""
        if pedido.method == "POST":
            datos = await formulario(pedido)
            direccion = self._conexion.autorizar(
                ficha, datos.get("cliente", ""), datos.get("secreto", "")
            )
            if direccion:
                return RedirectResponse(direccion, 303, headers=SIN_CACHE)
            aviso = '<p class="aviso">Faltan el ID o el secreto.</p>'
        return pagina(
            f"<p>Conectar tu cuenta de <b>{PROVEEDORES[proveedor]}</b> para guardar ahí.</p>"
            f"<p>{APLICACIONES[proveedor]}</p>"
            f"<p>Dirección de vuelta (URI de redirección) que debes registrar:<br>"
            f"<code>{escape(self._conexion.vuelta)}</code></p>{aviso}"
            f'<form method=post action="/cuenta/{escape(ficha)}">'
            '<label>ID de cliente<input name="cliente" required autocomplete="off"></label>'
            '<label>Secreto del cliente<input name="secreto" type="password" required '
            'autocomplete="off"></label>'
            "<button>Autorizar</button></form>"
        )

    async def _cuenta(self, pedido: Request) -> Response:
        ficha = pedido.path_params["ficha"]
        proveedor = self._conexion.pendiente(ficha)
        if proveedor is None:
            return pagina(VENCIDO, 404)
        if proveedor in CON_PERMISO:
            return await self._con_permiso(pedido, ficha, proveedor)
        aviso = ""
        if pedido.method == "POST":
            datos = await formulario(pedido)
            hecho = await self._conexion.conectar(
                ficha, datos.get("usuario", ""), datos.get("clave", "")
            )
            if hecho == "lista":
                return pagina(LISTA.format(PROVEEDORES[proveedor]))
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
