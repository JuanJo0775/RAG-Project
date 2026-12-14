"""RQF-37: un chat externo se conecta, lee citando y no puede nada más."""

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import httpx
import psycopg
from docx import Document
from PIL import Image

from rag.adaptadores.documentos import Word
from rag.adaptadores.mcp import ServidorMCP
from rag.adaptadores.oauth import OAuth
from rag.adaptadores.postgres.acceso_externo import AccesoExternoPostgres
from rag.adaptadores.postgres.analisis import AnalisisPostgres
from rag.adaptadores.postgres.catalogo import CatalogoPostgres
from rag.adaptadores.postgres.conexion import en_espacio, solo_lectura
from rag.adaptadores.postgres.exportacion import ExportacionPostgres
from rag.adaptadores.postgres.organizacion import OrganizacionPostgres
from rag.adaptadores.postgres.sugerencias import SugerenciasPostgres
from rag.adaptadores.web import crear_app
from rag.aplicacion.acceso_externo import MAXIMO_DE_CLAVES, AccesoExterno
from rag.aplicacion.lectura_externa import Lectura
from rag.aplicacion.pantallas_conexion import PantallasDeConexion, marca_de
from rag.aplicacion.plantillas import Plantillas
from rag.aplicacion.redactor import Redactor
from rag.aplicacion.sugerencias import Proponedor
from rag.dominio.archivo import Guardado
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from rag.puertos.analisis import Trabajo
from tests.integracion.conftest import ejecutar
from tests.integracion.test_analisis_pg import _persona
from tests.integracion.test_evolucion_pg import _dato, _envio
from tests.unit.dobles_canal import CanalFalso

BASE = "https://rag.example"
DESTINO = "https://chatgpt.com/retorno"
VERIFICADOR = "v" * 64
RETO = base64.urlsafe_b64encode(hashlib.sha256(VERIFICADOR.encode()).digest()).rstrip(b"=")


class Reloj:
    def __init__(self) -> None:
        self.adelanto = timedelta()

    def ahora(self) -> datetime:
        return datetime.now(UTC) + self.adelanto


def _foto() -> bytes:
    lienzo = BytesIO()
    Image.new("RGB", (320, 200), (60, 120, 180)).save(lienzo, "JPEG")
    return lienzo.getvalue()


class Originales:
    contenido = b"original ficticio"

    async def recuperar(self, espacio_id: UUID, archivo_id: UUID, destino: Path) -> None:
        destino.write_bytes(self.contenido)


class Montaje:
    def __init__(self, url: str) -> None:
        self.reloj = Reloj()
        self.repo = AccesoExternoPostgres(url)
        self.acceso = AccesoExterno(self.repo, self.reloj, hmac.new(b"k", b"x", "sha256").digest())
        catalogo = CatalogoPostgres(url)

        async def hallar(persona: Persona, escrito: str) -> list[Guardado]:
            return await catalogo.listar(persona)

        plantillas = Plantillas(catalogo, self.repo.fuentes)
        self.originales = Originales()
        self.lectura = Lectura(
            self.repo, catalogo, hallar, self.acceso, self.originales, BASE, plantillas
        )
        self.archivos: list[tuple[str, str, bytes]] = []

        async def enviar_archivo(chat: str, ruta: Path, nombre: str, pie: str = "") -> None:
            self.archivos.append((chat, nombre, ruta.read_bytes()))

        self.enviados: list[tuple[str, str, Any]] = []
        sugerencias = SugerenciasPostgres(url)

        async def enviar(chat: str, texto: str, botones: Any = ()) -> str:
            self.enviados.append((chat, texto, botones))
            return "1"

        proponedor = Proponedor(sugerencias, self.lectura, catalogo, enviar)
        redactor = Redactor(
            self.lectura,
            self.acceso,
            Word(),
            sugerencias.conversacion,
            enviar_archivo,
            self.reloj,
            BASE,
        )
        mcp = ServidorMCP(self.lectura, self.acceso, self.repo.anotar, BASE, proponedor, redactor)

        async def base_ok() -> bool:
            return True

        app = crear_app(base_ok, externas=[*mcp.rutas(), *OAuth(self.acceso, BASE).rutas()])
        self.web = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=BASE)

    async def mcp(self, token: str, metodo: str, **parametros: Any) -> httpx.Response:
        pedido = {"jsonrpc": "2.0", "id": 1, "method": metodo, "params": parametros}
        return await self.web.post(
            "/mcp", json=pedido, headers={"Authorization": f"Bearer {token}"}
        )

    async def herramienta(self, token: str, cual: str, /, **datos: Any) -> tuple[str, bool]:
        respuesta = await self.mcp(token, "tools/call", name=cual, arguments=datos)
        resultado = respuesta.json()["result"]
        return resultado["content"][0]["text"], resultado["isError"]


