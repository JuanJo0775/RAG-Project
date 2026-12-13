"""RQF-28, RNF-09: lo encontrado junto en un ZIP completo; con más de 30, resumen y pregunta."""

import asyncio
import zipfile
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid7

from rag.aplicacion.almacen import NoRecuperable
from rag.aplicacion.pantallas_archivos import PantallasDeArchivos
from rag.aplicacion.pantallas_paquete import PantallasDePaquete
from rag.dominio.archivo import Detalle, Guardado
from rag.dominio.mensaje import Mensaje
from rag.dominio.persona import Persona
from tests.unit.dobles_canal import CanalFalso, CatalogoFalso, RelojFalso

PERSONA = Persona(uuid7(), uuid7(), "administrador")


def _guardado(nombre: str) -> Guardado:
    return Guardado(uuid7(), nombre, "documento", datetime(2026, 7, 1, 12, tzinfo=UTC), "Ana")


class Originales:
    def __init__(self, *rotos: UUID) -> None:
        self.rotos = set(rotos)

    async def recuperar(self, espacio_id: UUID, archivo_id: UUID, destino: Path) -> None:
        if archivo_id in self.rotos:
            raise NoRecuperable("sin copia")
        destino.write_bytes(archivo_id.bytes)


def _mensaje(texto: str = "") -> Mensaje:
    return Mensaje("telegram", "100", "1", "100", "Ana", True, texto, datetime.now(UTC))


def _montar(
    *guardados: Guardado, originales: Originales | None = None, tope: int = 10**7
) -> tuple[PantallasDeArchivos, PantallasDePaquete, CatalogoFalso, CanalFalso]:
    catalogo, canal = CatalogoFalso(), CanalFalso()
    catalogo.guardados[PERSONA.espacio_id] = list(guardados)
    paquete = PantallasDePaquete(catalogo, originales or Originales(), canal, tope)
    archivos = PantallasDeArchivos(catalogo, canal, RelojFalso(), paquete=paquete)
    return archivos, paquete, catalogo, canal


def _pedir_todo(*guardados: Guardado, **opciones: object) -> tuple[CatalogoFalso, CanalFalso]:
    archivos, paquete, catalogo, canal = _montar(*guardados, **opciones)  # type: ignore[arg-type]
    asyncio.run(archivos.buscar(PERSONA, _mensaje(), "documentos"))
    dato = next(b for b in canal.botones["100"] if b.startswith("zip:"))
    accion, _, resto = dato.partition(":")
    asyncio.run(paquete.toque(PERSONA, _mensaje(), accion, resto))
    return catalogo, canal


def _nombres(contenido: bytes) -> list[str]:
    with zipfile.ZipFile(BytesIO(contenido)) as z:
        return z.namelist()


def test_rqf28_varios_se_entregan_en_un_zip_con_indice() -> None:
    notas = [_guardado(f"doc{n}.pdf") for n in range(7)]
    catalogo, canal = _pedir_todo(*notas)
    [(_, nombre, contenido)] = canal.entregados
    assert nombre.endswith(".zip")
    assert len(_nombres(contenido)) == 8 and "indice.txt" in _nombres(contenido)


def test_rnf09_lo_que_no_se_pudo_recuperar_se_dice() -> None:
    bueno, roto = _guardado("a.pdf"), _guardado("b.pdf")
    _, canal = _pedir_todo(bueno, roto, originales=Originales(roto.archivo_id))
    [(_, _, contenido)] = canal.entregados
    assert len(_nombres(contenido)) == 2
    assert any("b.pdf" in texto and "No pude" in texto for _, texto in canal.nuevos)


def test_un_nombre_no_puede_salirse_del_zip() -> None:
    _, canal = _pedir_todo(_guardado("../../x.pdf"), _guardado("..\\y\r\n.pdf"))
    nombres = _nombres(canal.entregados[0][2])
    assert all("/" not in n and "\\" not in n and "\n" not in n for n in nombres)


def test_lo_que_no_cabe_en_un_envio_va_en_partes() -> None:
    _, canal = _pedir_todo(_guardado("a.pdf"), _guardado("b.pdf"), tope=20)
    assert [n.split("_")[-1] for _, n, _ in canal.entregados] == ["1.zip", "2.zip"]


def test_del_audio_borrado_va_la_transcripcion() -> None:
    audio = Guardado(uuid7(), "voz.ogg", "voz", datetime(2026, 7, 1, 12, tzinfo=UTC), "Ana")
    archivos, paquete, catalogo, canal = _montar(audio, _guardado("a.pdf"))
    catalogo.contenido[audio.archivo_id] = Detalle("", "lo dicho", True)
    asyncio.run(archivos.buscar(PERSONA, _mensaje(), "julio"))
    dato = next(b for b in canal.botones["100"] if b.startswith("zip:"))
    asyncio.run(paquete.toque(PERSONA, _mensaje(), "zip", dato[4:]))
    with zipfile.ZipFile(BytesIO(canal.entregados[0][2])) as z:
        [transcrito] = [n for n in z.namelist() if n.endswith("voz.ogg.txt")]
        assert z.read(transcrito) == b"lo dicho"


def test_rqf28_con_mas_de_treinta_se_resume_y_se_pregunta() -> None:
    archivos, _, _, canal = _montar(*(_guardado(f"d{n}.pdf") for n in range(31)))
    asyncio.run(archivos.buscar(PERSONA, _mensaje(), "documentos"))
    texto = canal.nuevos[0][1]
    assert "31 resultados" in texto and "julio 2026: 31" in texto and "fecha o un tema" in texto
    assert not any(b.startswith("zip:") for b in canal.botones["100"])


def test_un_paquete_ajeno_o_viejo_no_entrega_nada() -> None:
    _, paquete, _, canal = _montar(_guardado("a.pdf"))
    assert asyncio.run(paquete.toque(PERSONA, _mensaje(), "zip", "f" * 32)) is True
    assert canal.entregados == [] and "vuelve a buscar" in canal.nuevos[0][1]
    otra = Persona(uuid7(), uuid7(), "administrador")
    marca = paquete.ofrecer(PERSONA, [uuid7()]).dato[4:]
    asyncio.run(paquete.toque(otra, _mensaje(), "zip", marca))
    assert canal.entregados == []
