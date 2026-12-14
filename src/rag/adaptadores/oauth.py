"""OAuth 2.1 para los chats que no admiten una clave fija (ADR-035).

Con PKCE y registro dinámico. La persona se identifica pegando la clave que le dio el bot.
"""

import json
from html import escape
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

from rag.aplicacion.acceso_externo import AccesoExterno

MAXIMO_DE_PEDIDO = 16 * 1024
CAMPOS = ("client_id", "redirect_uri", "state", "code_challenge", "code_challenge_method",
          "response_type")  # fmt: skip
SIN_CACHE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
# Sin `form-action`: el navegador lo aplicaría a la vuelta hacia el chat.
CABECERAS = SIN_CACHE | {
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
    "frame-ancestors 'none'",
}

_PAGINA = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conectar con tu espacio</title>
<style>body{{font:16px/1.5 system-ui;max-width:26rem;margin:2rem auto;padding:0 1rem}}
input,button,textarea{{font:inherit;width:100%;box-sizing:border-box;padding:.6rem;margin:.4rem 0}}
.aviso{{color:#a00}}</style>
<h1>Conectar con tu espacio</h1>{cuerpo}</html>"""


def pagina(cuerpo: str, estado: int = 200) -> HTMLResponse:
    return HTMLResponse(_PAGINA.format(cuerpo=cuerpo), status_code=estado, headers=CABECERAS)


async def _leer(pedido: Request) -> bytes:
    cuerpo = b""
    async for trozo in pedido.stream():
        cuerpo += trozo
        if len(cuerpo) > MAXIMO_DE_PEDIDO:
            return b""
    return cuerpo


async def formulario(pedido: Request) -> dict[str, str]:
    return dict(parse_qsl((await _leer(pedido)).decode("utf-8", "replace")))


class OAuth:
    def __init__(self, acceso: AccesoExterno, base: str) -> None:
        self._acceso = acceso
        self._base = base

    def rutas(self) -> list[Route]:
        recurso = "/.well-known/oauth-protected-resource"
        servidor = "/.well-known/oauth-authorization-server"
        return [
            Route(recurso, self._recurso),
            Route(f"{recurso}/mcp", self._recurso),
            Route(servidor, self._servidor),
            Route(f"{servidor}/mcp", self._servidor),
            Route("/registro", self._registro, methods=["POST"]),
            Route("/autorizar", self._autorizar, methods=["GET", "POST"]),
            Route("/token", self._token, methods=["POST"]),
        ]

    async def _recurso(self, _: Request) -> JSONResponse:
        return JSONResponse(
            {
                "resource": f"{self._base}/mcp",
                "authorization_servers": [self._base],
                "bearer_methods_supported": ["header"],
                "scopes_supported": ["leer"],
            }
        )

    async def _servidor(self, _: Request) -> JSONResponse:
        return JSONResponse(
            {
                "issuer": self._base,
                "authorization_endpoint": f"{self._base}/autorizar",
                "token_endpoint": f"{self._base}/token",
                "registration_endpoint": f"{self._base}/registro",
                "response_types_supported": ["code"],
                "grant_types_supported": ["authorization_code", "refresh_token"],
                "code_challenge_methods_supported": ["S256"],
                "token_endpoint_auth_methods_supported": ["none"],
                "scopes_supported": ["leer"],
                "authorization_response_iss_parameter_supported": True,
            }
        )

    async def _registro(self, pedido: Request) -> JSONResponse:
        try:
            datos: Any = json.loads(await _leer(pedido))
            destinos = [str(d) for d in datos["redirect_uris"]]
            nombre = str(datos.get("client_name", ""))
        except ValueError, TypeError, KeyError, AttributeError:
            return _error("invalid_client_metadata")
        cliente = self._acceso.registrar_cliente(destinos, nombre)
        if cliente is None:
            return _error("invalid_redirect_uri")
        return JSONResponse(
            {
                "client_id": cliente,
                "client_name": nombre,
                "redirect_uris": destinos,
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "token_endpoint_auth_method": "none",
            },
            status_code=201,
            headers=SIN_CACHE,
        )

    async def _autorizar(self, pedido: Request) -> Response:
        enviado = pedido.method == "POST"
        datos = await formulario(pedido) if enviado else dict(pedido.query_params)
        cliente, destino = datos.get("client_id", ""), datos.get("redirect_uri", "")
        nombre = self._acceso.destino_valido(cliente, destino)
        if nombre is None:
            # Con un destino sin comprobar no se redirige a ninguna parte.
            return pagina("<p>Esta solicitud de conexión no es válida.</p>", 400)
        # Cualquiera puede registrar un destino: hasta que la persona lo apruebe no se va a él.
        reto = datos.get("code_challenge", "")
        if (
            datos.get("response_type") != "code"
            or not reto
            or datos.get("code_challenge_method") != "S256"
        ):
            return pagina("<p>El chat pidió la conexión de una forma que no se admite.</p>", 400)
        estado = datos.get("state", "")
        aviso = ""
        if enviado:
            codigo = await self._acceso.autorizar(datos.get("clave", ""), cliente, destino, reto)
            if codigo is not None:
                return self._volver(destino, estado, {"code": codigo})
            aviso = '<p class="aviso">Esa clave no vale. Créala de nuevo en el bot.</p>'
        a_donde = urlsplit(destino).hostname or urlsplit(destino).scheme
        ocultos = "".join(
            f'<input type="hidden" name="{c}" value="{escape(datos.get(c, ""))}">' for c in CAMPOS
        )
        return pagina(
            f"<p>La aplicación en <b>{escape(a_donde)}</b> quiere <b>leer</b> lo guardado en tu"
            f" espacio. No podrá cambiar ni borrar nada por sí solo: solo proponer cambios que"
            f" tú confirmas en el bot.</p><p>Dice llamarse: "
            f"{escape(nombre or a_donde)}</p>"
            f"{aviso}<form method=post action=/autorizar>{ocultos}"
            "<label>Clave que te dio el bot"
            '<input type="password" name="clave" required autocomplete="off"></label>'
            "<button>Permitir</button></form>"
            "<p>Si no empezaste tú esta conexión, cierra esta página.</p>"
        )

    def _volver(self, destino: str, estado: str, datos: dict[str, str]) -> RedirectResponse:
        extra = datos | {"iss": self._base} | ({"state": estado} if estado else {})
        union = "&" if urlsplit(destino).query else "?"
        return RedirectResponse(
            f"{destino}{union}{urlencode(extra)}", status_code=303, headers=SIN_CACHE
        )

    async def _token(self, pedido: Request) -> JSONResponse:
        datos = await formulario(pedido)
        cliente = datos.get("client_id", "")
        tipo = datos.get("grant_type")
        if tipo == "authorization_code":
            emitido = await self._acceso.canjear(
                datos.get("code", ""),
                cliente,
                datos.get("redirect_uri", ""),
                datos.get("code_verifier", ""),
            )
        elif tipo == "refresh_token":
            emitido = await self._acceso.renovar(datos.get("refresh_token", ""), cliente)
        else:
            return _error("unsupported_grant_type")
        if emitido is None:
            return _error("invalid_grant")
        return JSONResponse(emitido, headers=SIN_CACHE)


def _error(codigo: str) -> JSONResponse:
    return JSONResponse({"error": codigo}, status_code=400, headers=SIN_CACHE)