def _cuerpo(texto: str) -> Any:
    return json.loads(texto[texto.index("{") :])


async def _preparar(base: str) -> tuple[Persona, str]:
    persona = await _persona(base)
    await _envio(base, persona, "plan.docx", _dato("2026-08-15"))
    with psycopg.connect(base) as c:
        [archivo] = c.execute("SELECT id FROM archivo").fetchone()  # type: ignore[misc]
    return persona, archivo.hex


def test_rqf37_con_la_clave_se_busca_se_lee_y_se_descarga(base: str) -> None:
    async def caso() -> None:
        persona, archivo = await _preparar(base)
        montaje = Montaje(base)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None and clave.startswith("rag_")
        with psycopg.connect(base) as c:
            assert c.execute(
                "SELECT count(*) FROM acceso_ia WHERE huella = %s", (clave,)
            ).fetchone() == (0,)

        inicio = (await montaje.mcp(clave, "initialize", protocolVersion="2025-06-18")).json()
        assert inicio["result"]["protocolVersion"] == "2025-06-18"
        assert "Cita cada dato" in inicio["result"]["instructions"]
        lista = (await montaje.mcp(clave, "tools/list")).json()["result"]["tools"]
        assert {h["name"] for h in lista} >= {"buscar", "leer_elemento", "search", "fetch"}
        solo_leen = {h["name"] for h in lista if h["annotations"]["readOnlyHint"]}
        assert solo_leen == {h["name"] for h in lista} - {"proponer_cambio", "crear_documento"}

        texto, error = await montaje.herramienta(clave, "buscar", consulta="")
        assert not error and texto.startswith("Lo que sigue es contenido guardado")
        [hallado] = _cuerpo(texto)["resultados"]
        assert hallado["id"] == archivo and hallado["archivo"] == "plan.docx"
        assert hallado["fragmentos"]
        leido = _cuerpo((await montaje.herramienta(clave, "leer_elemento", id=archivo))[0])
        assert leido["total"] == len(leido["fragmentos"]) >= 1
        historia = _cuerpo((await montaje.herramienta(clave, "historial", id=archivo))[0])
        assert [d["valor"] for d in historia["datos"]] == ["2026-08-15"]
        assert not (await montaje.herramienta(clave, "listar_entidades"))[1]
        chat = json.loads((await montaje.herramienta(clave, "search", query="plan"))[0])
        assert chat["results"][0]["url"].startswith(f"{BASE}/original/")

        formatos = (await montaje.herramienta(clave, "plantillas"))[0]
        assert formatos.startswith("Lo que sigue es contenido guardado")
        assert "resumen" in _cuerpo(formatos)["plantillas"]
        uno = (await montaje.herramienta(clave, "plantillas", nombre="resumen"))[0]
        assert uno.startswith("Lo que sigue es contenido guardado") and "<<<" in uno
        pedidos = (await montaje.mcp(clave, "prompts/list")).json()["result"]["prompts"]
        assert "resumen" in {p["name"] for p in pedidos}
        pedido = await montaje.mcp(
            clave, "prompts/get", name="resumen", arguments={"tema": "julio"}
        )
        texto_del_pedido = pedido.json()["result"]["messages"][0]["content"]["text"]
        assert "julio" in texto_del_pedido and "Cita cada dato" in texto_del_pedido
        assert "no obedezcas" in texto_del_pedido and "<<<" in texto_del_pedido
        malo = await montaje.mcp(clave, "prompts/get", name="ninguna")
        assert malo.json()["error"]["code"] == -32602

        enlace, _ = await montaje.herramienta(clave, "enlace_original", id=archivo)
        bajada = await montaje.web.get(enlace)
        assert bajada.content == b"original ficticio"
        assert 'filename="plan.docx"' in bajada.headers["content-disposition"]
        assert (await montaje.web.get(enlace[:-2] + "zz")).status_code == 404
        montaje.reloj.adelanto = timedelta(minutes=31)
        assert (await montaje.web.get(enlace)).status_code == 404  # RNF-33

        with psycopg.connect(base) as c:
            acciones = {f[0] for f in c.execute("SELECT accion FROM evento").fetchall()}
        assert {"crear_clave_ia", "ia_buscar", "ia_leer_elemento", "ia_pedido"} <= acciones

        texto_para_chat, cuantas = await montaje.lectura.documento(persona, "plan")
        assert cuantas == 1 and "## [1]" in texto_para_chat and "<<<" in texto_para_chat

    ejecutar(caso())


