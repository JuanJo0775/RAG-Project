"""RQF-01, RQF-09, RQF-15, RQF-38 a RQF-40, RQF-44, RQF-49, DS-02: quién entra y qué ve."""

import asyncio
import itertools
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid7

from rag.adaptadores.cifrado import CifradorAesGcm
from rag.adaptadores.postgres.comunes import PERMISOS
from rag.aplicacion import pantallas_conexion
from rag.aplicacion.almacen import Almacen
from rag.aplicacion.conexion_de_cuentas import ConexionDeCuentas
from rag.aplicacion.control import Control
from rag.aplicacion.pantallas import Pantallas
from rag.aplicacion.pantallas_pin import es_destructivo
from rag.aplicacion.recepcion import Recepcion
from rag.aplicacion.retiro_de_cuentas import RetiroDeCuentas
from rag.dominio.archivo import Detalle, Guardado
from rag.dominio.cuota import LIMITE_DEL_CANAL, Limites
from rag.dominio.mensaje import Adjunto, Mensaje
from rag.dominio.persona import ADMINISTRADOR, MIEMBRO, Persona
from tests.unit.dobles import CuentaFalsa, RepositorioFalso, RetiroFalso
from tests.unit.dobles_canal import (
    AdministracionFalsa,
    BandejaDeEntradaFalsa,
    CanalFalso,
    CatalogoFalso,
    CorreccionesDeSugerencias,
    DirectorioFalso,
    EspaciosFalso,
    PapeleraFalsa,
    PinesFalso,
    RelojFalso,
    SegundoPasoFalso,
    SesionesFalso,
    SugerenciasFalsas,
    TemasFalso,
)

ADMIN = "100"
CLAVE = bytes(range(32))
_ids = itertools.count(1)


class Escena:
    def __init__(self, analiza: bool = False, con_conexion: bool = False) -> None:
        self.canal = CanalFalso()
        self.directorio = DirectorioFalso()
        self.bandeja = BandejaDeEntradaFalsa()
        self.catalogo = CatalogoFalso()
        self.reloj = RelojFalso()
        self.espacios = EspaciosFalso(self.directorio)
        self.administracion = AdministracionFalsa(self.directorio, self.espacios)
        self.segundo_paso = SegundoPasoFalso()
        self.sesiones = SesionesFalso()
        self.cuentas = [
            CuentaFalsa("rag-gmail", "google", 15 * 10**9, 10**9),
            CuentaFalsa("rag-mega", "mega", 20 * 10**9, 10**9),
        ]
        self.repositorio = RepositorioFalso()
        self.despertares: list[str] = []
        self.pines = PinesFalso()
        self.almacen = Almacen(self.cuentas, CifradorAesGcm(bytes(32)), self.repositorio)
        self.al_recibir: list[str] = []
        self.papelera = PapeleraFalsa(self.catalogo)
        self.temas = TemasFalso(self.catalogo)
        self.sugerencias = SugerenciasFalsas()
        self.correcciones = CorreccionesDeSugerencias()
        pantallas = Pantallas(
            self.directorio,
            self.catalogo,
            self.almacen,
            self.cuentas,
            self.repositorio,
            self.canal,
            self.reloj,
            espacios=self.espacios,
            analiza=analiza,
            pines=self.pines,
            papelera=self.papelera,
            temas=self.temas,
            bandeja=self.bandeja,
            sugerencias=(self.sugerencias, self.correcciones),  # type: ignore[arg-type]
            despertar=lambda: self.despertares.append("mantenimiento"),
            control=Control(
                self.segundo_paso,
                self.sesiones,
                self.canal,
                self.reloj,
                CLAVE,
                self.administracion,
                self.cuentas,
                pines=self.pines,
                retiro=(
                    RetiroDeCuentas(
                        self.cuentas,  # type: ignore[arg-type]
                        self.almacen,
                        RetiroFalso(self.repositorio),
                        RetiroFalso(self.repositorio),
                        None,  # type: ignore[arg-type]  # aquí solo se pide salir
                    )
                    if con_conexion
                    else None
                ),
                conexion=(
                    ConexionDeCuentas(
                        None,  # type: ignore[arg-type]  # aquí solo se pide el enlace
                        self.cuentas,
                        self.reloj,
                        "https://rag.test",
                        None,  # type: ignore[arg-type]
                    )
                    if con_conexion
                    else None
                ),
            ),
        )
        pantallas.al_recibir = lambda: self.al_recibir.append("guardado")
        self.pantallas = pantallas
        self.recepcion = Recepcion(
            self.directorio,
            self.bandeja,
            self.canal,
            self.reloj,
            ADMIN,
            pantallas,
            self.administracion,
        )

    def enviar(
        self,
        remitente: str,
        texto: str = "",
        *adjuntos: Adjunto,
        privado: bool = True,
        id_: str = "",
        toque: str = "",
    ) -> bool:
        mensaje = Mensaje(
            "telegram",
            remitente,
            id_ or str(next(_ids)),
            remitente,
            f"persona {remitente}",
            privado,
            "" if toque else texto,
            self.reloj.ahora(),
            adjuntos,
            toque=f"t{next(_ids)}" if toque else "",  # único, como en Telegram
            dato=toque,
        )
        return asyncio.run(self.recepcion.atender(mensaje))

    def tocar(self, remitente: str, dato: str, id_: str = "") -> None:
        self.enviar(remitente, toque=dato, id_=id_)

    def ultimo(self, remitente: str) -> str:
        return self.canal.pantalla(remitente)[-1]

    def abrir_control(self) -> None:
        """La administración con la sesión de Control abierta (el código se prueba aparte)."""
        self.enviar(ADMIN, "/start")
        usuario = self.directorio.personas[ADMIN].usuario_id
        self.sesiones.modos[usuario] = ("control", self.reloj.ahora() + timedelta(minutes=15))

    def invitar(self) -> str:
        """Un código para que entre una persona nueva, pedido desde Control."""
        self.abrir_control()
        self.tocar(ADMIN, "ctl:inv")
        self.tocar(ADMIN, "ctl:si:inv")
        return self.ultimo(ADMIN).split("start=")[1].split()[0]

    def con_miembro(self) -> Escena:
        """«200» entra como persona nueva y después el espacio de ADMIN se comparte con él."""
        self.enviar("200", f"/start {self.invitar()}")
        self.tocar(ADMIN, "esp:inv")
        self.tocar(ADMIN, "esp:inv_si")
        self.enviar("200", f"/start {self.ultimo(ADMIN).split('start=')[1].split()[0]}")
        self.enviar("200", "/start")  # su menú, ya como miembro
        return self

    def espacio(self) -> object:
        return self.directorio.espacios[self.directorio.personas[ADMIN].espacio_id]


