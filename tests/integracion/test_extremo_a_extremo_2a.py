"""RQF-63, RQF-65, AC-15: suspender, reactivar, borrar con papelera y depurar de verdad."""

import asyncio
import base64
import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.postgres import sistema
from rag.adaptadores.postgres.archivos import RepositorioPostgres
from rag.adaptadores.postgres.mantenimiento import MantenimientoPostgres
from rag.adaptadores.postgres.segundo_paso import SegundoPasoPostgres
from rag.adaptadores.telegram import secreto_de_webhook
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.mantenimiento import Mantenimiento
from rag.composicion import crear_aplicacion, cuentas_rclone
from rag.config.ajustes import cargar
from rag.dominio import totp
from tests.integracion.conftest import ejecutar
from tests.integracion.test_rclone import ejecutable  # noqa: F401 - fixture
from tests.unit.dobles_canal import RelojFalso

TOKEN = "123:inventado"  # noqa: S105
CLAVE = bytes(32)
SECRETO = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
FOTO = b"\xff\xd8\xff\xe0" + b"foto ficticia " * 100


def test_alba_es_suspendida_reactivada_y_su_espacio_borrado_y_depurado(
    base: str,
    tmp_path: Path,
    ejecutable: Path,  # noqa: F811
) -> None:
    (tmp_path / "uno").mkdir()
    semilla = tmp_path / "rclone.conf"
    semilla.write_text(f"[uno]\ntype = alias\nremote = {(tmp_path / 'uno').as_posix()}\n")
    salida: list[tuple[str, str]] = []

    def telegram(pedido: httpx.Request) -> httpx.Response:
        ruta = pedido.url.path
        if "/file/" in ruta:
            return httpx.Response(200, content=FOTO)
        datos = json.loads(pedido.content) if pedido.content else {}
        if ruta.endswith(("/sendMessage", "/editMessageText")):
            salida.append((str(datos["chat_id"]), datos["text"]))
        resultado = {"file_path": "a", "message_id": 1, "username": "mi_bot"}
        return httpx.Response(200, json={"ok": True, "result": resultado})

    def esperar(cumplido: Callable[[], object]) -> None:
        limite = time.monotonic() + 60
        while not cumplido() and time.monotonic() < limite:
            time.sleep(0.05)

    def textos(chat: str) -> list[str]:
        return [texto for destino, texto in salida if destino == chat]

    ajustes = cargar(
        {
            "RAG_DATABASE_URL": base,
            "RAG_TELEGRAM_TOKEN": TOKEN,
            "RAG_ADMIN_TELEGRAM_ID": "100",
            "RAG_CLAVE_MAESTRA": base64.b64encode(CLAVE).decode(),
            "RAG_RCLONE_CONFIG": str(semilla),
            "RAG_RCLONE": str(ejecutable),
            "RAG_CUENTAS": "uno:uno:1",
            "RAG_URL_PUBLICA": "https://ejemplo.test",
        }
    )
    app = crear_aplicacion(ajustes, httpx.AsyncClient(transport=httpx.MockTransport(telegram)))
    cabeceras = {"x-telegram-bot-api-secret-token": secreto_de_webhook(TOKEN)}
    contador = iter(range(1, 1000))

    def objetos_en_la_nube() -> list[Path]:
        return [p for p in (tmp_path / "uno").rglob("*") if p.is_file()]

    with TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}) as cliente:

        def enviar(chat: str, **contenido: Any) -> None:
            n = next(contador)
            cuerpo = {
                "message_id": n,
                "date": int(datetime.now(UTC).timestamp()),
                "chat": {"id": int(chat), "type": "private"},
                "from": {"id": int(chat), "first_name": f"P{chat}"},
                **contenido,
            }
            respuesta = cliente.post(
                "/telegram", json={"update_id": n, "message": cuerpo}, headers=cabeceras
            )
            assert respuesta.status_code == 200

        def tocar(chat: str, dato: str) -> None:
            n = next(contador)
            toque = {
                "id": f"t{n}",
                "from": {"id": int(chat), "first_name": f"P{chat}"},
                "data": dato,
                "message": {
                    "message_id": n,
                    "date": 1,
                    "chat": {"id": int(chat), "type": "private"},
                },
            }
            cuerpo = {"update_id": n, "callback_query": toque}
            assert cliente.post("/telegram", json=cuerpo, headers=cabeceras).status_code == 200

        # La administración entra a Control e invita a Alba.
        enviar("100", text="/start")
        usuario = ejecutar(sistema.usuario_de(base, "telegram", "100"))
        assert usuario is not None
        ejecutar(SegundoPasoPostgres(base, CLAVE).guardar(usuario, SECRETO, []))
        enviar("100", text="🛠 Control")
        enviar("100", text=totp.codigo(SECRETO, totp.paso_de(datetime.now(UTC))))
        esperar(lambda: any("🛠 Control" in t for t in textos("100")[-1:]))
        tocar("100", "ctl:inv")
        tocar("100", "ctl:si:inv")
        esperar(lambda: any("start=" in t for t in textos("100")))
        codigo = re.search(r"start=(\S+)", next(t for t in textos("100") if "start=" in t))
        assert codigo is not None
        enviar("400", text=f"/start {codigo.group(1)}")
        esperar(lambda: any("Hola" in t for t in textos("400")))
        alba = ejecutar(sistema.usuario_de(base, "telegram", "400"))
        assert alba is not None

        # Alba crea «Proyecto» y guarda una foto ahí.
        tocar("400", "esp:tam")  # su espacio tiene toda la asignación: lo reduce para hacer sitio
        tocar("400", f"esp:t:{2 * 10**9}")
        esperar(lambda: any("2 GB" in t for t in textos("400")))
        tocar("400", "esp:nuevo")
        tocar("400", f"esp:n:{10**9}")
        esperar(lambda: any("¿Cómo se llamará?" in t for t in textos("400")))
        enviar("400", text="Proyecto")
        esperar(lambda: any("Creé «Proyecto»" in t for t in textos("400")))
        assert any("Creé «Proyecto»" in t for t in textos("400")), textos("400")[-3:]
        enviar("400", photo=[{"file_id": "f", "file_size": len(FOTO)}])
        esperar(lambda: any("Guardado: 1 foto" in t for t in textos("400")))
        esperar(lambda: len(objetos_en_la_nube()) == 1)
        assert len(objetos_en_la_nube()) == 1

        # Suspendida: no responde nada. Reactivada: vuelve a responder (RQF-63).
        tocar("100", f"ctl:x:{alba.hex}:s")
        tocar("100", f"ctl:si:x:{alba.hex}:s")
        esperar(lambda: any("suspend" in t.lower() for t in textos("100")))
        antes = len(textos("400"))
        enviar("400", text="📊 Estado")
        time.sleep(0.5)
        assert len(textos("400")) == antes
        tocar("100", f"ctl:x:{alba.hex}:a")
        tocar("100", f"ctl:si:x:{alba.hex}:a")
        esperar(lambda: "(activo)" in textos("100")[-1])  # el webhook procesa en segundo plano
        enviar("400", text="📊 Estado")
        esperar(lambda: any("📁" in t for t in textos("400")[antes:]))
        assert any("📁" in t for t in textos("400")[antes:]), textos("400")[antes:]

        # Alba borra «Proyecto»: va a la papelera; lo recupera; lo vuelve a borrar (RQF-65).
        ids = ejecutar(_ids(base))
        proyecto = ids["Proyecto"] if "Proyecto" in ids else pytest.fail(str(ids))
        tocar("400", f"esp:act:{proyecto.hex}")  # suspender le cortó la sesión: vuelve a elegirlo
        esperar(lambda: "«Proyecto»" in textos("400")[-1])
        tocar("400", "esp:borrar")
        esperar(lambda: "nombre exacto" in textos("400")[-1])  # el webhook va en segundo plano
        enviar("400", text="Proyecto")
        esperar(lambda: ejecutar(_estado(base, proyecto)) == "en_papelera")
        assert ejecutar(_estado(base, proyecto)) == "en_papelera"
        assert len(objetos_en_la_nube()) == 1  # todavía no se borra nada de las nubes
        tocar("400", f"esp:rec:{proyecto.hex}")
        esperar(lambda: ejecutar(_estado(base, proyecto)) == "activo")
        vistos = len(textos("400"))
        tocar("400", f"esp:act:{proyecto.hex}")
        esperar(lambda: any("Ahora trabajas" in t for t in textos("400")[vistos:]))
        vistos = len(textos("400"))
        tocar("400", "esp:borrar")
        esperar(lambda: any("nombre exacto" in t for t in textos("400")[vistos:]))
        enviar("400", text="Proyecto")
        esperar(lambda: ejecutar(_estado(base, proyecto)) == "en_papelera")
        assert ejecutar(_estado(base, proyecto)) == "en_papelera"

    # Con el reloj 8 días adelante, el mantenimiento depura: nubes primero, filas después.
    reloj = RelojFalso()
    reloj.hora = datetime.now(UTC) + timedelta(days=8)
    cuentas = cuentas_rclone(ajustes.recepcion.almacen, semilla)  # type: ignore[union-attr]
    repositorio = RepositorioPostgres(base)
    almacen = Almacen(cuentas, CifradorAesGcm(CLAVE), repositorio)
    servicio = Mantenimiento(MantenimientoPostgres(base), cuentas, reloj, almacen, repositorio)
    assert ejecutar(servicio.depurar()) == 1
    assert objetos_en_la_nube() == []
    assert ejecutar(_estado(base, proyecto)) is None


async def _ids(base: str) -> dict[str, Any]:
    filas = await sistema._todas(base, "SELECT nombre, id FROM espacio")  # noqa: SLF001
    return {str(nombre): id_ for nombre, id_ in filas}


async def _estado(base: str, espacio_id: Any) -> str | None:
    fila = await sistema._una(  # noqa: SLF001
        base, "SELECT estado FROM espacio WHERE id = %s", (espacio_id,)
    )
    return str(fila[0]) if fila else None
