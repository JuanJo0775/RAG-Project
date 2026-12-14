"""Toda la base en un paquete: datos con COPY; el esquema lo ponen las migraciones."""

import hashlib
import io
import json
import zipfile

import psycopg
from psycopg import sql

# En el orden en que se pueden volver a cargar.
TABLAS = (
    "usuario",
    "espacio",
    "membresia",
    "evento",
    "archivo",
    "copia",
    "uso_de_cuenta",
    "objeto_telegram",
    "analisis",
    "contenido",
    "dimension",
    "entidad",
    "elemento",
    "version",
    "afirmacion",
    "mensaje_ligado",
    "aclaracion",
    "relacion",
    "pregunta",
    "politica",
    "sugerencia",
    "uso_ia",
    "gasto_ia",
    "contexto",
    "recepcion",
    "tanda",
    "tarea",
    "ajuste_copia",
    "invitacion",
    "intento",
    "credencial",
    "invitacion_persona",
    "sesion",
    "segundo_factor",
    "pin",
    "resultado",
)
# No van en el respaldo: el índice se rehace solo desde lo analizado (RQF-48) y las claves de
# los chats se crean de nuevo, para que restaurar no reviva una ya quitada.
DERIVADAS = ("significado", "acceso_ia", "instantanea", "ajuste_ia")


def _lista(columnas: list[str]) -> sql.Composed:
    return sql.SQL(", ").join(sql.Identifier(c) for c in columnas)


def exportar(database_url: str) -> bytes:
    paquete = io.BytesIO()
    with psycopg.connect(database_url) as conexion, zipfile.ZipFile(paquete, "w") as z:
        conexion.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ  # una sola foto
        columnas: dict[str, list[str]] = {}
        for tabla in TABLAS:
            nombre = sql.Identifier(tabla)
            vacia = conexion.execute(sql.SQL("SELECT * FROM {} LIMIT 0").format(nombre))
            columnas[tabla] = [d.name for d in vacia.description or []]
            orden = sql.SQL("COPY {} ({}) TO STDOUT").format(nombre, _lista(columnas[tabla]))
            with conexion.cursor().copy(orden) as copia:
                z.writestr(tabla, b"".join(copia))
        z.writestr("columnas.json", json.dumps(columnas))
    return paquete.getvalue()


def exportar_con_marca(database_url: str) -> tuple[bytes, str]:
    """El paquete y una huella de su contenido: igual contenido, igual marca."""
    paquete = exportar(database_url)
    huella = hashlib.sha256()
    with zipfile.ZipFile(io.BytesIO(paquete)) as z:
        for nombre in sorted(z.namelist()):
            huella.update(nombre.encode() + z.read(nombre))
    return paquete, huella.hexdigest()


def vacia(database_url: str) -> bool:
    with psycopg.connect(database_url) as conexion:
        fila = conexion.execute("SELECT to_regclass('public.espacio')").fetchone()
    return fila is None or fila[0] is None


def importar(database_url: str, paquete: bytes) -> None:
    """Sobre un esquema recién migrado; todo o nada."""
    with psycopg.connect(database_url) as conexion, zipfile.ZipFile(io.BytesIO(paquete)) as z:
        columnas: dict[str, list[str]] = json.loads(z.read("columnas.json"))
        for tabla in TABLAS:
            if tabla not in columnas:
                continue  # un respaldo anterior a esa tabla
            orden = sql.SQL("COPY {} ({}) FROM STDIN").format(
                sql.Identifier(tabla), _lista(columnas[tabla])
            )
            with conexion.cursor().copy(orden) as copia:
                copia.write(z.read(tabla))
