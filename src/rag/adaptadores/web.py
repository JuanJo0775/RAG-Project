"""Servidor web mínimo: señales de vida (C09)."""

from collections.abc import Awaitable, Callable

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


def crear_app(comprobar_base: Callable[[], Awaitable[bool]]) -> Starlette:
    async def salud(_: Request) -> JSONResponse:
        # Sin tocar la base: el latido externo no debe gastar las horas de cómputo de Neon.
        return JSONResponse({"estado": "ok"})

    async def salud_base(_: Request) -> JSONResponse:
        if await comprobar_base():
            return JSONResponse({"estado": "ok"})
        return JSONResponse({"estado": "sin_base"}, status_code=503)

    return Starlette(routes=[Route("/salud", salud), Route("/salud/base", salud_base)])
