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
        "Usa una <b>contraseña de aplicación</b>, no la de tu cuenta: entra en app.koofr.net, "
        "abre Preferences → Password y, en App passwords, genera una nueva.",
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
    "google": "En console.cloud.google.com, en orden: 1) crea un proyecto y activa la "
    "<b>Google Drive API</b>; 2) configura la pantalla de consentimiento (externa) y "
    "<b>publícala</b>: en modo de prueba el permiso vence a los 7 días; 3) en Credenciales crea "
    "un <b>ID de cliente de OAuth</b> de tipo <b>Aplicación web</b> y pega abajo, en «URI de "
    "redireccionamiento autorizados», la dirección de vuelta; 4) copia aquí su ID y su secreto. "
    "Si Google avisa que la aplicación no está verificada, es la tuya: entra en Configuración "
    "avanzada y continúa. Si ya tienes una credencial de tipo <b>Aplicación de escritorio</b>, "
    "sirve sin registrar ninguna dirección: usa el segundo botón.",
    "box": "En app.box.com/developers/console, en orden: 1) crea una aplicación propia "
    "(<i>Custom App</i>) con <b>autenticación de usuario (OAuth 2.0)</b>; 2) en la pestaña "
    "<i>Configuration</i> pega la dirección de vuelta y marca el permiso de leer <b>y "
    "escribir</b> archivos; 3) toca <b>Save Changes</b>; 4) copia aquí el Client ID y el Client "
    "Secret (Box puede pedir verificación en dos pasos para mostrarlo).",
}
PLAZO_DE_BOX = (
    '<p class="aviso">Hazlo seguido: Box solo da <b>30 segundos</b> desde que concedes el acceso '
    "para pegar la dirección. Si se pasa, vuelve a empezar.</p>"
)
PEGAR = (
    "<p><b>1.</b> Abre <a href='{destino}' target='_blank' rel='noreferrer'>este enlace</a> "
    "y concede el acceso.</p>"
    "<p><b>2.</b> Al final verás una página que <b>no carga</b> (su dirección empieza por "
    "127.0.0.1). Es lo esperado: copia la dirección completa de la barra del navegador.</p>"
    "<p><b>3.</b> Vuelve aquí y pégala.</p>{aviso}"
    '<form method=post action="/cuenta/{ficha}">'
    '<label>Dirección<textarea name="direccion" rows="4" required autocomplete="off">'
    "</textarea></label><button>Conectar</button></form>"
)
EMPEZAR = (
    "<h2>Desde aquí, sin crear nada</h2>{aviso}"
    '<form method=post action="/cuenta/{ficha}">'
    '<button name="paso" value="empezar">Empezar</button></form>'
    "<h2>Con tu propia aplicación</h2>"
)
VENCIDO = (
    "<p>El enlace venció o ya se usó. Si acabas de conectarla, ya quedó: míralo en el bot. "
    "Si no, pide otro en Control → Nubes.</p>"
)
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
            if "direccion" in datos:
                return await self._pegada(ficha, proveedor, datos["direccion"])
            if datos.get("paso") == "empezar":
                destino = await self._conexion.pedir_sin_aplicacion(ficha)
                if destino:
                    return self._para_pegar(ficha, proveedor, destino)
                return self._formulario_con_permiso(
                    ficha, proveedor, '<p class="aviso">No pude empezar. Intenta otra vez.</p>'
                )
            pegando = datos.get("modo") == "escritorio"
            direccion = self._conexion.autorizar(
                ficha, datos.get("cliente", ""), datos.get("secreto", ""), pegando
            )
            if direccion:
                if pegando:
                    return self._para_pegar(ficha, proveedor, direccion)
                return RedirectResponse(direccion, 303, headers=SIN_CACHE)
            aviso = '<p class="aviso">Faltan el ID o el secreto.</p>'
        return self._formulario_con_permiso(ficha, proveedor, aviso)

    def _para_pegar(self, ficha: str, proveedor: str, destino: str, aviso: str = "") -> Response:
        plazo = PLAZO_DE_BOX if proveedor == "box" else ""
        return pagina(
            f"<p>Conectar tu cuenta de <b>{PROVEEDORES[proveedor]}</b>.</p>{plazo}"
            + PEGAR.format(destino=escape(destino), ficha=escape(ficha), aviso=aviso)
        )

    async def _pegada(self, ficha: str, proveedor: str, direccion: str) -> Response:
        hecho = await self._conexion.pegar_direccion(ficha, direccion)
        if hecho == "lista":
            return pagina(LISTA.format(PROVEEDORES[proveedor]))
        if hecho == "vencido":
            return pagina(VENCIDO, 404)
        aviso = (
            "No pude conectar con esa dirección. Vuelve a empezar."
            if hecho == "otra"
            else "No encontré el permiso en lo que pegaste: copia la dirección completa. "
            "Si no la tienes, vuelve a empezar."
        )
        return self._formulario_con_permiso(ficha, proveedor, f'<p class="aviso">{aviso}</p>')

    def _formulario_con_permiso(self, ficha: str, proveedor: str, aviso: str) -> Response:
        empezar, escritorio = "", ""
        if self._conexion.admite_sin_aplicacion(ficha):
            empezar = EMPEZAR.format(ficha=escape(ficha), aviso=aviso)
            aviso = ""
        if proveedor == "google":
            escritorio = (
                '<button name="modo" value="escritorio">Autorizar con credencial de '
                "escritorio</button>"
            )
        return pagina(
            f"<p>Conectar tu cuenta de <b>{PROVEEDORES[proveedor]}</b> para guardar ahí.</p>"
            f"{empezar}<p>{APLICACIONES[proveedor]}</p>"
            f"<p>Dirección de vuelta (URI de redirección) que debes registrar:<br>"
            f"<code>{escape(self._conexion.vuelta)}</code></p>{aviso}"
            f'<form method=post action="/cuenta/{escape(ficha)}">'
            '<label>ID de cliente<input name="cliente" required autocomplete="off"></label>'
            '<label>Secreto del cliente<input name="secreto" type="password" required '
            'autocomplete="off"></label>'
            f"<button>Autorizar</button>{escritorio}</form>"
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
