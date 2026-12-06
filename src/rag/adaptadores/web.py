"""Servidor web mínimo: señales de vida (C09)."""

import asyncio
import time
from collections.abc import Awaitable, Callable

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


def crear_app(
    comprobar_base: Callable[[], Awaitable[bool]],
    reloj: Callable[[], float] = time.monotonic,
    vigencia_s: float = 900,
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

    return Starlette(routes=[Route("/salud", salud), Route("/salud/base", salud_base)])
