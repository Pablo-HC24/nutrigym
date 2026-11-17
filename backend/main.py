"""API REST de NutriGym - Sprint 01 (HU01 y HU02).

Rutas:
    POST /api/auth/registro   crear cuenta                       (HU01 CA1, CA2, CA4)
    POST /api/auth/login      iniciar sesión, devuelve un token  (HU01 CA1, CA3)
    POST /api/auth/logout     cerrar sesión                      (HU01 CA5)
    GET  /api/perfil          ver mi perfil y mis metas          (HU02)
    PUT  /api/perfil          guardar perfil y recalcular metas  (HU02 CA1, CA2, CA3)

El frontend (carpeta frontend/) se sirve desde la misma aplicación en "/".
Ejecutar:  python -m uvicorn backend.main:app --reload
"""
import logging
import re
from pathlib import Path

import pymysql
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, repositorio
from .calculo import calcular_metas
from .db import transaccion
from .esquemas import MENSAJES_CAMPO, LoginEntrada, PerfilEntrada, RegistroEntrada
from .seguridad import hash_token, hashear_contrasena, nuevo_token, verificar_contrasena

log = logging.getLogger("nutrigym")
app = FastAPI(title="NutriGym API", version="0.1.0 (Sprint 01)")

ERROR_DUPLICADO_MYSQL = 1062
PATRON_CORREO = re.compile(r"^[^@\s]+@([^@\s]+\.[^@\s]+)$")


# ---------- errores con mensajes comprensibles (DoD: validación y seguridad) ----------

class ErrorNegocio(Exception):
    def __init__(self, estado: int, mensaje: str, campos: dict | None = None):
        self.estado = estado
        self.mensaje = mensaje
        self.campos = campos or {}


@app.exception_handler(ErrorNegocio)
async def _error_negocio(_request: Request, error: ErrorNegocio):
    return JSONResponse(
        status_code=error.estado,
        content={"mensaje": error.mensaje, "campos": error.campos},
    )


@app.exception_handler(RequestValidationError)
async def _error_validacion(_request: Request, error: RequestValidationError):
    # FastAPI respondería 422 en inglés; se responde 400 indicando cada campo.
    campos = {}
    for detalle in error.errors():
        ubicacion = detalle.get("loc", ())
        campo = ubicacion[-1] if ubicacion else "?"
        campos[str(campo)] = MENSAJES_CAMPO.get(str(campo), "Valor no válido.")
    return JSONResponse(
        status_code=400,
        content={"mensaje": "Revisa los campos marcados.", "campos": campos},
    )


@app.exception_handler(pymysql.err.OperationalError)
async def _error_base_datos(_request: Request, error: Exception):
    log.exception("Fallo de conexión con la base de datos", exc_info=error)
    return JSONResponse(
        status_code=500,
        content={"mensaje": "No se pudo conectar con la base de datos.", "campos": {}},
    )


@app.exception_handler(Exception)
async def _error_inesperado(_request: Request, error: Exception):
    log.exception("Error inesperado", exc_info=error)
    return JSONResponse(
        status_code=500,
        content={"mensaje": "Ocurrió un error inesperado. Intenta de nuevo.", "campos": {}},
    )


# ---------- autenticación (middleware de la tarea T01.4) ----------

def usuario_actual(authorization: str | None = Header(default=None)) -> dict:
    """Lee 'Authorization: Bearer <token>' y devuelve el usuario de esa sesión."""
    if not authorization or not authorization.startswith("Bearer "):
        raise ErrorNegocio(401, "Inicia sesión para continuar.")
    token = authorization.removeprefix("Bearer ").strip()
    with transaccion() as cur:
        usuario = repositorio.usuario_por_token(cur, hash_token(token))
    if usuario is None:
        raise ErrorNegocio(401, "Tu sesión expiró o se cerró. Vuelve a iniciar sesión.")
    return usuario


def estudiante_actual(usuario: dict = Depends(usuario_actual)) -> dict:
    if usuario["rol"] != "estudiante":
        raise ErrorNegocio(403, "Esta función es solo para estudiantes.")
    return usuario


def normalizar_correo(correo: str) -> str:
    return correo.strip().lower()


# ---------- HU01: cuenta y sesión ----------

