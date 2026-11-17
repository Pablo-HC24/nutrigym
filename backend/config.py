"""Configuración de NutriGym.

Los valores se leen de variables de entorno. Si existe un archivo .env en la
raíz del proyecto, se cargan desde ahí (sin pisar variables ya definidas).
Así ninguna contraseña queda escrita en el código (DoD: sin credenciales expuestas).
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _cargar_env(ruta: Path) -> None:
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip())


_cargar_env(RAIZ / ".env")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "nutrigym")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "nutrigym")

DOMINIO_INSTITUCIONAL = os.getenv("DOMINIO_INSTITUCIONAL", "aloe.ulima.edu.pe")
HORAS_SESION = int(os.getenv("HORAS_SESION", "8"))
