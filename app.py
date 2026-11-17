"""API REST de NutriGym - Sprint 01 (HU01 y HU02).

Rutas:
    POST /api/auth/registro   crear cuenta                       (HU01 CA1, CA2, CA4)
    POST /api/auth/login      iniciar sesión, devuelve un token  (HU01 CA1, CA3)
    POST /api/auth/logout     cerrar sesión                      (HU01 CA5)
    GET  /api/perfil          ver mi perfil y mis metas          (HU02)
    PUT  /api/perfil          guardar perfil y recalcular metas  (HU02 CA1, CA2, CA3)

Las pantallas (carpeta web/) se sirven desde la misma aplicación en "/".
Ejecutar:  python -m uvicorn app:app --port 8077
"""
import hashlib
import hmac
import logging
import os
import re
import secrets
from pathlib import Path
from typing import Literal

import pymysql
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

import basedatos as bd
from calculo import calcular_metas

DOMINIO_INSTITUCIONAL = os.getenv("DOMINIO_INSTITUCIONAL", "aloe.ulima.edu.pe")
HORAS_SESION = int(os.getenv("HORAS_SESION", "8"))
PATRON_CORREO = re.compile(r"^[^@\s]+@([^@\s]+\.[^@\s]+)$")
ERROR_DUPLICADO_MYSQL = 1062

log = logging.getLogger("nutrigym")
app = FastAPI(title="NutriGym API", version="0.1.0 (Sprint 01)")


# =====================================================================
# 1. Datos que recibe la API (validación con Pydantic)
# =====================================================================

class RegistroEntrada(BaseModel):
    correo: str = Field(min_length=3, max_length=120)
    contrasena: str = Field(min_length=8, max_length=128)
    confirmacion: str = Field(max_length=128)


class LoginEntrada(BaseModel):
    correo: str = Field(max_length=120)
    contrasena: str = Field(max_length=128)


class PerfilEntrada(BaseModel):
    edad: int = Field(ge=16, le=80)
    sexo: Literal["M", "F"]
    peso_kg: float = Field(ge=30, le=250)
    estatura_cm: float = Field(ge=120, le=230)
    nivel_actividad: Literal["sedentario", "ligero", "moderado", "intenso", "muy_intenso"]
    objetivo: Literal["perder_grasa", "mantener", "ganar_musculo"]

    @field_validator("peso_kg", "estatura_cm")
    @classmethod
    def un_decimal(cls, valor):
        # La base guarda un decimal; se calcula con el mismo valor que se guarda.
        return round(valor, 1)


# Mensaje que ve el estudiante cuando un campo no pasa la validación (HU02 CA2).
MENSAJES_CAMPO = {
    "correo": "Ingresa tu correo institucional.",
    "contrasena": "La contraseña debe tener entre 8 y 128 caracteres.",
    "confirmacion": "Confirma tu contraseña.",
    "edad": "La edad debe estar entre 16 y 80 años.",
    "sexo": "Selecciona tu sexo biológico.",
    "peso_kg": "El peso debe estar entre 30 y 250 kg.",
    "estatura_cm": "La estatura debe estar entre 120 y 230 cm.",
    "nivel_actividad": "Selecciona tu nivel de actividad.",
    "objetivo": "Selecciona tu objetivo.",
}


# =====================================================================
# 2. Contraseñas y tokens
#    - Contraseña: scrypt (hash lento) con sal aleatoria; nunca se guarda tal cual.
#    - Token: texto aleatorio para el navegador; la base guarda solo su SHA-256.
# =====================================================================

def hashear_contrasena(contrasena):
    sal = secrets.token_bytes(16)
    clave = hashlib.scrypt(contrasena.encode(), salt=sal, n=2**14, r=8, p=1)
    return f"scrypt${sal.hex()}${clave.hex()}"