@app.post("/api/auth/registro", status_code=201)
def registrar(datos: RegistroEntrada):
    correo = normalizar_correo(datos.correo)
    coincidencia = PATRON_CORREO.match(correo)
    if not coincidencia:
        raise ErrorNegocio(400, "El correo no es válido.",
                           {"correo": "Escribe un correo válido."})
    if coincidencia.group(1) != config.DOMINIO_INSTITUCIONAL:
        mensaje = f"Usa tu correo institucional (@{config.DOMINIO_INSTITUCIONAL})."
        raise ErrorNegocio(400, mensaje, {"correo": mensaje})
    if datos.contrasena != datos.confirmacion:
        raise ErrorNegocio(400, "Las contraseñas no coinciden.",
                           {"confirmacion": "Las contraseñas no coinciden."})

    mensaje_duplicado = "Este correo ya está registrado. Inicia sesión."
    try:
        with transaccion() as cur:
            if repositorio.buscar_usuario_por_correo(cur, correo):
                raise ErrorNegocio(409, mensaje_duplicado, {"correo": mensaje_duplicado})
            usuario_id = repositorio.crear_usuario(
                cur, correo, hashear_contrasena(datos.contrasena)
            )
    except pymysql.err.IntegrityError as error:
        # Dos registros simultáneos con el mismo correo: la restricción UNIQUE gana.
        if error.args and error.args[0] == ERROR_DUPLICADO_MYSQL:
            raise ErrorNegocio(409, mensaje_duplicado, {"correo": mensaje_duplicado})
        raise
    return {
        "mensaje": "Cuenta creada. Ya puedes iniciar sesión.",
        "usuario": {"id": usuario_id, "correo": correo},
    }


@app.post("/api/auth/login")
def iniciar_sesion(datos: LoginEntrada):
    correo = normalizar_correo(datos.correo)
    with transaccion() as cur:
        usuario = repositorio.buscar_usuario_por_correo(cur, correo)
        # Mismo mensaje si el correo no existe o la contraseña falla:
        # así no se revela qué correos están registrados.
        if usuario is None or not verificar_contrasena(
            datos.contrasena, usuario["contrasena_hash"]
        ):
            raise ErrorNegocio(401, "Correo o contraseña incorrectos.")
        token = nuevo_token()
        repositorio.crear_sesion(cur, usuario["id"], hash_token(token), config.HORAS_SESION)
        tiene_perfil = repositorio.tiene_perfil(cur, usuario["id"])
    return {
        "token": token,
        "usuario": {"id": usuario["id"], "correo": usuario["correo"], "rol": usuario["rol"]},
        "tiene_perfil": tiene_perfil,
    }


@app.post("/api/auth/logout")
def cerrar_sesion(usuario: dict = Depends(usuario_actual)):
    with transaccion() as cur:
        repositorio.cerrar_sesion(cur, usuario["sesion_id"])
    return {"mensaje": "Sesión cerrada."}


# ---------- HU02: perfil y metas ----------

def _respuesta_perfil(fila: dict) -> dict:
    perfil = {
        "edad": fila["edad"],
        "sexo": fila["sexo"],
        "peso_kg": float(fila["peso_kg"]),
        "estatura_cm": float(fila["estatura_cm"]),
        "nivel_actividad": fila["nivel_actividad"],
        "objetivo": fila["objetivo"],
        "actualizado_en": fila["actualizado_en"].isoformat(sep=" "),
    }
    metas = {
        clave: fila[clave]
        for clave in ("bmr_kcal", "tdee_kcal", "calorias_kcal",
                      "proteina_g", "carbohidratos_g", "grasas_g")
    }
    return {"perfil": perfil, "metas": metas}


@app.get("/api/perfil")
def ver_perfil(usuario: dict = Depends(estudiante_actual)):
    # El id sale del token, no de la URL: un estudiante no puede pedir el perfil de otro.
    with transaccion() as cur:
        fila = repositorio.obtener_perfil_con_metas(cur, usuario["id"])
    if fila is None:
        raise ErrorNegocio(404, "Aún no configuras tu perfil.")
    return _respuesta_perfil(fila)


@app.put("/api/perfil")
def guardar_perfil(datos: PerfilEntrada, usuario: dict = Depends(estudiante_actual)):
    metas = calcular_metas(**datos.model_dump())
    with transaccion() as cur:
        repositorio.guardar_perfil(cur, usuario["id"], datos.model_dump())
        repositorio.guardar_metas(cur, usuario["id"], metas.como_dict())
        fila = repositorio.obtener_perfil_con_metas(cur, usuario["id"])
    respuesta = _respuesta_perfil(fila)
    respuesta["mensaje"] = "Perfil guardado. Tus metas se actualizaron."
    return respuesta


# ---------- frontend ----------

CARPETA_FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=CARPETA_FRONTEND, html=True), name="frontend")
