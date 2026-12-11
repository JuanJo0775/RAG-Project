"""Qué es un archivo: por su contenido, no por su extensión (RQF-55)."""

from collections.abc import Sequence

CATEGORIAS = frozenset(
    {"imagen", "pdf", "word", "hoja", "presentacion", "audio", "texto", "zip"}
)  # el video no es una categoría admitible (AC-13)

POR_EXTENSION = {
    **dict.fromkeys(("jpg", "jpeg", "png", "gif", "webp", "heic"), "imagen"),
    "pdf": "pdf",
    **dict.fromkeys(("doc", "docx"), "word"),
    **dict.fromkeys(("xls", "xlsx", "csv"), "hoja"),
    **dict.fromkeys(("ppt", "pptx"), "presentacion"),
    **dict.fromkeys(("mp3", "m4a", "ogg", "wav", "opus", "flac"), "audio"),
    **dict.fromkeys(("txt", "md"), "texto"),
    "zip": "zip",
}
POR_TIPO = {"foto": "imagen", "audio": "audio", "voz": "audio", "video": "video"}
MARCAS_DE_AUDIO = (b"M4A ", b"M4B ")


def declarada(tipo: str, nombre: str) -> str | None:
    """Lo que dice ser: primero el tipo que declara el canal, luego la extensión."""
    if tipo in POR_TIPO:
        return POR_TIPO[tipo]
    extension = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    return POR_EXTENSION.get(extension)


def _es_texto(cabecera: bytes) -> bool:
    if not cabecera or b"\x00" in cabecera:
        return False
    try:
        cabecera.decode("utf-8")
    except UnicodeDecodeError as error:
        return error.end >= len(cabecera)  # una letra cortada al final no cuenta
    return True


def _de_zip(nombres: Sequence[str]) -> str:
    for prefijo, categoria in (("word/", "word"), ("xl/", "hoja"), ("ppt/", "presentacion")):
        if any(nombre.startswith(prefijo) for nombre in nombres):
            return categoria
    return "zip"


def reconocer(cabecera: bytes, nombres_zip: Sequence[str] = ()) -> str | None:
    """Categoría real según los primeros bytes; None si no se reconoce."""
    if cabecera[:3] == b"\xff\xd8\xff" or cabecera[:8] == b"\x89PNG\r\n\x1a\n":
        return "imagen"
    if cabecera[:4] == b"GIF8" or (cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WEBP"):
        return "imagen"
    if cabecera[:4] == b"%PDF":
        return "pdf"
    if cabecera[:4] == b"PK\x03\x04":
        return _de_zip(nombres_zip)
    if cabecera[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "oficina_antigua"  # .doc, .xls o .ppt de Office 97-2003
    if cabecera[4:8] == b"ftyp":
        return "audio" if cabecera[8:12] in MARCAS_DE_AUDIO else "video"
    if cabecera[:4] == b"\x1a\x45\xdf\xa3":
        return "video"
    if cabecera[:3] == b"ID3" or cabecera[:4] in (b"OggS", b"fLaC"):
        return "audio"
    if len(cabecera) > 1 and cabecera[0] == 0xFF and cabecera[1] & 0xE0 == 0xE0:
        return "audio"  # cuadro MPEG o AAC sin etiqueta
    if cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WAVE":
        return "audio"
    return "texto" if _es_texto(cabecera) else None


def compatible(declarada: str, real: str | None) -> bool:
    """Si lo que es de verdad sirve para lo que dice ser."""
    if declarada == real:
        return True
    if real == "oficina_antigua":
        return declarada in ("word", "hoja", "presentacion")
    return declarada == "hoja" and real == "texto"  # un .csv es texto
