"""El permiso que Google y Box dan desde su propia página (ADR-052).

La aplicación (ID y secreto) la registra quien instala: el sistema no trae una propia.
"""

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx

from rag.puertos.cuenta import ErrorDeCuenta

# proveedor -> (página de permiso, canje, lo que hay que pedir de más)
SITIOS = {
    "google": (
        "https://accounts.google.com/o/oauth2/v2/auth",
        "https://oauth2.googleapis.com/token",
        {
            "scope": "https://www.googleapis.com/auth/drive.file",  # solo lo que este sistema crea
            "access_type": "offline",
            "prompt": "consent",
        },
    ),
    "box": (
        "https://account.box.com/api/oauth2/authorize",
        "https://api.box.com/oauth2/token",
        {},
    ),
}


class AutorizadorWeb:
    def __init__(self, cliente: httpx.AsyncClient | None = None) -> None:
        self._cliente = cliente

    def direccion(self, proveedor: str, cliente: str, vuelta: str, estado: str) -> str:
        pagina, _, extra = SITIOS[proveedor]
        datos = {
            "client_id": cliente,
            "redirect_uri": vuelta,
            "response_type": "code",
            "state": estado,
            **extra,
        }
        return f"{pagina}?{urlencode(datos)}"

    async def canjear(
        self, proveedor: str, cliente: str, secreto: str, codigo: str, vuelta: str
    ) -> str:
        """El permiso como lo guarda rclone; ningún error repite lo recibido (RNF-32)."""
        datos = {
            "grant_type": "authorization_code",
            "code": codigo,
            "client_id": cliente,
            "client_secret": secreto,
            "redirect_uri": vuelta,
        }
        try:
            if self._cliente:
                respuesta = await self._cliente.post(SITIOS[proveedor][1], data=datos)
            else:
                async with httpx.AsyncClient(timeout=30) as propio:
                    respuesta = await propio.post(SITIOS[proveedor][1], data=datos)
            respuesta.raise_for_status()
            dado = respuesta.json()
            vence = datetime.now(UTC) + timedelta(seconds=int(dado.get("expires_in", 3600)))
            token = {
                "access_token": str(dado["access_token"]),
                "token_type": "bearer",
                "refresh_token": str(dado["refresh_token"]),
                "expiry": vence.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ErrorDeCuenta(f"permiso: {type(error).__name__}") from None
        return json.dumps(token, separators=(",", ":"))
