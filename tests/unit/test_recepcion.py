"""RQF-01, RQF-09, RQF-15, RQF-38, RQF-39, RQF-40, RQF-49: quién entra y qué se le responde."""

import asyncio
import itertools

from rag.aplicacion.recepcion import MAXIMO_BYTES, Recepcion
from rag.dominio.mensaje import Adjunto, Mensaje
from tests.unit.dobles_canal import (
    BandejaDeEntradaFalsa,
    CanalFalso,
    DirectorioFalso,
    RelojFalso,
)

ADMIN = "100"
_ids = itertools.count(1)


class Escena:
    def __init__(self) -> None:
        self.canal = CanalFalso()
        self.directorio = DirectorioFalso()
        self.bandeja = BandejaDeEntradaFalsa()
        self.reloj = RelojFalso()
        self.recepcion = Recepcion(self.directorio, self.bandeja, self.canal, self.reloj, ADMIN)

    def mensaje(
        self,
        remitente: str,
        texto: str = "",
        *adjuntos: Adjunto,
        privado: bool = True,
        id_: str = "",
    ) -> Mensaje:
        return Mensaje(
            "telegram",
            remitente,
            id_ or str(next(_ids)),
            remitente,
            f"persona {remitente}",
            privado,
            texto,
            self.reloj.ahora(),
            adjuntos,
        )

    def enviar(self, remitente: str, texto: str = "", *adjuntos: Adjunto, **mas: object) -> bool:
        mensaje = self.mensaje(remitente, texto, *adjuntos, **mas)  # type: ignore[arg-type]
        return asyncio.run(self.recepcion.atender(mensaje))

    def invitar(self) -> str:
        self.enviar(ADMIN, "/invitar")
        return self.canal.textos(ADMIN)[-1].split("/start ")[1].split()[0]


def foto(tamano: int = 10) -> Adjunto:
    return Adjunto("foto", "ref-1", "foto.jpg", tamano, True)


def test_rqf15_el_primer_start_del_administrador_pide_solo_el_proposito() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    assert "para qué" in escena.canal.textos(ADMIN)[-1].lower()
    escena.enviar(ADMIN, "Evidencias de mi curso")
    assert escena.directorio.personas[ADMIN].proposito == "Evidencias de mi curso"


def test_rqf38_un_desconocido_no_recibe_respuesta_ni_se_guarda_su_contenido() -> None:
    escena = Escena()
    assert escena.enviar("999", "hola", foto()) is False
    assert escena.canal.enviados == []
    assert escena.bandeja.recibidos == {}
    assert escena.directorio.desconocidos == ["999"]


def test_un_grupo_se_ignora_aunque_escriba_el_administrador() -> None:
    escena = Escena()
    assert escena.enviar(ADMIN, "/start", privado=False) is False
    assert escena.canal.enviados == []
    assert escena.directorio.personas == {}


def test_rqf39_la_invitacion_sirve_una_sola_vez_y_avisa_al_administrador() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    codigo = escena.invitar()
    escena.enviar("200", f"/start {codigo}")
    assert escena.directorio.personas["200"].rol == "miembro"
    assert "persona 200" in escena.canal.textos(ADMIN)[-1]
    escena.enviar("300", f"/start {codigo}")
    assert "300" not in escena.directorio.personas
    assert "no válido" in escena.canal.textos("300")[-1]


def test_rqf39_el_codigo_vence_a_las_24_horas_y_no_se_guarda_en_claro() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    codigo = escena.invitar()
    assert codigo not in escena.directorio.invitaciones
    escena.reloj.avanzar(hours=24)
    escena.enviar("200", f"/start {codigo}")
    assert "200" not in escena.directorio.personas


def test_rqf40_cinco_codigos_fallidos_bloquean_24_horas() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    for _ in range(5):
        escena.enviar("300", "/start malo")
    codigo = escena.invitar()
    respuestas = len(escena.canal.textos("300"))
    escena.enviar("300", f"/start {codigo}")
    assert "300" not in escena.directorio.personas
    assert len(escena.canal.textos("300")) == respuestas
    escena.reloj.avanzar(hours=25)
    codigo = escena.invitar()
    escena.enviar("300", f"/start {codigo}")
    assert "300" in escena.directorio.personas


def test_rqf39_revocar_deja_de_atender_y_usuarios_los_lista() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar("200", f"/start {escena.invitar()}")
    escena.enviar(ADMIN, "/usuarios")
    assert "200" in escena.canal.textos(ADMIN)[-1]
    escena.enviar(ADMIN, "/revocar 200")
    assert escena.enviar("200", "", foto()) is False


def test_un_miembro_no_puede_administrar() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.enviar("200", f"/start {escena.invitar()}")
    for orden in ("/invitar", f"/revocar {ADMIN}", "/usuarios", "/sensible"):
        escena.enviar("200", orden)
        assert "administrador" in escena.canal.textos("200")[-1]
    assert ADMIN in escena.directorio.personas
    assert escena.directorio.invitaciones == {}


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
    assert "video" in escena.canal.textos(ADMIN)[-1].lower()
    assert escena.enviar(ADMIN, "", foto(MAXIMO_BYTES + 1)) is False
    assert "20 MB" in escena.canal.textos(ADMIN)[-1]
    assert all(pendientes == () for _, pendientes in escena.bandeja.recibidos.values())


def test_rqf49_el_administrador_marca_el_espacio_sensible() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    espacio = escena.directorio.personas[ADMIN].espacio_id
    escena.enviar(ADMIN, "/sensible")
    assert espacio in escena.directorio.sensibles
    escena.enviar(ADMIN, "/sensible no")
    assert espacio not in escena.directorio.sensibles


def test_si_no_se_puede_responder_el_envio_igual_queda_registrado() -> None:
    escena = Escena()
    escena.enviar(ADMIN, "/start")
    escena.canal.caido = True
    assert escena.enviar(ADMIN, "/usuarios") is False
    assert escena.enviar(ADMIN, "", foto()) is True