def foto(tamano: int = 10) -> Adjunto:
    return Adjunto("foto", "ref-1", "foto.jpg", tamano, True)


def test_rqf15_el_proposito_se_confirma_antes_de_guardarlo() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    assert "para qué" in escena.ultimo(ADMIN).lower()
    escena.enviar(ADMIN, "Hola")
    assert "¿Guardo «Hola»" in escena.ultimo(ADMIN)
    assert escena.espacio().proposito is None  # type: ignore[attr-defined]
    escena.tocar(ADMIN, "prop_otro")
    escena.enviar(ADMIN, "Evidencias de mi curso")
    escena.tocar(ADMIN, "prop_si")
    assert escena.espacio().proposito == "Evidencias de mi curso"  # type: ignore[attr-defined]
    escena.enviar(ADMIN, "otra cosa")
    assert "No encontré nada con «otra cosa»" in escena.ultimo(ADMIN)


def test_el_proposito_se_puede_dejar_para_despues_y_cambiar_en_ajustes() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    assert escena.espacio().borrador is None  # type: ignore[attr-defined]
    escena.tocar(ADMIN, "prop")
    escena.enviar(ADMIN, "Nuevo propósito")
    escena.tocar(ADMIN, "prop_si")
    assert escena.espacio().proposito == "Nuevo propósito"  # type: ignore[attr-defined]


def test_rqf53_cada_rol_ve_su_menu() -> None:
    escena = Escena().con_miembro()
    escena.enviar("400", f"/start {escena.invitar()}")  # una persona nueva: dueña de su espacio
    assert escena.canal.menus[ADMIN] == [
        "📥 Guardar",
        "📁 Mis archivos",
        "📊 Estado",
        "📂 Espacios",
        "👥 Compartir",
        "⚙️ Ajustes",
        "🛠 Control",  # solo la administración del sistema
    ]
    assert escena.canal.menus["400"] == [
        "📥 Guardar",
        "📁 Mis archivos",
        "📊 Estado",
        "📂 Espacios",
        "👥 Compartir",
        "⚙️ Ajustes",
    ]
    assert escena.canal.menus["200"] == [
        "📥 Guardar",
        "📁 Mis archivos",
        "📊 Estado",
        "📂 Espacios",
        "❓ Ayuda",
    ]


def test_rqf53_al_cambiar_de_espacio_el_menu_sigue_al_rol() -> None:
    escena = Escena().con_miembro()
    propio = escena.espacios._de(escena.directorio.personas["200"])[0].espacio_id
    escena.tocar("200", f"esp:act:{propio.hex}")  # vuelve a su espacio: ahí es dueño
    assert "👥 Compartir" in escena.canal.menus["200"]
    escena.tocar("200", f"esp:act:{escena.directorio.personas[ADMIN].espacio_id.hex}")
    assert "👥 Compartir" not in escena.canal.menus["200"]


def test_doble_copia_solo_si_el_usuario_la_permite() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.espacios.doble = False
    escena.tocar(ADMIN, "copias")
    assert escena.canal.botones[ADMIN] == ["copias:1", "aj"]
    escena.tocar(ADMIN, "copias:2")
    assert "no te permite" in escena.ultimo(ADMIN)
    assert escena.espacio().copias is None  # type: ignore[attr-defined]
    escena.espacios.doble = True
    escena.tocar(ADMIN, "copias")
    assert escena.canal.botones[ADMIN] == ["copias:1", "copias:2", "aj"]


def test_rqf61_copias_habla_del_espacio_de_la_persona_no_del_total_de_las_nubes() -> None:
    escena = Escena()  # las nubes suman 35 GB; el espacio de la persona es de 5 GB
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "copias")
    assert "unos 5 GB" in escena.ultimo(ADMIN) and "unos 2,5 GB" in escena.ultimo(ADMIN)
    assert "35" not in escena.ultimo(ADMIN)


def test_estado_muestra_uso_y_con_doble_copia_lo_que_cabe() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "📊 Estado")
    assert "💾 0 GB de 5 GB" in escena.ultimo(ADMIN)
    assert "doble copia" not in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "copias:2")
    escena.enviar(ADMIN, "📊 Estado")
    assert "unos 2,5 GB" in escena.ultimo(ADMIN)


