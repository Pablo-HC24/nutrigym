"""Prepara MySQL/MariaDB (XAMPP) para NutriGym. Se corre una sola vez por computadora.

1. Entra a MySQL como root (en XAMPP root no tiene contraseña; si le pusiste
   una, defínela en la variable ROOT_PASSWORD).
2. Crea las bases `nutrigym` (la de la demo) y `nutrigym_test` (la de las pruebas).
3. Crea el usuario `nutrigym` con una contraseña aleatoria, con permisos solo
   sobre esas bases, y guarda los datos de conexión en .env.
4. Crea las tablas de basedatos.sql.
5. Con --datos-prueba, agrega el estudiante de la demo (datos del mockup del
   Sprint 01; es una cuenta ficticia solo para la demostración local).

Uso:  .venv\\Scripts\\python instalar.py --datos-prueba
"""
import argparse
import os
import secrets
import sys
from pathlib import Path

import pymysql

CARPETA = Path(__file__).resolve().parent
ARCHIVO_ENV = CARPETA / ".env"

CORREO_DEMO = "20240001@aloe.ulima.edu.pe"
CONTRASENA_DEMO = "NutriGym2026"
PERFIL_DEMO = {"edad": 21, "sexo": "M", "peso_kg": 68.0, "estatura_cm": 172.0,
               "nivel_actividad": "moderado", "objetivo": "ganar_musculo"}


def leer_env():
    valores = {}
    if ARCHIVO_ENV.exists():
        for linea in ARCHIVO_ENV.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                clave, valor = linea.split("=", 1)
                valores[clave.strip()] = valor.strip()
    return valores


def crear_tablas(cur, base):
    cur.execute(f"USE `{base}`")
    lineas = (CARPETA / "basedatos.sql").read_text(encoding="utf-8").splitlines()
    sin_comentarios = "\n".join(l for l in lineas if not l.strip().startswith("--"))
    for sentencia in sin_comentarios.split(";"):
        if sentencia.strip():
            cur.execute(sentencia)


def cargar_datos_prueba():
    # Se importa aquí porque basedatos lee .env al importarse y .env recién existe.
    import basedatos as bd
    from app import hashear_contrasena
    from calculo import calcular_metas

    with bd.transaccion() as cur:
        usuario = bd.buscar_usuario_por_correo(cur, CORREO_DEMO)
        usuario_id = usuario["id"] if usuario else bd.crear_usuario(
            cur, CORREO_DEMO, hashear_contrasena(CONTRASENA_DEMO))
        bd.guardar_perfil(cur, usuario_id, PERFIL_DEMO)
        bd.guardar_metas(cur, usuario_id, calcular_metas(**PERFIL_DEMO))
    print(f"Estudiante de prueba: {CORREO_DEMO} (contraseña en instalar.py)")


def main():
    parser = argparse.ArgumentParser(description="Prepara la base de datos de NutriGym")
    parser.add_argument("--datos-prueba", action="store_true",
                        help="agrega el estudiante de la demo")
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
        root = pymysql.connect(host=env["DB_HOST"], port=int(env["DB_PORT"]), user="root",
                               password=os.getenv("ROOT_PASSWORD", ""), autocommit=True)
    except pymysql.err.OperationalError as error:
        print(f"No se pudo entrar a MySQL como root: {error}")
        print("¿Está iniciado MySQL en el panel de XAMPP?")
        return 1

    with root.cursor() as cur:
        for nombre in (base, base_test):
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{nombre}` "
                        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        for host in ("localhost", "127.0.0.1"):
            usuario = (env["DB_USER"], host)
            cur.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s",
                        (*usuario, env["DB_PASSWORD"]))
            cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (*usuario, env["DB_PASSWORD"]))
            # La app solo lee y escribe filas en la base de la demo...
            cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{base}`.* TO %s@%s", usuario)
            # ...y las pruebas pueden todo en la suya.
            cur.execute(f"GRANT ALL PRIVILEGES ON `{base_test}`.* TO %s@%s", usuario)
        crear_tablas(cur, base)
        crear_tablas(cur, base_test)
    root.close()

    lineas = ["# Lo genera instalar.py. No subir a GitHub."]
    lineas += [f"{clave}={valor}" for clave, valor in env.items()]
    ARCHIVO_ENV.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Base '{base}' lista (y '{base_test}' para las pruebas). Conexión guardada en .env")

    if args.datos_prueba:
        cargar_datos_prueba()
    return 0


if __name__ == "__main__":
    sys.exit(main())
