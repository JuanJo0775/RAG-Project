"""Servidor web mínimo: señales de vida (C09), páginas públicas y entrada de Telegram."""

import asyncio
import hmac
import time
from collections.abc import Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from rag.adaptadores.paginas import INICIO, PRIVACIDAD


def crear_app(
    comprobar_base: Callable[[], Awaitable[bool]],
    reloj: Callable[[], float] = time.monotonic,
    vigencia_s: float = 900,
    telegram: tuple[str, Callable[[object], Awaitable[None]]] | None = None,
    ciclo_de_vida: Callable[[Starlette], AbstractAsyncContextManager[None]] | None = None,
    externas: Sequence[Route] = (),
) -> Starlette:
    # La ruta es pública: se recuerda el estado para que nadie mantenga despierta la base.
    cerrojo = asyncio.Lock()
    ultima: tuple[float, bool] | None = None

    async def estado_de_la_base() -> bool:
        nonlocal ultima
        async with cerrojo:
            if ultima is None or reloj() - ultima[0] >= vigencia_s:
                ultima = (reloj(), await comprobar_base())
            return ultima[1]

    async def salud(_: Request) -> JSONResponse:
        # Sin tocar la base: el latido externo no debe gastar las horas de cómputo de Neon.
        return JSONResponse({"estado": "ok"})

    async def salud_base(_: Request) -> JSONResponse:
        if await estado_de_la_base():
            return JSONResponse({"estado": "ok"})
        return JSONResponse({"estado": "sin_base"}, status_code=503)

    async def inicio(_: Request) -> HTMLResponse:
        return HTMLResponse(INICIO)

    async def privacidad(_: Request) -> HTMLResponse:
        return HTMLResponse(PRIVACIDAD)

    rutas = [
        Route("/", inicio),
        Route("/privacidad", privacidad),
        Route("/salud", salud),
        Route("/salud/base", salud_base),
    ]
    if telegram is not None:
        rutas.append(Route("/telegram", _entrada(*telegram), methods=["POST"]))
    return Starlette(routes=[*rutas, *externas], lifespan=ciclo_de_vida)


def _entrada(
    secreto: str, atender: Callable[[object], Awaitable[None]]
) -> Callable[[Request], Awaitable[Response]]:
    async def recibir(pedido: Request) -> Response:
        recibido = pedido.headers.get("x-telegram-bot-api-secret-token", "")
        if not hmac.compare_digest(recibido.encode(), secreto.encode()):
            return Response(status_code=403)
        try:
            datos = await pedido.json()
        except ValueError:
            return Response()  # repetirlo no lo arreglaría
        # Se responde bien solo tras registrar; si falla, Telegram reenvía (DK-02).
        await atender(datos)
        return Response()

    return recibir