def test_rqf38_un_desconocido_no_recibe_nada_ni_tocando_botones() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    antes = len(escena.canal.enviados)
    assert escena.enviar("999", "hola", foto()) is False
    escena.tocar("999", "inv")
    escena.tocar("999", "copias:2")
    assert len(escena.canal.enviados) == antes
    assert escena.administracion.invitaciones == {}
    assert "999" not in escena.directorio.personas
    assert all(m.remitente != "999" for m, _ in escena.bandeja.recibidos.values())


def test_un_grupo_se_ignora_aunque_escriba_el_administrador() -> None:
    escena = Escena()
    assert escena.enviar(ADMIN, "/start", privado=False) is False
    assert escena.canal.enviados == []
    assert escena.directorio.personas == {}


def test_ds02_un_miembro_no_administra_ni_con_ordenes_ni_con_botones() -> None:
    escena = Escena().con_miembro()
    intentos = ["/invitar", f"/revocar {ADMIN}", "/usuarios", "/sensible", "👥 Compartir"]
    for orden in [*intentos, "⚙️ Ajustes"]:
        escena.enviar("200", orden)
        assert "administración" in escena.ultimo("200")
    for dato in ("inv", "per", "sens:1", "copias:2", "prop", "prop_si", f"quitar_si:{ADMIN}"):
        escena.tocar("200", dato)
        assert "administración" in escena.ultimo("200")
    espacio = escena.espacio()
    assert (espacio.sensible, espacio.copias) == (False, None)  # type: ignore[attr-defined]
    assert ADMIN in escena.directorio.personas
    assert escena.administracion.invitaciones == {}


def test_rqf39_invitar_con_enlace_de_un_solo_uso_y_avisar() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    codigo = escena.invitar()
    assert codigo not in escena.administracion.invitaciones  # solo se guarda su huella
    escena.enviar("200", f"/start {codigo}")
    assert escena.directorio.personas["200"].rol == "administrador"  # dueño de su espacio
    assert "persona 200" in escena.ultimo(ADMIN)
    escena.enviar("300", f"/start {codigo}")
    assert "300" not in escena.directorio.personas
    assert "no válida" in escena.ultimo("300")


def test_rqf39_la_invitacion_vence_a_las_24_horas() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    codigo = escena.invitar()
    escena.reloj.avanzar(hours=24)
    escena.enviar("200", f"/start {codigo}")
    assert "200" not in escena.directorio.personas


def test_rqf40_cinco_fallos_bloquean_y_se_avisa_a_la_administracion() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    for _ in range(5):
        escena.enviar("300", "/start malo")
    assert "bloqueado" in escena.ultimo(ADMIN) and "300" in escena.ultimo(ADMIN)
    codigo = escena.invitar()
    respuestas = len(escena.canal.textos("300"))
    escena.enviar("300", f"/start {codigo}")
    assert "300" not in escena.directorio.personas
    assert len(escena.canal.textos("300")) == respuestas


def test_rqf39_quitar_pide_confirmacion_y_corta_los_botones() -> None:
    escena = Escena().con_miembro()
    escena.tocar(ADMIN, "per")
    assert "persona 200" in escena.ultimo(ADMIN)
    assert "quitar:200" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "quitar:200")
    assert "200" in escena.directorio.personas
    escena.tocar(ADMIN, "quitar_si:200")
    assert "200" not in escena.directorio.personas
    antes = len(escena.canal.textos("200"))
    escena.tocar("200", "arch:t:0")
    assert escena.enviar("200", "", foto()) is False
    assert len(escena.canal.textos("200")) == antes


def test_rqf49_y_copias_se_eligen_en_ajustes() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "⚙️ Ajustes")
    assert "Simple" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "copias")
    assert "unos 5 GB" in escena.ultimo(ADMIN) and "unos 2,5 GB" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "copias:2")
    escena.tocar(ADMIN, "sens:1")
    espacio = escena.espacio()
    assert (espacio.copias, espacio.sensible) == (2, True)  # type: ignore[attr-defined]
    escena.tocar(ADMIN, "copias:7")
    assert escena.espacio().copias == 2  # type: ignore[attr-defined]


def _guardado(nombre: str, tipo: str = "documento") -> Guardado:
    return Guardado(uuid7(), nombre, tipo, RelojFalso().ahora(), "Ana")


def _ver(escena: Escena, quien: str) -> list[str]:
    return [b for b in escena.canal.botones[quien] if b.startswith("ver:")]


def _muchos(escena: Escena, cuantos: int) -> list[Guardado]:
    """«cuantos» documentos y una foto en el espacio de ADMIN, y uno ajeno en otro."""
    espacio = escena.directorio.personas[ADMIN].espacio_id
    nombres = [*(f"doc{n}.pdf" for n in range(cuantos)), "playa.JPG"]
    propios = [  # cada uno un minuto después del anterior
        replace(_guardado(nombre), fecha=escena.reloj.ahora() + timedelta(minutes=n))
        for n, nombre in enumerate(nombres)
    ]
    escena.catalogo.guardados[espacio] = propios
    escena.catalogo.guardados[uuid7()] = [_guardado("ajeno.pdf")]
    return propios


def test_rqf28_mis_archivos_resume_y_no_enumera() -> None:
    escena = Escena().con_miembro()
    _muchos(escena, 200)
    escena.enviar("200", "📁 Mis archivos")
    assert "Mis archivos · 201" in escena.ultimo("200")
    assert "🖼 1 foto · 📄 200 documentos" in escena.ultimo("200")
    assert "🎧" not in escena.ultimo("200") and "Escribe lo que buscas" in escena.ultimo("200")
    assert escena.canal.botones["200"] == ["arc:rec", "arc:meses:0", "arc:temas:0"]


