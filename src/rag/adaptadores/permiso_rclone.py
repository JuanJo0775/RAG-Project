"""El permiso de Box sin crear una aplicación, pidiéndolo con «rclone authorize» (ADR-054).

rclone usa la suya, que solo vuelve a 127.0.0.1: la persona pega aquí la dirección en la que
quedó su navegador y el servidor se la entrega a rclone, que está escuchando.
"""

import asyncio
import re
import subprocess
import threading
from urllib.parse import urlsplit

import httpx

from rag.puertos.cuenta import ErrorDeCuenta

# Siempre el mismo equipo: lo que pega la persona nunca decide a dónde se llama.
# HTTP a propósito: rclone solo escucha así y la conexión no sale de este servidor.
ENLACE = re.compile(r"http://127\.0\.0\.1:\d+/auth\?state=[\w\-]+")  # NOSONAR (S5332)
ARRANQUE_S = 20
RESPUESTA_S = 40
VIGENCIA_S = 600


class PermisoDeRclone:
    def __init__(self, orden: list[str]) -> None:
        self._orden = orden
        self._proceso: subprocess.Popen[str] | None = None
        self._salida: list[str] = []
        self._lector: threading.Thread | None = None
        self._plazo: threading.Timer | None = None
        self._base = ""

    async def pedir(self) -> str:
        """La dirección del proveedor donde se concede el acceso."""
        self.cerrar()  # uno a la vez: rclone escucha siempre en el mismo puerto
        enlace = await asyncio.to_thread(self._arrancar)
        try:
            async with httpx.AsyncClient(timeout=ARRANQUE_S, trust_env=False) as cliente:
                destino = str((await cliente.get(enlace)).headers.get("location", ""))
        except httpx.HTTPError:
            destino = ""
        if not destino.startswith("https://"):
            self.cerrar()
            raise ErrorDeCuenta("rclone no dio la dirección del permiso")
        partes = urlsplit(enlace)
        self._base = f"{partes.scheme}://{partes.netloc}/"
        return destino

    async def entregar(self, codigo: str, estado: str) -> str:
        """Lo que imprime rclone al canjear; contiene el permiso: no se anota (RNF-32)."""
        if self._proceso is None or self._proceso.poll() is not None:
            raise ErrorDeCuenta("no hay un permiso pendiente")
        try:
            async with httpx.AsyncClient(timeout=RESPUESTA_S, trust_env=False) as cliente:
                await cliente.get(self._base, params={"code": codigo, "state": estado})
            return await asyncio.to_thread(self._recoger)
        except httpx.HTTPError as error:
            raise ErrorDeCuenta("rclone no respondió") from error
        finally:
            self.cerrar()

    def cerrar(self) -> None:
        if self._plazo:
            self._plazo.cancel()
        if self._proceso and self._proceso.poll() is None:
            self._proceso.kill()
            self._proceso.wait()
        self._proceso = self._plazo = None

    def _arrancar(self) -> str:
        try:
            proceso = subprocess.Popen(  # noqa: S603 - sin shell y sin datos de la persona
                self._orden,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as error:
            raise ErrorDeCuenta("no se pudo ejecutar rclone") from error
        self._proceso, self._salida = proceso, []
        listo = threading.Event()
        hallado: list[str] = []

        def leer() -> None:
            assert proceso.stdout is not None  # noqa: S101 - se pidió con PIPE
            with proceso.stdout:
                for linea in proceso.stdout:
                    self._salida.append(linea)
                    if not hallado and (enlace := ENLACE.search(linea)):
                        hallado.append(enlace.group(0))
                        listo.set()
            listo.set()  # terminó sin dar el enlace

        self._lector = threading.Thread(target=leer, daemon=True)
        self._lector.start()
        self._plazo = threading.Timer(VIGENCIA_S, proceso.kill)
        self._plazo.daemon = True
        self._plazo.start()
        if not listo.wait(ARRANQUE_S) or not hallado:
            self.cerrar()
            raise ErrorDeCuenta("rclone no dio el enlace")
        return hallado[0]

    def _recoger(self) -> str:
        proceso, lector = self._proceso, self._lector
        assert proceso is not None and lector is not None  # noqa: S101 - lo comprobó quien llama
        try:
            codigo = proceso.wait(RESPUESTA_S)
        except subprocess.TimeoutExpired as error:
            raise ErrorDeCuenta("rclone no terminó") from error
        lector.join(RESPUESTA_S)
        if codigo:
            raise ErrorDeCuenta(f"rclone salió con {codigo}")
        return "".join(self._salida)
