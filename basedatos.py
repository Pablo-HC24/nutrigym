"""Base de datos de NutriGym: configuración, conexión y consultas SQL.

- La configuración sale del archivo .env (lo crea instalar.py), así ninguna
  contraseña queda escrita en el código.
- Cada petición abre una conexión y trabaja dentro de una transacción: si algo
  falla a mitad de camino se hace ROLLBACK y no queda nada a medias.
- Los valores van siempre como parámetros (%s), nunca pegados al texto del
  SQL: eso evita la inyección SQL.
"""
import os
from contextlib import contextmanager
from pathlib import Path

import pymysql
import pymysql.cursors

CARPETA = Path(__file__).resolve().parent


def cargar_env() -> None:
    """Lee .env sin pisar variables que ya estén definidas."""
    archivo = CARPETA / ".env"
    if not archivo.exists():
        return
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip())


cargar_env()
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "nutrigym")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "nutrigym")


@contextmanager
def transaccion():
    """Uso: `with transaccion() as cur: cur.execute(...)`."""
    conexion = pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD,
        database=DB_NAME, charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,  # filas como diccionarios
        autocommit=False,
    )
    try:
        with conexion.cursor() as cursor:
            yield cursor
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


# ---------- usuario ----------

def buscar_usuario_por_correo(cur, correo):
    cur.execute(
        "SELECT id, correo, contrasena_hash, rol FROM usuario WHERE correo = %s",
        (correo,),
    )
    return cur.fetchone()


def crear_usuario(cur, correo, contrasena_hash):
    cur.execute(
        "INSERT INTO usuario (correo, contrasena_hash) VALUES (%s, %s)",
        (correo, contrasena_hash),
    )
    return cur.lastrowid


# ---------- sesión ----------

def crear_sesion(cur, usuario_id, token_hash, horas):
    cur.execute(
        "INSERT INTO sesion (usuario_id, token_hash, expira_en) "
        "VALUES (%s, %s, NOW() + INTERVAL %s HOUR)",
        (usuario_id, token_hash, horas),
    )


def usuario_por_token(cur, token_hash):
    """Usuario dueño de una sesión abierta y no vencida, o None."""
    cur.execute(
        "SELECT u.id, u.correo, u.rol, s.id AS sesion_id "
        "FROM sesion s JOIN usuario u ON u.id = s.usuario_id "
        "WHERE s.token_hash = %s AND s.cerrada_en IS NULL AND s.expira_en > NOW()",
        (token_hash,),
    )
    return cur.fetchone()


def cerrar_sesion(cur, sesion_id):
    cur.execute("UPDATE sesion SET cerrada_en = NOW() WHERE id = %s", (sesion_id,))


# ---------- perfil y metas ----------

def obtener_perfil(cur, usuario_id):
    """Perfil con sus metas, o None si el estudiante aún no lo configura."""
    cur.execute(
        "SELECT p.edad, p.sexo, p.peso_kg, p.estatura_cm, p.nivel_actividad, "
        "       p.objetivo, m.bmr_kcal, m.tdee_kcal, m.calorias_kcal, "
        "       m.proteina_g, m.carbohidratos_g, m.grasas_g "
        "FROM perfil p JOIN meta_nutricional m ON m.usuario_id = p.usuario_id "
        "WHERE p.usuario_id = %s",
        (usuario_id,),
    )
    return cur.fetchone()


def guardar_perfil(cur, usuario_id, p):
    """Inserta el perfil o, si ya existe, lo actualiza (HU02 CA3)."""
    cur.execute(
        "INSERT INTO perfil (usuario_id, edad, sexo, peso_kg, estatura_cm, "
        "                    nivel_actividad, objetivo) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE edad = VALUES(edad), sexo = VALUES(sexo), "
        "  peso_kg = VALUES(peso_kg), estatura_cm = VALUES(estatura_cm), "
        "  nivel_actividad = VALUES(nivel_actividad), objetivo = VALUES(objetivo)",
        (usuario_id, p["edad"], p["sexo"], p["peso_kg"], p["estatura_cm"],
         p["nivel_actividad"], p["objetivo"]),
    )


def guardar_metas(cur, usuario_id, m):
    cur.execute(
        "INSERT INTO meta_nutricional (usuario_id, bmr_kcal, tdee_kcal, calorias_kcal, "
        "                              proteina_g, carbohidratos_g, grasas_g) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE bmr_kcal = VALUES(bmr_kcal), "
        "  tdee_kcal = VALUES(tdee_kcal), calorias_kcal = VALUES(calorias_kcal), "
        "  proteina_g = VALUES(proteina_g), carbohidratos_g = VALUES(carbohidratos_g), "
        "  grasas_g = VALUES(grasas_g), calculado_en = NOW()",
        (usuario_id, m["bmr_kcal"], m["tdee_kcal"], m["calorias_kcal"],
         m["proteina_g"], m["carbohidratos_g"], m["grasas_g"]),
    )