def test_rqf26_recientes_muestra_los_cinco_ultimos_sin_llenar_el_chat() -> None:
    escena = Escena().con_miembro()
    propios = _muchos(escena, 7)
    escena.enviar("200", "📁 Mis archivos")
    escena.tocar("200", "arc:rec")
    assert len(_ver(escena, "200")) == 5
    assert _ver(escena, "200")[0] == f"ver:{propios[-1].archivo_id.hex}"
    assert "arc:res" in escena.canal.botones["200"]
    assert "Lo último" in escena.canal.editados[-1][1]


def test_rqf26_por_mes_agrupa_y_pagina_dentro_del_mes() -> None:
    escena = Escena().con_miembro()
    _muchos(escena, 7)
    escena.tocar("200", "arc:meses:0")
    mes = next(b for b in escena.canal.botones["200"] if b.startswith("arc:mes:"))
    escena.tocar("200", mes)
    assert len(_ver(escena, "200")) == 5 and "· 8" in escena.ultimo("200")
    siguiente = f"{mes.rsplit(':', 1)[0]}:1"
    assert siguiente in escena.canal.botones["200"]
    escena.tocar("200", siguiente)
    assert len(_ver(escena, "200")) == 3
    for raro in ("arc:mes:no:0", "arc:mes:2026-07:x", "arc:meses:-1", "arc:otra"):
        escena.tocar("200", raro)  # datos que no son nuestros: no rompen nada


def test_rqf24_escribir_busca_en_su_espacio_y_nada_mas() -> None:
    escena = Escena().con_miembro()
    propios = _muchos(escena, 12)
    escena.enviar("200", "playa")
    assert _ver(escena, "200") == [f"ver:{propios[-1].archivo_id.hex}"]
    escena.enviar("200", "doc")
    assert len(_ver(escena, "200")) == 5 and "12 resultados" in escena.ultimo("200")
    escena.enviar("200", "ajeno")
    assert "No encontré nada con «ajeno»" in escena.ultimo("200") and not _ver(escena, "200")
    escena.enviar("200", "<b>x</b>")
    assert "<b>x" not in escena.ultimo("200")


def test_el_boton_ver_del_aviso_y_los_botones_viejos_siguen_sirviendo() -> None:
    escena = Escena().con_miembro()
    _muchos(escena, 2)
    editados = len(escena.canal.editados)
    escena.tocar("200", "arch:t:0")  # «📁 Ver» de «✅ Guardado»: no pisa el aviso
    assert len(_ver(escena, "200")) == 3 and len(escena.canal.editados) == editados
    escena.tocar("200", "pag:f:0")  # una lista que ya estaba en el chat
    assert "Mis archivos · 3" in escena.ultimo("200")


def test_recuperar_devuelve_el_original_y_rechaza_lo_ajeno(tmp_path: Path) -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    espacio = escena.directorio.personas[ADMIN].espacio_id
    (tmp_path / "o").write_bytes(b"acta ficticia")
    archivo = asyncio.run(escena.almacen.conservar(espacio, tmp_path / "o", "x"))
    escena.catalogo.guardados[espacio] = [
        Guardado(archivo.id, "acta.pdf", "documento", escena.reloj.ahora(), "Ana")
    ]
    escena.tocar(ADMIN, f"orig:{archivo.id.hex}")
    assert escena.canal.entregados == [(ADMIN, "acta.pdf", b"acta ficticia")]
    for dato in (f"ver:{uuid7().hex}", "ver:no-es-un-id", "arch:z:x", "pag:t:-1", "nada"):
        escena.tocar(ADMIN, dato)
    assert len(escena.canal.entregados) == 1


def test_estado_muestra_las_nubes_solo_a_la_administracion() -> None:
    escena = Escena().con_miembro()
    escena.catalogo.en_espera = 2
    escena.enviar(ADMIN, "📊 Estado")
    assert "Gmail" in escena.ultimo(ADMIN) and "2 pendientes" in escena.ultimo(ADMIN)
    escena.enviar("200", "/estado")
    assert "Gmail" not in escena.ultimo("200") and "pendientes" in escena.ultimo("200")


def test_rqf63_un_dueno_comun_no_ve_las_nubes_de_todo_el_sistema() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    sistema = escena.directorio.personas[ADMIN]
    escena.directorio.personas["300"] = replace(sistema, sistema=False)
    escena.enviar("300", "/estado")
    assert "Gmail" not in escena.ultimo("300") and "☁️" not in escena.ultimo("300")
    escena.enviar(ADMIN, "/estado")
    assert "Gmail" in escena.ultimo(ADMIN)


def test_rqf01_un_mensaje_repetido_no_hace_nada() -> None:
    escena = Escena()
    assert escena.enviar(ADMIN, "", foto(), id_="7") is True
    respuestas = len(escena.canal.enviados)
    assert escena.enviar(ADMIN, "", foto(), id_="7") is False
    assert len(escena.canal.enviados) == respuestas
    assert len(escena.bandeja.recibidos) == 1


def test_rqf09_videos_y_archivos_grandes_se_rechazan_con_aviso() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    assert escena.enviar(ADMIN, "", Adjunto("video", "v", "v.mp4", 10)) is False
    assert "video" in escena.ultimo(ADMIN).lower()
    assert escena.enviar(ADMIN, "", foto(LIMITE_DEL_CANAL + 1)) is False
    assert "20 MB" in escena.ultimo(ADMIN)
    assert all(pendientes == () for _, pendientes in escena.bandeja.recibidos.values())


