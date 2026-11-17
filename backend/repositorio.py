"""Consultas SQL de NutriGym (capa de persistencia).

Todas las funciones reciben el cursor de una transacción abierta (ver db.py),
así varias operaciones se confirman o se deshacen juntas.
Los valores van siempre como parámetros (%s), nunca pegados al texto del SQL:
eso evita la inyección SQL.
"""


# ---------- usuario ----------

def buscar_usuario_por_correo(cur, correo: str):
    cur.execute(
        "SELECT id, correo, contrasena_hash, rol FROM usuario WHERE correo = %s",
        (correo,),
    )
    return cur.fetchone()


def crear_usuario(cur, correo: str, contrasena_hash: str) -> int:
    cur.execute(
        "INSERT INTO usuario (correo, contrasena_hash) VALUES (%s, %s)",
        (correo, contrasena_hash),
    )
    return cur.lastrowid


# ---------- sesión ----------

def crear_sesion(cur, usuario_id: int, token_hash: str, horas: int) -> None:
    cur.execute(
        "INSERT INTO sesion (usuario_id, token_hash, expira_en) "
        "VALUES (%s, %s, NOW() + INTERVAL %s HOUR)",
        (usuario_id, token_hash, horas),
    )


def usuario_por_token(cur, token_hash: str):
    """Usuario dueño de una sesión abierta y no vencida, o None."""
    cur.execute(
        "SELECT u.id, u.correo, u.rol, s.id AS sesion_id "
        "FROM sesion s JOIN usuario u ON u.id = s.usuario_id "
        "WHERE s.token_hash = %s AND s.cerrada_en IS NULL AND s.expira_en > NOW()",
        (token_hash,),
    )
    return cur.fetchone()


def cerrar_sesion(cur, sesion_id: int) -> None:
    cur.execute("UPDATE sesion SET cerrada_en = NOW() WHERE id = %s", (sesion_id,))


# ---------- perfil y metas ----------

def obtener_perfil_con_metas(cur, usuario_id: int):
    cur.execute(
        "SELECT p.edad, p.sexo, p.peso_kg, p.estatura_cm, p.nivel_actividad, "
        "       p.objetivo, p.actualizado_en, "
        "       m.bmr_kcal, m.tdee_kcal, m.calorias_kcal, m.proteina_g, "
        "       m.carbohidratos_g, m.grasas_g "
        "FROM perfil p JOIN meta_nutricional m ON m.usuario_id = p.usuario_id "
        "WHERE p.usuario_id = %s",
        (usuario_id,),
    )
    return cur.fetchone()


def tiene_perfil(cur, usuario_id: int) -> bool:
    cur.execute("SELECT 1 FROM perfil WHERE usuario_id = %s", (usuario_id,))
    return cur.fetchone() is not None


def guardar_perfil(cur, usuario_id: int, perfil: dict) -> None:
    """Inserta el perfil o, si ya existe, lo actualiza (HU02 CA3)."""
    cur.execute(
        "INSERT INTO perfil (usuario_id, edad, sexo, peso_kg, estatura_cm, "
        "                    nivel_actividad, objetivo) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE edad = VALUES(edad), sexo = VALUES(sexo), "
        "  peso_kg = VALUES(peso_kg), estatura_cm = VALUES(estatura_cm), "
        "  nivel_actividad = VALUES(nivel_actividad), objetivo = VALUES(objetivo)",
        (
            usuario_id,
            perfil["edad"],
            perfil["sexo"],
            perfil["peso_kg"],
            perfil["estatura_cm"],
            perfil["nivel_actividad"],
            perfil["objetivo"],
        ),
    )


def guardar_metas(cur, usuario_id: int, metas: dict) -> None:
    cur.execute(
        "INSERT INTO meta_nutricional (usuario_id, bmr_kcal, tdee_kcal, calorias_kcal, "
        "                              proteina_g, carbohidratos_g, grasas_g) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE bmr_kcal = VALUES(bmr_kcal), "
        "  tdee_kcal = VALUES(tdee_kcal), calorias_kcal = VALUES(calorias_kcal), "
        "  proteina_g = VALUES(proteina_g), carbohidratos_g = VALUES(carbohidratos_g), "
        "  grasas_g = VALUES(grasas_g), calculado_en = NOW()",
        (
            usuario_id,
            metas["bmr_kcal"],
            metas["tdee_kcal"],
            metas["calorias_kcal"],
            metas["proteina_g"],
            metas["carbohidratos_g"],
            metas["grasas_g"],
        ),
    )
