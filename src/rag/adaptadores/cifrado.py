"""AES-256-GCM por bloques. Formato del objeto: nonce (12) · cifrado · etiqueta (16)."""

import hashlib
import hmac
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from rag.puertos.cifrador import ErrorDeCifrado

NONCE = 12
ETIQUETA = 16
BLOQUE = 1024 * 1024


class CifradorAesGcm:
    def __init__(self, clave_maestra: bytes) -> None:
        if len(clave_maestra) != 32:
            raise ValueError("la clave maestra debe medir 32 bytes")
        self._sobre = AESGCM(clave_maestra)
        self._para_nombres = hmac.digest(clave_maestra, b"rag/nombre-de-objeto", "sha256")

    def nueva_clave(self, contexto: bytes) -> bytes:
        nonce = os.urandom(NONCE)
        return nonce + self._sobre.encrypt(nonce, AESGCM.generate_key(256), contexto)

    def _abrir_clave(self, clave: bytes, contexto: bytes) -> bytes:
        try:
            return self._sobre.decrypt(clave[:NONCE], clave[NONCE:], contexto)
        except (InvalidTag, ValueError) as error:
            raise ErrorDeCifrado("la clave del archivo no se abre") from error

    def cifrar(self, origen: Path, destino: Path, clave: bytes, contexto: bytes) -> None:
        nonce = os.urandom(NONCE)  # nuevo en cada cifrado: la clave se puede reutilizar
        llave = self._abrir_clave(clave, contexto)
        cifra = Cipher(algorithms.AES(llave), modes.GCM(nonce)).encryptor()
        cifra.authenticate_additional_data(contexto)
        with origen.open("rb") as entrada, destino.open("wb") as salida:
            salida.write(nonce)
            while bloque := entrada.read(BLOQUE):
                salida.write(cifra.update(bloque))
            salida.write(cifra.finalize())
            salida.write(cifra.tag)

    def descifrar(self, origen: Path, destino: Path, clave: bytes, contexto: bytes) -> None:
        llave = self._abrir_clave(clave, contexto)
        restante = origen.stat().st_size - NONCE - ETIQUETA
        if restante < 0:
            raise ErrorDeCifrado("objeto incompleto")
        # La etiqueta se comprueba al final: hasta entonces se escribe en un archivo parcial.
        parcial = destino.with_name(destino.name + ".parcial")
        try:
            with origen.open("rb") as entrada, parcial.open("wb") as salida:
                nonce = entrada.read(NONCE)
                cifra = Cipher(algorithms.AES(llave), modes.GCM(nonce)).decryptor()
                cifra.authenticate_additional_data(contexto)
                while restante:
                    bloque = entrada.read(min(BLOQUE, restante))
                    restante -= len(bloque)
                    salida.write(cifra.update(bloque))
                salida.write(cifra.finalize_with_tag(entrada.read(ETIQUETA)))
            parcial.replace(destino)
        except InvalidTag as error:
            raise ErrorDeCifrado("el objeto fue alterado") from error
        finally:
            parcial.unlink(missing_ok=True)

    def nombre_de_objeto(self, contexto: bytes) -> str:
        return hmac.new(self._para_nombres, contexto, hashlib.sha256).hexdigest()


class Boveda:
    """Cifra textos cortos guardados en la base, con una subclave de la maestra (RNF-27)."""

    def __init__(self, clave_maestra: bytes, uso: bytes = b"rag/credenciales") -> None:
        self._sobre = AESGCM(hmac.digest(clave_maestra, uso, "sha256"))

    def sellar(self, datos: bytes) -> bytes:
        nonce = os.urandom(NONCE)
        return nonce + self._sobre.encrypt(nonce, datos, None)

    def abrir(self, sellado: bytes) -> bytes:
        try:
            return self._sobre.decrypt(sellado[:NONCE], sellado[NONCE:], None)
        except (InvalidTag, ValueError) as error:
            raise ErrorDeCifrado("no se abre: ¿es otra clave maestra?") from error