def test_rqf54_el_rechazo_no_afecta_al_resto_del_mensaje() -> None:
    escena = Escena()
    escena.bandeja.limites = Limites(5 * 10**9, 1, frozenset({"imagen"}), 50 * 1024 * 1024)
    escena.enviar(ADMIN, "/start")
    acta = Adjunto("documento", "ref-2", "acta.pdf", 10)
    assert escena.enviar(ADMIN, "", foto(), acta, id_="9") is True
    _, admitidos = escena.bandeja.recibidos[(ADMIN, "9")]
    assert [a.nombre for a in admitidos] == ["foto.jpg"]
    assert "acta.pdf: ese tipo de archivo no está permitido" in escena.ultimo(ADMIN)


def test_rqf54_el_aviso_de_cuota_dice_el_motivo_y_el_uso() -> None:
    escena = Escena()
    escena.bandeja.limites = Limites(10**9, 1, None, 50 * 1024 * 1024)
    escena.bandeja.ocupado = 995 * 10**6
    escena.enviar(ADMIN, "/start")
    assert escena.enviar(ADMIN, "", foto(10 * 1024 * 1024), id_="9") is False
    assert "foto.jpg: no cabe. Usado" in escena.ultimo(ADMIN)
    assert "GB" in escena.ultimo(ADMIN)


def test_si_no_se_puede_responder_el_envio_igual_queda_registrado() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.canal.caido = True
    assert escena.enviar(ADMIN, "📊 Estado") is False
    assert escena.enviar(ADMIN, "", foto()) is True


def test_rqf61_pasar_a_dos_con_archivos_muestra_el_aviso_y_pide_confirmar() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.directorio.por_ajustar = 3
    escena.tocar(ADMIN, "copias:2")
    assert "doble de espacio" in escena.ultimo(ADMIN) and "3 archivos" in escena.ultimo(ADMIN)
    assert escena.espacio().copias is None  # type: ignore[attr-defined]  # aún no cambió
    assert "copias_si:2" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "copias_si:2")
    assert escena.espacio().copias == 2  # type: ignore[attr-defined]
    assert escena.despertares == ["mantenimiento"]  # que la reposición empiece ya


def test_rqf61_pasar_a_una_avisa_del_riesgo_de_perder_el_archivo() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "copias:2")
    escena.directorio.por_ajustar = 2
    escena.tocar(ADMIN, "copias:1")
    assert "perder" in escena.ultimo(ADMIN) and "2 archivos" in escena.ultimo(ADMIN)
    assert escena.espacio().copias == 2  # type: ignore[attr-defined]
    escena.tocar(ADMIN, "copias_si:1")
    assert escena.espacio().copias == 1  # type: ignore[attr-defined]


def test_rqf61_si_no_cabe_el_doble_lo_dice_y_no_cambia() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.directorio.por_ajustar = 3
    escena.directorio.no_cabe = True
    escena.tocar(ADMIN, "copias_si:2")
    assert "no cabe" in escena.ultimo(ADMIN)
    assert escena.espacio().copias is None  # type: ignore[attr-defined]


def test_rqf61_sin_archivos_el_cambio_vale_de_inmediato() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "copias:2")
    assert escena.espacio().copias == 2  # type: ignore[attr-defined]


def test_rqf62_la_administracion_recibe_un_aviso_cuando_alguien_usa_su_invitacion() -> None:
    escena = Escena()
    escena.enviar("200", f"/start {escena.invitar()}")
    avisos = [t for c, t in escena.canal.enviados if c == ADMIN and "invitación de persona" in t]
    assert len(avisos) == 1 and "200" in avisos[0]


def test_un_aviso_a_la_administracion_que_falla_no_impide_la_entrada() -> None:
    escena = Escena()
    codigo = escena.invitar()
    escena.canal.sin_entrega = {ADMIN}
    escena.enviar("200", f"/start {codigo}")
    assert "200" in escena.directorio.personas


def test_rqf66_estado_muestra_la_barra_de_uso() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "📊 Estado")
    assert "⬜⬜⬜⬜⬜⬜⬜⬜⬜⬜" in escena.ultimo(ADMIN)


def test_rqf66_recibir_un_archivo_marca_escribiendo() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    assert escena.canal.acciones == []
    escena.enviar(ADMIN, "", foto())
    assert escena.canal.acciones == [ADMIN]


def test_rqf66_limpiar_pide_confirmacion_y_avisa_el_limite() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "/limpiar")
    assert "48" in escena.ultimo(ADMIN) and "limpiar_si" in escena.canal.botones[ADMIN]
    assert escena.canal.lotes == []  # todavía no borra nada


def test_rqf66_limpiar_borra_los_anteriores_en_lotes_de_cien() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "limpiar_si", id_="250")
    ids = [i for lote in escena.canal.lotes for i in lote]
    assert all(1 <= i <= 250 for i in ids) and 250 in ids and 1 in ids
    assert all(len(lote) <= 100 for lote in escena.canal.lotes)
    assert len(ids) == len(set(ids)) == 250


def test_rqf66_limpiar_siempre_deja_el_menu_aunque_falle_el_borrado() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.canal.no_borra_en_bloque = True
    escena.canal.menus = {}
    escena.tocar(ADMIN, "limpiar_si", id_="90")
    assert "📊 Estado" in escena.canal.menus[ADMIN]


def test_rqf66_limpiar_no_toca_archivos_y_el_comando_tambien_pregunta() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar(ADMIN, "", foto())
    antes = len(escena.bandeja.recibidos)
    escena.enviar(ADMIN, "/limpiar")
    assert "limpiar_si" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "limpiar_si", id_="90")
    assert len(escena.bandeja.recibidos) >= antes