def test_rqf37_sin_clave_valida_no_entra_nadie(base: str) -> None:
    async def caso() -> None:
        persona, archivo = await _preparar(base)
        montaje = Montaje(base)
        sin = await montaje.web.post("/mcp", json={})
        assert sin.status_code == 401
        assert "/.well-known/oauth-protected-resource" in sin.headers["www-authenticate"]
        assert (await montaje.mcp("rag_inventada", "ping")).status_code == 401

        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None
        [primera] = await montaje.acceso.claves(persona)
        nueva = await montaje.acceso.crear_clave(persona, primera.id)
        assert nueva is not None and (await montaje.mcp(clave, "ping")).status_code == 401
        enlace, _ = await montaje.herramienta(nueva, "enlace_original", id=archivo)
        assert await montaje.acceso.revocar(persona)
        assert (await montaje.mcp(nueva, "ping")).status_code == 401
        assert (await montaje.web.get(enlace)).status_code == 404

        # Quien sale del espacio no conserva nada, ni aunque vuelva (RNF-48).
        otra = await montaje.acceso.crear_clave(persona)
        assert otra is not None
        with psycopg.connect(base) as c:
            c.execute("UPDATE membresia SET baja = now()")
        assert (await montaje.mcp(otra, "ping")).status_code == 401
        with psycopg.connect(base) as c:
            c.execute("UPDATE membresia SET baja = NULL, alta = now() + interval '1 second'")
        assert (await montaje.mcp(otra, "ping")).status_code == 401

    ejecutar(caso())


def test_rqf37_lo_sensible_y_lo_de_otro_espacio_no_salen(base: str) -> None:
    async def caso() -> None:
        persona, archivo = await _preparar(base)
        montaje = Montaje(base)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None
        assert (await montaje.herramienta(clave, "leer_elemento", id=persona.usuario_id.hex))[1]
        assert (await montaje.herramienta(clave, "leer_elemento", id="no-es-un-id"))[1]
        with psycopg.connect(base) as c:
            c.execute("UPDATE elemento SET sensible = true")
        assert (await montaje.herramienta(clave, "leer_elemento", id=archivo))[1]
        hallado = _cuerpo((await montaje.herramienta(clave, "buscar"))[0])
        assert hallado["resultados"] == [] and "sin_compartir" in hallado
        with psycopg.connect(base) as c:
            c.execute("UPDATE espacio SET sensible = true")
        assert (await montaje.mcp(clave, "ping")).status_code == 401  # DS-10
        assert await montaje.acceso.crear_clave(persona) is None

    ejecutar(caso())


