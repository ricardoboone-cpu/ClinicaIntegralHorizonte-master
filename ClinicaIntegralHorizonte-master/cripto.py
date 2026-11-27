import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIA = b"HZNBK1"
LONG_SAL = 16
LONG_NONCE = 12


def _derivar_clave(frase: str, sal: bytes) -> bytes:
    kdf = Scrypt(salt=sal, length=32, n=2**14, r=8, p=1)
    return kdf.derive(frase.encode("utf-8"))


def cifrar(datos: bytes, frase: str) -> bytes:
    sal = os.urandom(LONG_SAL)
    nonce = os.urandom(LONG_NONCE)
    clave = _derivar_clave(frase, sal)
    aesgcm = AESGCM(clave)
    contenido = aesgcm.encrypt(nonce, datos, MAGIA)  # el tag va incluido al final
    return MAGIA + sal + nonce + contenido


def descifrar(archivo: bytes, frase: str) -> bytes:
    minimo = len(MAGIA) + LONG_SAL + LONG_NONCE
    if len(archivo) <= minimo or archivo[: len(MAGIA)] != MAGIA:
        raise ValueError("Formato de archivo no reconocido.")
    pos = len(MAGIA)
    sal = archivo[pos : pos + LONG_SAL]; pos += LONG_SAL
    nonce = archivo[pos : pos + LONG_NONCE]; pos += LONG_NONCE
    contenido = archivo[pos:]
    clave = _derivar_clave(frase, sal)
    aesgcm = AESGCM(clave)
    try:
        return aesgcm.decrypt(nonce, contenido, MAGIA)
    except Exception:
        raise ValueError("No se pudo descifrar: clave incorrecta o archivo alterado.")