def test_rqf07_se_busca_por_lo_que_dice_cada_archivo() -> None:
    escena = Escena().con_miembro()
    propios = _muchos(escena, 3)
    escena.catalogo.contenido[propios[0].archivo_id] = Detalle("Sobre presupuestos", "", False)
    escena.enviar("200", "presupuestos")
    assert _ver(escena, "200") == [f"ver:{propios[0].archivo_id.hex}"]


def test_rqf08_abrir_un_audio_ya_borrado_entrega_el_texto(tmp_path: Path) -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    espacio = escena.directorio.personas[ADMIN].espacio_id
    voz = _guardado("voz_1.ogg", "voz")
    escena.catalogo.guardados[espacio] = [voz]
    escena.catalogo.contenido[voz.archivo_id] = Detalle("Nota", "[00:00] <hola> & adiós", True)
    escena.tocar(ADMIN, f"orig:{voz.archivo_id.hex}")
    assert "voz_1.ogg" in escena.ultimo(ADMIN) and "&lt;hola&gt;" in escena.ultimo(ADMIN)
    assert escena.canal.entregados == []
    largo = "palabra " * 900
    escena.catalogo.contenido[voz.archivo_id] = Detalle("Nota", largo, True)
    escena.tocar(ADMIN, f"orig:{voz.archivo_id.hex}")
    assert escena.canal.entregados == [(ADMIN, "voz_1.txt", largo.encode())]


def test_rnf30_la_ayuda_avisa_que_se_analiza_con_ia_solo_si_es_cierto() -> None:
    sin_ia, con_ia = Escena(), Escena(analiza=True)
    for escena in (sin_ia, con_ia):
        escena.enviar(ADMIN, "/ayuda")
    assert "IA de Google" in con_ia.ultimo(ADMIN) and "IA de Google" not in sin_ia.ultimo(ADMIN)
    assert "borro el audio" in con_ia.ultimo(ADMIN)


def test_rqf15_quien_entra_invitado_tambien_dice_para_que_es_su_espacio() -> None:
    escena = Escena()
    escena.enviar("200", f"/start {escena.invitar()}")
    escena.tocar("200", "intro:2")
    escena.enviar("200", "Trabajo")
    assert "para qué" in escena.ultimo("200").lower()
    escena.enviar("200", "Mis clases de cuento")
    assert "¿Guardo «Mis clases de cuento»" in escena.ultimo("200")


def test_rqf12_la_busqueda_dice_que_archivo_de_dentro_del_zip_lo_nombra() -> None:
    escena = Escena().con_miembro()
    propios = _muchos(escena, 3)
    zip_ = propios[0].archivo_id
    escena.catalogo.contenido[zip_] = Detalle("2 archivos", "rúbrica presupuesto", False)
    escena.catalogo.dentro[zip_] = [("notas.txt", "presupuesto"), ("Rúbrica.docx", "criterios")]
    escena.enviar("200", "rubrica")
    assert "📦 Dentro de «" in escena.ultimo("200")
    assert "Rúbrica.docx" in escena.ultimo("200") and "notas.txt" not in escena.ultimo("200")


def test_rqf50_el_miembro_usa_el_espacio_y_solo_la_administracion_depura_y_administra() -> None:
    uso = {"consultar", "incorporar", "corregir", "exportar"}
    assert set(PERMISOS[MIEMBRO]) == uso  # DS-02: seis permisos por espacio
    assert set(PERMISOS[ADMINISTRADOR]) == uso | {"depurar", "administrar"}
    escena = Escena().con_miembro()
    for orden in ("/ajustes", "/invitar", "/personas", "/revocar", "/sensible"):
        escena.enviar("200", orden)
        assert "administración" in escena.ultimo("200"), orden


def test_rqf28_al_tocar_un_archivo_se_ve_su_ficha_y_el_original_se_pide_aparte() -> None:
    escena = Escena().con_miembro()
    propios = _muchos(escena, 1)
    archivo, tema = propios[0].archivo_id, uuid7()
    escena.catalogo.contenido[archivo] = Detalle("Acuerdos del <taller>", "texto", False)
    escena.catalogo.temas_[archivo] = {tema}
    escena.catalogo.llamados[tema] = "Cuento"
    escena.catalogo.dentro[archivo] = [("acta.txt", "a"), ("lista.txt", "b")]
    escena.tocar("200", f"ver:{archivo.hex}")
    ficha = escena.ultimo("200")
    for dicho in ("doc0.pdf", "Acuerdos del &lt;taller&gt;", "Cuento", "acta.txt, lista.txt"):
        assert dicho in ficha, dicho
    assert f"orig:{archivo.hex}" in escena.canal.botones["200"]
    assert escena.canal.entregados == []  # nada se descarga sin pedirlo
    escena.tocar("200", f"orig:{uuid7().hex}")  # uno que no es suyo no existe
    assert escena.canal.entregados == []


def test_rqf70_borrar_un_archivo_lo_manda_a_la_papelera_y_se_recupera() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    propios = _muchos(escena, 1)
    archivo = propios[0].archivo_id
    escena.tocar(ADMIN, f"ver:{archivo.hex}")
    assert f"bor:{archivo.hex}" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, f"bor:{archivo.hex}")
    assert "7 días" in escena.ultimo(ADMIN) and escena.papelera.borrados == {}  # solo pregunta
    escena.tocar(ADMIN, f"borsi:{archivo.hex}")
    assert archivo in escena.papelera.borrados and "papelera" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "pape:ver")
    assert "doc0.pdf" in escena.ultimo(ADMIN)
    assert f"rest:{archivo.hex}" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, f"rest:{archivo.hex}")
    assert escena.papelera.borrados == {} and "Recuperé" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "pape:ver")
    assert "vacía" in escena.ultimo(ADMIN)