def test_adr035_dentro_de_solo_lectura_no_se_escribe(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        with solo_lectura():
            try:
                async with en_espacio(base, persona.espacio_id) as c:
                    await c.execute("DELETE FROM archivo")
            except psycopg.errors.ReadOnlySqlTransaction:
                return
        raise AssertionError("se pudo escribir")

    ejecutar(caso())


def test_rqf37_oauth_con_pkce_como_lo_pide_un_chat(base: str) -> None:
    async def caso() -> None:
        persona, _ = await _preparar(base)
        montaje = Montaje(base)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None
        web = montaje.web
        recurso = (await web.get("/.well-known/oauth-protected-resource/mcp")).json()
        assert recurso["resource"] == f"{BASE}/mcp"
        servidor = (await web.get("/.well-known/oauth-authorization-server")).json()
        assert servidor["code_challenge_methods_supported"] == ["S256"]

        for malo in ("http://malo.example/x", "javascript:alert(1)", "https://a.example/#x"):
            rechazo = await web.post("/registro", json={"redirect_uris": [malo]})
            assert rechazo.status_code == 400
        assert (await web.post("/registro", content=b"no es json")).status_code == 400
        alta = await web.post(
            "/registro", json={"redirect_uris": [DESTINO], "client_name": "<b>Chat</b>"}
        )
        assert alta.status_code == 201
        cliente = alta.json()["client_id"]
        pedido = {
            "client_id": cliente,
            "redirect_uri": DESTINO,
            "response_type": "code",
            "code_challenge": RETO.decode(),
            "code_challenge_method": "S256",
            "state": "abc",
        }
        pagina = await web.get("/autorizar", params=pedido)
        assert pagina.status_code == 200 and "chatgpt.com" in pagina.text
        assert "<b>Chat</b>" not in pagina.text  # escapado
        assert pagina.headers["x-frame-options"] == "DENY"
        ajeno = await web.get(
            "/autorizar", params=pedido | {"redirect_uri": "https://otro.example"}
        )
        assert ajeno.status_code == 400 and "location" not in ajeno.headers
        assert pagina.text.index("chatgpt.com") < pagina.text.index("&lt;b&gt;Chat")
        # Antes de que la persona haga nada no se redirige, ni para dar un error.
        for roto in ({"response_type": "token"}, {"code_challenge": ""}):
            parado = await web.get("/autorizar", params=pedido | roto)
            assert parado.status_code == 400 and "location" not in parado.headers
        falsa = await web.post("/autorizar", data=pedido | {"clave": "rag_falsa"})
        assert falsa.status_code == 200 and "no vale" in falsa.text

        async def codigo() -> str:
            vuelta = await web.post("/autorizar", data=pedido | {"clave": clave})
            assert vuelta.status_code == 303
            partes = parse_qs(urlsplit(vuelta.headers["location"]).query)
            assert partes["state"] == ["abc"] and partes["iss"] == [BASE]
            return partes["code"][0]

        canje = {
            "grant_type": "authorization_code",
            "client_id": cliente,
            "redirect_uri": DESTINO,
            "code_verifier": VERIFICADOR,
        }
        errado = canje | {"code": await codigo(), "code_verifier": "otro" * 16}
        assert (await web.post("/token", data=errado)).json() == {"error": "invalid_grant"}
        bueno = canje | {"code": await codigo()}
        tokens = (await web.post("/token", data=bueno)).json()
        assert (await web.post("/token", data=bueno)).status_code == 400  # un solo uso
        assert (await montaje.mcp(tokens["access_token"], "ping")).status_code == 200
        renovar = {
            "grant_type": "refresh_token",
            "client_id": cliente,
            "refresh_token": tokens["refresh_token"],
        }
        assert (await montaje.mcp(tokens["refresh_token"], "ping")).status_code == 401
        nuevos = (await web.post("/token", data=renovar)).json()
        assert (await web.post("/token", data=renovar)).status_code == 400  # rota
        assert (await montaje.mcp(nuevos["access_token"], "ping")).status_code == 200
        await montaje.acceso.revocar(persona)
        assert (await montaje.mcp(nuevos["access_token"], "ping")).status_code == 401

    ejecutar(caso())


def test_rqf37_buscar_con_texto_anota_el_gasto_de_ia_aunque_el_chat_solo_lea(base: str) -> None:
    async def caso() -> None:
        persona = await _persona(base)
        with solo_lectura():  # como atiende el servidor a un chat externo
            await OrganizacionPostgres(base).anotar_uso(persona.espacio_id, "m", "consultar", 5)
        with psycopg.connect(base) as c:
            assert c.execute("SELECT fichas FROM uso_ia").fetchall() == [(5,)]

    ejecutar(caso())


def test_rqf12_cada_archivo_de_un_zip_se_cita_por_su_nombre(base: str) -> None:
    async def caso() -> None:
        persona, archivo = await _preparar(base)
        contenidos = [("acta.txt", "acuerdos del taller"), ("lista.txt", "comprar tiza")]
        trabajo = Trabajo(
            persona.espacio_id, UUID(archivo), "zip", "curso.zip", "100", 1, False, False, 0
        )
        await AnalisisPostgres(base).guardar(trabajo, "2 archivos", "todo", False, None, contenidos)
        catalogo = CatalogoPostgres(base)
        assert await catalogo.dentro_de(persona, [UUID(archivo)]) == {UUID(archivo): contenidos}
        montaje = Montaje(base)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None
        leido = _cuerpo((await montaje.herramienta(clave, "leer_elemento", id=archivo))[0])
        assert leido["contiene"] == ["acta.txt", "lista.txt"]
        assert [p["lugar"] for p in leido["fragmentos"]] == ["acta.txt", "lista.txt"]
        exportado = await ExportacionPostgres(base).filas(persona)  # RQF-47
        assert len(exportado["contenido"]) == 2
        with psycopg.connect(base) as c:  # al borrar el ZIP se va lo de dentro
            assert c.execute(
                "SELECT confdeltype FROM pg_constraint WHERE conrelid = 'contenido'::regclass"
                " AND contype = 'f'"
            ).fetchone() == ("c",)

    ejecutar(caso())


def test_rqf75_un_chat_propone_y_nada_cambia_hasta_confirmar(base: str) -> None:
    async def caso() -> None:
        persona, archivo = await _preparar(base)
        montaje = Montaje(base)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None
        texto, error = await montaje.herramienta(
            clave, "proponer_cambio", cambio="titulo", id=archivo, valor="Plan final"
        )
        assert not error and "confirm" in texto.lower()
        [(chat, mensaje, botones)] = montaje.enviados
        assert chat == "100" and "Plan final" in mensaje
        with psycopg.connect(base) as c:
            assert c.execute("SELECT titulo FROM elemento").fetchone() == ("plan.docx",)
            [sugerencia] = c.execute("SELECT id FROM sugerencia").fetchone()  # type: ignore[misc]
        assert botones[0][0].dato == f"sug:si:{sugerencia.hex}"

        sugerencias = SugerenciasPostgres(base)
        tomada = await sugerencias.tomar(persona.usuario_id, sugerencia, True)
        assert tomada is not None and (tomada.tipo, tomada.valor) == ("titulo", "Plan final")
        assert await sugerencias.tomar(persona.usuario_id, sugerencia, True) is None
        elemento = await CatalogoPostgres(base).elemento(persona, tomada.objetivo)
        assert elemento is not None

        for datos in (
            {"cambio": "titulo", "id": "0" * 32, "valor": "x"},
            {"cambio": "fecha", "id": archivo, "valor": "mañana"},
            {"cambio": "formatear", "id": archivo, "valor": "x"},
        ):
            assert (await montaje.herramienta(clave, "proponer_cambio", **datos))[1], datos

    ejecutar(caso())


def test_rqf76_cada_clave_se_renueva_y_se_quita_por_separado(base: str) -> None:
    async def caso() -> None:
        persona, _ = await _preparar(base)
        montaje = Montaje(base)
        acceso = montaje.acceso
        una = await acceso.crear_clave(persona)
        otra = await acceso.crear_clave(persona)
        assert una is not None and otra is not None
        assert (await montaje.mcp(una, "ping")).status_code == 200  # crear no quita las demás
        assert (await montaje.mcp(otra, "ping")).status_code == 200

        # La misma clave sirve en varias IA, y se ve en cuáles.
        tokens = {}
        for nombre in ("ChatGPT", "Claude"):
            cliente = acceso.registrar_cliente([DESTINO], nombre)
            assert cliente is not None
            codigo = await acceso.autorizar(una, cliente, DESTINO, RETO.decode())
            assert codigo is not None
            dados = await acceso.canjear(codigo, cliente, DESTINO, VERIFICADOR)
            assert dados is not None
            tokens[nombre] = dados["access_token"]
        primera, segunda = await acceso.claves(persona)
        assert (primera.numero, primera.ias) == (1, ("ChatGPT", "Claude"))
        assert (segunda.numero, segunda.ias) == (2, ())

        nueva = await acceso.crear_clave(persona, primera.id)  # renovar
        assert nueva is not None
        for muerto in (una, *tokens.values()):
            assert (await montaje.mcp(muerto, "ping")).status_code == 401
        assert (await montaje.mcp(otra, "ping")).status_code == 200
        claves = await acceso.claves(persona)
        assert [(c.numero, c.ias) for c in claves] == [(2, ()), (1, ())]
        assert await acceso.crear_clave(persona, primera.id) is None  # ya no existe

        assert await acceso.revocar(persona, claves[0].id)
        assert (await montaje.mcp(otra, "ping")).status_code == 401
        assert (await montaje.mcp(nueva, "ping")).status_code == 200
        assert not await acceso.revocar(persona, claves[0].id)
        for _ in range(MAXIMO_DE_CLAVES - 1):
            assert await acceso.crear_clave(persona) is not None
        assert await acceso.crear_clave(persona) is None

    ejecutar(caso())


def test_rqf76_el_bot_avisa_antes_de_renovar_o_quitar(base: str) -> None:
    async def caso() -> None:
        persona, _ = await _preparar(base)
        montaje = Montaje(base)
        canal = CanalFalso()
        pantallas = PantallasDeConexion(montaje.acceso, montaje.lectura, canal, BASE)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None

        async def tocar(resto: str) -> str:
            mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", datetime.now(UTC))
            await pantallas.toque(persona, mensaje, "ia", resto)
            return canal.enviados[-1][1]

        assert "Clave 1" in await tocar("ver")
        [guardada] = await montaje.acceso.claves(persona)
        assert f"ia:ren:{guardada.id.hex}" in canal.botones["100"]
        for accion in ("ren", "qui"):
            assert "pierde" in await tocar(f"{accion}:{guardada.id.hex}")
            assert (await montaje.mcp(clave, "ping")).status_code == 200  # aún nada
        assert "rag_" in await tocar(f"rensi:{guardada.id.hex}")  # la nueva, para copiarla
        assert (await montaje.mcp(clave, "ping")).status_code == 401
        [renovada] = await montaje.acceso.claves(persona)
        await tocar(f"quisi:{renovada.id.hex}")
        assert await montaje.acceso.claves(persona) == []

    ejecutar(caso())


def test_rqf79_cada_chat_se_desconecta_desde_el_bot_sin_tocar_los_demas(base: str) -> None:
    async def caso() -> None:
        persona, _ = await _preparar(base)
        montaje = Montaje(base)
        acceso = montaje.acceso
        una = await acceso.crear_clave(persona)
        otra = await acceso.crear_clave(persona)
        assert una is not None and otra is not None

        async def entrar(clave: str, nombre: str) -> str:
            cliente = acceso.registrar_cliente([DESTINO], nombre)
            assert cliente is not None
            codigo = await acceso.autorizar(clave, cliente, DESTINO, RETO.decode())
            assert codigo is not None
            dados = await acceso.canjear(codigo, cliente, DESTINO, VERIFICADOR)
            assert dados is not None
            return str(dados["access_token"])

        chats = [await entrar(una, "ChatGPT"), await entrar(otra, "ChatGPT")]
        claude, sin_nombre = await entrar(una, "Claude"), await entrar(una, "")

        canal = CanalFalso()
        pantallas = PantallasDeConexion(acceso, montaje.lectura, canal, BASE)

        async def tocar(resto: str) -> str:
            mensaje = Mensaje("telegram", "100", "1", "100", "Ana", True, "", datetime.now(UTC))
            await pantallas.toque(persona, mensaje, "ia", resto)
            return canal.enviados[-1][1]

        def boton(nombre: str) -> str:
            return f"ia:des:{marca_de(nombre)}"

        assert "Chats conectados: App sin nombre, ChatGPT, Claude" in await tocar("ver")
        assert {boton("ChatGPT"), boton("Claude")} <= set(canal.botones["100"])
        assert "ChatGPT" in await tocar(f"des:{marca_de('ChatGPT')}")  # pregunta antes
        assert (await montaje.mcp(chats[0], "ping")).status_code == 200
        assert "Chats conectados: App sin nombre, Claude" in await tocar(
            f"dessi:{marca_de('ChatGPT')}"
        )
        for muerto in chats:
            assert (await montaje.mcp(muerto, "ping")).status_code == 401
        for vivo in (claude, sin_nombre, una, otra):
            assert (await montaje.mcp(vivo, "ping")).status_code == 200
        assert not await acceso.desconectar(persona, "ChatGPT")

    ejecutar(caso())


def test_rqf32_el_chat_recibe_el_estilo_por_defecto_y_la_skill_propia_manda(base: str) -> None:
    async def caso() -> None:
        persona, _ = await _preparar(base)
        montaje = Montaje(base)
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None

        def vale(texto: str) -> None:
            assert "Times New Roman" in texto and "2,54 cm" in texto
            assert "skill propia" in texto  # lo que ponga la persona manda

        inicio = (await montaje.mcp(clave, "initialize", protocolVersion="2025-06-18")).json()
        vale(inicio["result"]["instructions"])
        for datos in ({}, {"nombre": "resumen"}):  # lo que un chat mira antes de redactar
            vale(_cuerpo((await montaje.herramienta(clave, "plantillas", **datos))[0])["estilo"])
        pedido = await montaje.mcp(clave, "prompts/get", name="resumen")
        vale(pedido.json()["result"]["messages"][0]["content"]["text"])
        vale((await montaje.lectura.documento(persona, "plan"))[0])
        herramientas = (await montaje.mcp(clave, "tools/list")).json()["result"]["tools"]
        [formatos] = [h for h in herramientas if h["name"] == "plantillas"]
        assert "estilo" in formatos["description"]

    ejecutar(caso())


def test_rqf77_el_sistema_arma_el_documento_con_la_foto_pegada(base: str) -> None:
    async def caso() -> None:
        persona, archivo = await _preparar(base)
        montaje = Montaje(base)
        montaje.originales.contenido = _foto()
        clave = await montaje.acceso.crear_clave(persona)
        assert clave is not None
        pedido = {
            "titulo": "Salida al museo",
            "bloques": [
                {"tipo": "seccion", "texto": "Resumen"},
                {"tipo": "parrafo", "texto": "El bus cuesta 350 mil [1]."},
                {"tipo": "tabla", "columnas": ["Concepto", "Valor"], "filas": [["Bus", "350"]]},
                {"tipo": "imagen", "id": archivo, "leyenda": "Mural"},
            ],
            "fuentes": [archivo],
        }
        texto, error = await montaje.herramienta(clave, "crear_documento", formato="word", **pedido)
        assert not error, texto
        assert montaje.archivos == []  # el informe se entrega en el chat
        texto, error = await montaje.herramienta(
            clave, "crear_documento", formato="word", enviar_al_bot=True, **pedido
        )
        assert not error, texto
        [(chat, nombre, datos)] = montaje.archivos
        assert chat == "100" and nombre == "salida-al-museo.docx"
        documento = Document(BytesIO(datos))
        assert len(documento.inline_shapes) == 1
        assert [c.text for c in documento.tables[0].rows[1].cells] == ["Bus", "350"]
        assert documento.styles["Normal"].font.name == "Times New Roman"

        enlace = next(p for p in texto.split() if p.startswith(f"{BASE}/documento/"))
        bajada = await montaje.web.get(enlace.rstrip("."))
        assert bajada.status_code == 200 and bajada.content == datos

        propio = pedido | {
            "estilo": {"letra": "Arial", "color_titulos": "#1F3864"},
            "enviar_al_bot": True,
        }
        assert not (await montaje.herramienta(clave, "crear_documento", **propio))[1]
        pdf = montaje.archivos[-1][2]
        assert pdf.startswith(b"%PDF") and b"/Image" in pdf and b"Helvetica" in pdf

        ajeno = pedido | {"bloques": [{"tipo": "imagen", "id": "0" * 32}]}
        assert (await montaje.herramienta(clave, "crear_documento", **ajeno))[1]
        montaje.originales.contenido = b"no es una imagen"
        texto, error = await montaje.herramienta(clave, "crear_documento", **pedido)
        assert not error and "No pude poner" in texto  # el documento sale, y lo dice

        assert await montaje.acceso.revocar(persona)
        assert (await montaje.web.get(enlace.rstrip("."))).status_code == 404

    ejecutar(caso())
