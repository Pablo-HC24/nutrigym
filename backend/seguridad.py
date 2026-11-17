"""Contraseñas y tokens de sesión.

- Contraseñas: se guardan con scrypt (función de hash lenta, de la librería
  estándar) y una sal aleatoria por usuario. Nunca se guarda la contraseña.
- Tokens: el navegador recibe un token aleatorio; la base guarda solo su
  SHA-256. Si alguien lee la tabla `sesion`, no puede usar esos valores.
"""
import hashlib
import hmac
import secrets

_N, _R, _P = 2**14, 8, 1  # parámetros de costo de scrypt


def hashear_contrasena(contrasena: str) -> str:
    sal = secrets.token_bytes(16)
    clave = hashlib.scrypt(contrasena.encode("utf-8"), salt=sal, n=_N, r=_R, p=_P)
    return f"scrypt${sal.hex()}${clave.hex()}"


def verificar_contrasena(contrasena: str, guardado: str) -> bool:
    try:
        _algoritmo, sal_hex, clave_hex = guardado.split("$")
    except ValueError:
        return False
    clave = hashlib.scrypt(
        contrasena.encode("utf-8"), salt=bytes.fromhex(sal_hex), n=_N, r=_R, p=_P
    )
    # compare_digest compara en tiempo constante (no filtra pistas por tiempo)
    return hmac.compare_digest(clave.hex(), clave_hex)


def nuevo_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