def test_rqf70_un_invitado_no_borra_lo_de_otro() -> None:
    escena = Escena().con_miembro()
    propios = _muchos(escena, 1)
    archivo = propios[0].archivo_id
    escena.tocar("200", f"borsi:{archivo.hex}")
    assert escena.papelera.borrados == {} and "lo que tú enviaste" in escena.ultimo("200")
    escena.papelera.enviado_por[archivo] = escena.directorio.personas["200"].usuario_id
    escena.tocar("200", f"borsi:{archivo.hex}")
    assert archivo in escena.papelera.borrados


def _con_dos_temas(escena: Escena) -> tuple[UUID, UUID]:
    propios = _muchos(escena, 2)
    uno, otro = uuid7(), uuid7()
    escena.catalogo.llamados.update({uno: "Tayer", otro: "Curso"})
    escena.catalogo.temas_ = {propios[0].archivo_id: {uno}, propios[1].archivo_id: {otro}}
    return uno, otro


def test_rqf71_un_tema_se_renombra_y_con_el_nombre_de_otro_se_unen() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    uno, otro = _con_dos_temas(escena)
    escena.tocar(ADMIN, f"arc:tema:{uno.hex}:0")
    assert f"tem:{uno.hex}" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, f"tem:{uno.hex}")
    assert "nombre nuevo" in escena.ultimo(ADMIN)
    escena.enviar(ADMIN, "Taller")
    assert escena.catalogo.llamados[uno] == "Taller" and "Taller" in escena.ultimo(ADMIN)

    escena.tocar(ADMIN, f"tem:{uno.hex}")
    escena.enviar(ADMIN, "curso")
    assert "Los uno" in escena.ultimo(ADMIN) and uno in escena.catalogo.llamados  # pregunta antes
    escena.tocar(ADMIN, "temsi")
    assert uno not in escena.catalogo.llamados and "Curso" in escena.ultimo(ADMIN)
    assert all(suyos == {otro} for suyos in escena.catalogo.temas_.values())


def test_rqf71_renombrar_un_tema_se_puede_cancelar() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    uno, _ = _con_dos_temas(escena)
    escena.tocar(ADMIN, f"tem:{uno.hex}")
    escena.tocar(ADMIN, "temno")
    escena.enviar(ADMIN, "doc0")
    assert escena.catalogo.llamados[uno] == "Tayer" and escena.temas.pendientes == {}


def test_rqf72_el_dueno_cambia_el_nombre_del_espacio() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    escena.tocar(ADMIN, "aj")
    assert "esp:renombrar" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "esp:renombrar")
    escena.enviar(ADMIN, "Curso de cuento")
    assert "Curso de cuento" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, "esp:ver")
    assert "Curso de cuento" in escena.ultimo(ADMIN)


def test_rqf15_lo_escrito_con_un_proposito_pendiente_se_puede_buscar() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    _muchos(escena, 1)
    escena.enviar(ADMIN, "doc0")
    assert "prop_buscar" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "prop_buscar")
    assert "doc0" in escena.ultimo(ADMIN) and "resultado" in escena.ultimo(ADMIN)
    assert escena.espacio().borrador is None  # type: ignore[attr-defined]
    assert escena.espacio().proposito is None  # type: ignore[attr-defined]


def test_rqf66_limpiar_no_esta_entre_los_ajustes_del_espacio() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    escena.tocar(ADMIN, "aj")
    assert "limpiar" not in escena.canal.botones[ADMIN]


def test_rqf73_un_archivo_se_marca_sensible_desde_su_ficha() -> None:
    escena = Escena().con_miembro()
    archivo = _muchos(escena, 1)[0].archivo_id
    escena.catalogo.contenido[archivo] = Detalle("Algo", "texto", False)
    escena.tocar("200", f"ver:{archivo.hex}")
    assert f"sel:{archivo.hex}:1" in escena.canal.botones["200"]
    escena.tocar("200", f"sel:{archivo.hex}:1")  # protegerlo puede cualquiera del espacio
    assert escena.catalogo.contenido[archivo].sensible
    assert "Sensible" in escena.ultimo("200")
    assert f"sel:{archivo.hex}:0" not in escena.canal.botones["200"]
    escena.tocar("200", f"sel:{archivo.hex}:0")  # quitar la marca, solo quien creó el espacio
    assert escena.catalogo.contenido[archivo].sensible
    escena.tocar(ADMIN, f"ver:{archivo.hex}")
    escena.tocar(ADMIN, f"sel:{archivo.hex}:0")
    assert not escena.catalogo.contenido[archivo].sensible


def test_rqf72_este_espacio_reune_todo_lo_suyo() -> None:
    escena = Escena().con_miembro()
    escena.tocar(ADMIN, "esp:ver")
    assert "aj" in escena.canal.botones[ADMIN] and "esp:vaciar" not in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, "aj")
    botones = escena.canal.botones[ADMIN]
    for esperado in ("esp:renombrar", "prop", "copias", "esp:tam", "esp:inv", "esp:vaciar"):
        assert esperado in botones, esperado
    assert "pape:ver" in botones and "esp:ver" in botones
    escena.tocar("200", "aj")
    suyos = escena.canal.botones["200"]
    assert "esp:salir" in suyos and "pape:ver" in suyos
    assert not {"prop", "copias", "esp:vaciar", "esp:renombrar"} & set(suyos)


