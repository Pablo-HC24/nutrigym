"""Prepara MySQL/MariaDB (XAMPP) para NutriGym.

Qué hace:
1. Se conecta como root (en XAMPP root no tiene contraseña por defecto;
   si le pusiste una, defínela en la variable ROOT_PASSWORD).
2. Crea la base `nutrigym` (y `nutrigym_test` para las pruebas).
3. Crea el usuario de la aplicación `nutrigym` con una contraseña aleatoria
   y le da permisos solo sobre esas bases. Guarda los datos en .env.
4. Crea las tablas de db/schema.sql.
5. Con --datos-prueba, carga el estudiante de demostración.

Uso (desde la carpeta del proyecto):
    .venv\\Scripts\\python -m scripts.instalar_bd --datos-prueba
"""
import argparse
import os
import secrets
import sys
from pathlib import Path

import pymysql

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO_ENV = RAIZ / ".env"
ESQUEMA = RAIZ / "db" / "schema.sql"
HOSTS_APP = ("localhost", "127.0.0.1")


def leer_env() -> dict:
    valores = {}
    if ARCHIVO_ENV.exists():
        for linea in ARCHIVO_ENV.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                clave, valor = linea.split("=", 1)
                valores[clave.strip()] = valor.strip()
    return valores


def escribir_env(valores: dict) -> None:
    lineas = ["# Generado por scripts/instalar_bd.py. No subir a GitHub."]
    lineas += [f"{clave}={valor}" for clave, valor in valores.items()]
    ARCHIVO_ENV.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def sentencias_sql(texto: str):
    """Separa schema.sql en sentencias (quita comentarios de línea)."""
    sin_comentarios = "\n".join(
        linea for linea in texto.splitlines() if not linea.strip().startswith("--")
    )
    for sentencia in sin_comentarios.split(";"):
        if sentencia.strip():
            yield sentencia


def crear_tablas(cur, base: str) -> None:
    cur.execute(f"USE `{base}`")
    for sentencia in sentencias_sql(ESQUEMA.read_text(encoding="utf-8")):
        cur.execute(sentencia)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datos-prueba", action="store_true",
                        help="carga el estudiante de demostración")
    args = parser.parse_args()

    env = leer_env()
    env.setdefault("DB_HOST", "127.0.0.1")
    env.setdefault("DB_PORT", "3306")
    env.setdefault("DB_NAME", "nutrigym")
    env.setdefault("DB_USER", "nutrigym")
    env.setdefault("DB_PASSWORD", secrets.token_urlsafe(18))
    env.setdefault("DOMINIO_INSTITUCIONAL", "aloe.ulima.edu.pe")
    base, base_test = env["DB_NAME"], env["DB_NAME"] + "_test"

    try:
        root = pymysql.connect(
            host=env["DB_HOST"], port=int(env["DB_PORT"]), user="root",
            password=os.getenv("ROOT_PASSWORD", ""), autocommit=True,
        )
    except pymysql.err.OperationalError as error:
        print(f"No se pudo entrar como root a MySQL: {error}")
        print("¿Está iniciado MySQL en el panel de XAMPP?")
        return 1

    with root.cursor() as cur:
        for nombre in (base, base_test):
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{nombre}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        for host in HOSTS_APP:
            cur.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s",
                        (env["DB_USER"], host, env["DB_PASSWORD"]))
            cur.execute("ALTER USER %s@%s IDENTIFIED BY %s",
                        (env["DB_USER"], host, env["DB_PASSWORD"]))
            # La aplicación solo lee y escribe filas en la base real.
            cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{base}`.* TO %s@%s",
                        (env["DB_USER"], host))
            # Las pruebas recrean sus tablas, por eso tienen todos los permisos ahí.
            cur.execute(f"GRANT ALL PRIVILEGES ON `{base_test}`.* TO %s@%s",
                        (env["DB_USER"], host))
        crear_tablas(cur, base)
        crear_tablas(cur, base_test)
    root.close()

    escribir_env(env)
    print(f"Base '{base}' lista (y '{base_test}' para pruebas). Credenciales en .env")

    if args.datos_prueba:
        from scripts.datos_prueba import cargar
        cargar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
