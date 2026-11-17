"""Las pruebas usan SIEMPRE la base `<DB_NAME>_test`, nunca la de la demo.

La variable DB_NAME se cambia antes de importar el backend, y cada prueba
empieza con las tablas vacías.
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from backend import config as _config  # noqa: E402  (carga .env)

os.environ["DB_NAME"] = os.environ.get("DB_NAME", "nutrigym") + "_test"
_config.DB_NAME = os.environ["DB_NAME"]

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.db import transaccion  # noqa: E402
from backend.main import app  # noqa: E402

assert _config.DB_NAME.endswith("_test"), "Las pruebas no deben tocar la base real"


@pytest.fixture(autouse=True)
def base_vacia():
    with transaccion() as cur:
        for tabla in ("meta_nutricional", "perfil", "sesion", "usuario"):
            cur.execute(f"DELETE FROM {tabla}")
    yield


@pytest.fixture
def cliente():
    return TestClient(app)


CONTRASENA = "Clave2026segura"


def registrar(cliente, correo="20240001@aloe.ulima.edu.pe", contrasena=CONTRASENA):
    return cliente.post(
        "/api/auth/registro",
        json={"correo": correo, "contrasena": contrasena, "confirmacion": contrasena},
    )


def iniciar_sesion(cliente, correo="20240001@aloe.ulima.edu.pe", contrasena=CONTRASENA):
    return cliente.post("/api/auth/login", json={"correo": correo, "contrasena": contrasena})


def cabecera(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def token(cliente):
    registrar(cliente)
    return iniciar_sesion(cliente).json()["token"]
