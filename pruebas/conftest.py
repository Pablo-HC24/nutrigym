"""Preparación de las pruebas.

Las pruebas usan SIEMPRE la base `nutrigym_test`, nunca la de la demo, y cada
prueba empieza con las tablas vacías.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DB_NAME"] = "nutrigym_test"  # antes de importar basedatos

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import basedatos as bd  # noqa: E402
from app import app  # noqa: E402

assert bd.DB_NAME.endswith("_test"), "Las pruebas no deben tocar la base de la demo"

CONTRASENA = "Clave2026segura"


@pytest.fixture(autouse=True)
def base_vacia():
    with bd.transaccion() as cur:
        for tabla in ("meta_nutricional", "perfil", "sesion", "usuario"):
            cur.execute(f"DELETE FROM {tabla}")


@pytest.fixture
def cliente():
    return TestClient(app)


def registrar(cliente, correo="20240001@aloe.ulima.edu.pe", contrasena=CONTRASENA):
    return cliente.post("/api/auth/registro", json={
        "correo": correo, "contrasena": contrasena, "confirmacion": contrasena})


def iniciar_sesion(cliente, correo="20240001@aloe.ulima.edu.pe", contrasena=CONTRASENA):
    return cliente.post("/api/auth/login", json={"correo": correo, "contrasena": contrasena})


def cabecera(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def token(cliente):
    registrar(cliente)
    return iniciar_sesion(cliente).json()["token"]