def verificar_contrasena(contrasena, guardado):
    try:
        _, sal_hex, clave_hex = guardado.split("$")
    except ValueError:
        return False
    clave = hashlib.scrypt(contrasena.encode(), salt=bytes.fromhex(sal_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(clave.hex(), clave_hex)  # compara en tiempo constante


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


# =====================================================================
# 3. Errores con mensajes comprensibles (DoD: 400, 401, 403, 404, 409, 500)
#    Todas las respuestas de error tienen la forma {"mensaje": ..., "campos": {...}}
# =====================================================================

class ErrorNegocio(Exception):
    def __init__(self, estado, mensaje, campos=None):
        self.estado = estado
        self.mensaje = mensaje
        self.campos = campos or {}


def respuesta_error(estado, mensaje, campos=None):
    return JSONResponse(status_code=estado, content={"mensaje": mensaje, "campos": campos or {}})


@app.exception_handler(ErrorNegocio)
async def _error_negocio(_request: Request, error: ErrorNegocio):
    return respuesta_error(error.estado, error.mensaje, error.campos)


@app.exception_handler(RequestValidationError)
async def _error_validacion(_request: Request, error: RequestValidationError):
    # FastAPI respondería 422 en inglés; se responde 400 indicando cada campo.
    campos = {}
    for detalle in error.errors():
        campo = str(detalle.get("loc", ("?",))[-1])
        campos[campo] = MENSAJES_CAMPO.get(campo, "Valor no válido.")
    return respuesta_error(400, "Revisa los campos marcados.", campos)


@app.exception_handler(pymysql.err.OperationalError)
async def _error_base_datos(_request: Request, error: Exception):
    log.exception("Fallo de la base de datos", exc_info=error)
    return respuesta_error(500, "No se pudo conectar con la base de datos.")


@app.exception_handler(Exception)
async def _error_inesperado(_request: Request, error: Exception):
    log.exception("Error inesperado", exc_info=error)
    return respuesta_error(500, "Ocurrió un error inesperado. Intenta de nuevo.")


# =====================================================================
# 4. Autenticación (middleware de la tarea T01.4)
# =====================================================================

def usuario_actual(authorization: str | None = Header(default=None)):
    """Lee 'Authorization: Bearer <token>' y devuelve el usuario de esa sesión."""
    if not authorization or not authorization.startswith("Bearer "):
        raise ErrorNegocio(401, "Inicia sesión para continuar.")
    token = authorization.removeprefix("Bearer ").strip()
    with bd.transaccion() as cur:
        usuario = bd.usuario_por_token(cur, hash_token(token))
    if usuario is None:
        raise ErrorNegocio(401, "Tu sesión expiró o se cerró. Vuelve a iniciar sesión.")
    return usuario


def estudiante_actual(usuario: dict = Depends(usuario_actual)):
    if usuario["rol"] != "estudiante":
        raise ErrorNegocio(403, "Esta función es solo para estudiantes.")
    return usuario


# =====================================================================
# 5. HU01: cuenta y sesión
# =====================================================================

@app.post("/api/auth/registro", status_code=201)
def registrar(datos: RegistroEntrada):
    correo = datos.correo.strip().lower()
    coincidencia = PATRON_CORREO.match(correo)
    if not coincidencia:
        raise ErrorNegocio(400, "El correo no es válido.", {"correo": "Escribe un correo válido."})
    if coincidencia.group(1) != DOMINIO_INSTITUCIONAL:  # CA4
        mensaje = f"Usa tu correo institucional (@{DOMINIO_INSTITUCIONAL})."
        raise ErrorNegocio(400, mensaje, {"correo": mensaje})
    if datos.contrasena != datos.confirmacion:
        raise ErrorNegocio(400, "Las contraseñas no coinciden.",
                           {"confirmacion": "Las contraseñas no coinciden."})

    duplicado = "Este correo ya está registrado. Inicia sesión."  # CA2
    try:
        with bd.transaccion() as cur:
            if bd.buscar_usuario_por_correo(cur, correo):
                raise ErrorNegocio(409, duplicado, {"correo": duplicado})
            usuario_id = bd.crear_usuario(cur, correo, hashear_contrasena(datos.contrasena))
    except pymysql.err.IntegrityError as error:
        # Dos registros al mismo tiempo con el mismo correo: gana la restricción UNIQUE.
        if error.args and error.args[0] == ERROR_DUPLICADO_MYSQL:
            raise ErrorNegocio(409, duplicado, {"correo": duplicado})
        raise
    return {"mensaje": "Cuenta creada. Ya puedes iniciar sesión.",
            "usuario": {"id": usuario_id, "correo": correo}}


@app.post("/api/auth/login")
def iniciar_sesion(datos: LoginEntrada):
    correo = datos.correo.strip().lower()
    with bd.transaccion() as cur:
        usuario = bd.buscar_usuario_por_correo(cur, correo)
        # CA3: mismo mensaje si el correo no existe o la contraseña falla,
        # así no se revela qué correos están registrados.
        if usuario is None or not verificar_contrasena(datos.contrasena, usuario["contrasena_hash"]):
            raise ErrorNegocio(401, "Correo o contraseña incorrectos.")
        token = secrets.token_urlsafe(32)
        bd.crear_sesion(cur, usuario["id"], hash_token(token), HORAS_SESION)
        tiene_perfil = bd.obtener_perfil(cur, usuario["id"]) is not None
    return {
        "token": token,
        "usuario": {"id": usuario["id"], "correo": usuario["correo"], "rol": usuario["rol"]},
        "tiene_perfil": tiene_perfil,
    }


@app.post("/api/auth/logout")
def cerrar_sesion(usuario: dict = Depends(usuario_actual)):  # CA5
    with bd.transaccion() as cur:
        bd.cerrar_sesion(cur, usuario["sesion_id"])
    return {"mensaje": "Sesión cerrada."}


# =====================================================================
# 6. HU02: perfil y metas
# =====================================================================

def separar_perfil_y_metas(fila):
    perfil = {
        "edad": fila["edad"],
        "sexo": fila["sexo"],
        "peso_kg": float(fila["peso_kg"]),
        "estatura_cm": float(fila["estatura_cm"]),
        "nivel_actividad": fila["nivel_actividad"],
        "objetivo": fila["objetivo"],
    }
    metas = {clave: fila[clave] for clave in ("bmr_kcal", "tdee_kcal", "calorias_kcal",
                                               "proteina_g", "carbohidratos_g", "grasas_g")}
    return {"perfil": perfil, "metas": metas}


@app.get("/api/perfil")
def ver_perfil(usuario: dict = Depends(estudiante_actual)):
    # El id sale del token, no de la URL: un estudiante no puede pedir el perfil de otro.
    with bd.transaccion() as cur:
        fila = bd.obtener_perfil(cur, usuario["id"])
    if fila is None:
        raise ErrorNegocio(404, "Aún no configuras tu perfil.")
    return separar_perfil_y_metas(fila)


@app.put("/api/perfil")
def guardar_perfil(datos: PerfilEntrada, usuario: dict = Depends(estudiante_actual)):
    perfil = datos.model_dump()
    metas = calcular_metas(**perfil)  # CA1 y CA3: se recalcula cada vez que se guarda
    with bd.transaccion() as cur:     # perfil y metas se guardan juntos o no se guarda nada
        bd.guardar_perfil(cur, usuario["id"], perfil)
        bd.guardar_metas(cur, usuario["id"], metas)
        fila = bd.obtener_perfil(cur, usuario["id"])
    respuesta = separar_perfil_y_metas(fila)
    respuesta["mensaje"] = "Perfil guardado. Tus metas se actualizaron."
    return respuesta


# =====================================================================
# 7. Pantallas
# =====================================================================

app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")