def _con_destino(escena: Escena) -> tuple[UUID, UUID]:
    """El administrador con un segundo espacio, y un archivo en el activo."""
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    escena.tocar(ADMIN, "esp:n:1000000000")
    escena.enviar(ADMIN, "Estudio")
    escena.tocar(ADMIN, "esp:ok")
    persona = escena.directorio.personas[ADMIN]
    primero, nuevo = [r.espacio_id for r in escena.espacios.todos[persona.usuario_id]]
    escena.tocar(ADMIN, f"esp:act:{primero.hex}")
    archivo = _muchos(escena, 1)[0].archivo_id
    escena.catalogo.originales[archivo] = (Adjunto("documento", "ref-7", "doc0.pdf", 10), "nota")
    return archivo, nuevo


def test_rqf74_un_archivo_se_mueve_a_otro_espacio_y_el_de_origen_queda_en_papelera() -> None:
    escena = Escena()
    archivo, destino = _con_destino(escena)
    escena.tocar(ADMIN, f"ver:{archivo.hex}")
    assert f"mov:{archivo.hex}" in escena.canal.botones[ADMIN]
    escena.tocar(ADMIN, f"mov:{archivo.hex}")
    boton = f"mv:{archivo.hex}:{destino.hex[-8:]}"
    assert boton in escena.canal.botones[ADMIN] and escena.papelera.borrados == {}
    escena.tocar(ADMIN, boton)
    assert archivo in escena.papelera.borrados and "Estudio" in escena.ultimo(ADMIN)
    [(mensaje, admitidos)] = [v for v in escena.bandeja.recibidos.values() if v[1]]
    assert (admitidos[0].referencia, mensaje.texto) == ("ref-7", "nota")
    assert escena.al_recibir == ["guardado"]


def test_rqf74_si_el_destino_no_lo_admite_no_se_mueve() -> None:
    escena = Escena()
    archivo, destino = _con_destino(escena)
    escena.bandeja.limites = Limites(1, 1, None, 50 * 1024 * 1024)
    escena.tocar(ADMIN, f"mv:{archivo.hex}:{destino.hex[-8:]}")
    assert escena.papelera.borrados == {} and "No se pudo mover" in escena.ultimo(ADMIN)


def test_rqf74_lo_sensible_no_se_mueve() -> None:
    escena = Escena()
    archivo, destino = _con_destino(escena)
    escena.catalogo.contenido[archivo] = Detalle("x", "y", False, True)
    escena.tocar(ADMIN, f"mv:{archivo.hex}:{destino.hex[-8:]}")
    assert escena.papelera.borrados == {} and "sensible" in escena.ultimo(ADMIN)


def _propuesta(escena: Escena, tipo: str, objetivo: UUID, valor: str = "") -> str:
    """Lo que deja un chat de IA para el administrador, y el final de sus botones."""
    persona = escena.directorio.personas[ADMIN]
    hecha = asyncio.run(escena.sugerencias.proponer(persona, tipo, objetivo, valor))
    assert hecha is not None
    return hecha.hex


def test_rqf75_lo_que_propone_la_ia_solo_se_hace_al_confirmarlo() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.tocar(ADMIN, "prop_luego")
    archivo = _muchos(escena, 1)[0].archivo_id
    id_ = _propuesta(escena, "titulo", archivo, "Acta <final>")
    assert escena.correcciones.hechas == []
    escena.tocar(ADMIN, f"sug:si:{id_}")
    [(elemento, correccion)] = escena.correcciones.hechas
    assert (elemento, correccion.titulo) == (archivo, "Acta <final>")
    assert "Acta &lt;final&gt;" in escena.ultimo(ADMIN)
    escena.tocar(ADMIN, f"sug:si:{id_}")  # dos veces no se hace dos veces
    assert len(escena.correcciones.hechas) == 1

    escena.tocar(ADMIN, f"sug:si:{_propuesta(escena, 'fecha', archivo, '2026-07')}")
    assert escena.correcciones.hechas[-1][1].precision == "mes"
    escena.tocar(ADMIN, f"sug:no:{_propuesta(escena, 'borrar', archivo)}")
    assert escena.papelera.borrados == {} and escena.sugerencias.guardadas == {}
    escena.tocar(ADMIN, f"sug:b:{_propuesta(escena, 'borrar', archivo)}")
    assert archivo in escena.papelera.borrados


def test_rqf75_borrar_propuesto_pide_el_pin() -> None:
    assert es_destructivo("sug:b:abc") and not es_destructivo("sug:si:abc")


def test_rqf72_desde_conectar_una_ia_se_vuelve_a_ajustes() -> None:
    boton = pantallas_conexion._VOLVER
    assert (boton.texto, boton.dato) == ("⬅️ Ajustes", "aj")


def test_rqf25_un_chat_encuentra_por_tema_aunque_no_coincidan_todas_las_palabras() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    persona = escena.directorio.personas[ADMIN]
    mural, acta, camara, otro = (
        _guardado(n) for n in ("mural-museo.jpg", "acta-salida.pdf", "IMG_2040.jpg", "receta.pdf")
    )
    escena.catalogo.guardados[persona.espacio_id] = [mural, acta, camara, otro]

    class PorSentido:
        async def parecidos(self, persona: Persona, texto: str) -> list[UUID]:
            return [camara.archivo_id]  # lo que se ve en la foto habla de eso

    archivos = escena.pantallas._archivos
    archivos._significado = PorSentido()
    hallados = asyncio.run(archivos.hallar_amplio(persona, "salida al museo"))
    nombres = [g.nombre for g in hallados]
    assert set(nombres) == {"mural-museo.jpg", "acta-salida.pdf", "IMG_2040.jpg"}
    assert len(nombres) == 3  # sin repetidos
    assert asyncio.run(archivos.hallar_amplio(persona, "   ")) == []
