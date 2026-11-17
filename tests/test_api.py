"""Criterios de aceptación de HU01 y HU02 probados contra la API y MySQL reales.

Cada prueba lleva en su nombre el criterio que comprueba (ver docs/casos_de_prueba.md).
"""
from conftest import CONTRASENA, cabecera, iniciar_sesion, registrar

from backend.db import transaccion

PERFIL_MOCKUP = {
    "edad": 21, "sexo": "M", "peso_kg": 68, "estatura_cm": 172,
    "nivel_actividad": "moderado", "objetivo": "ganar_musculo",
}


# ---------------- HU01 ----------------

def test_hu01_ca1_registro_valido_y_luego_inicia_sesion(cliente):
    respuesta = registrar(cliente)
    assert respuesta.status_code == 201
    assert respuesta.json()["usuario"]["correo"] == "20240001@aloe.ulima.edu.pe"

    login = iniciar_sesion(cliente)
    assert login.status_code == 200
    assert login.json()["token"]
    assert login.json()["tiene_perfil"] is False


def test_hu01_ca1_la_contrasena_se_guarda_con_hash(cliente):
    registrar(cliente)
    with transaccion() as cur:
        cur.execute("SELECT contrasena_hash FROM usuario")
        guardado = cur.fetchone()["contrasena_hash"]
    assert CONTRASENA not in guardado
    assert guardado.startswith("scrypt$")


def test_hu01_ca1_correo_se_normaliza_a_minusculas(cliente):
    registrar(cliente, correo="  20240001@ALOE.ulima.edu.pe ")
    assert iniciar_sesion(cliente, correo="20240001@aloe.ulima.edu.pe").status_code == 200


def test_hu01_ca2_correo_duplicado(cliente):
    registrar(cliente)
    respuesta = registrar(cliente)
    assert respuesta.status_code == 409
    assert respuesta.json()["mensaje"] == "Este correo ya está registrado. Inicia sesión."
    with transaccion() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM usuario")
        assert cur.fetchone()["n"] == 1


def test_hu01_ca3_contrasena_incorrecta(cliente):
    registrar(cliente)
    respuesta = iniciar_sesion(cliente, contrasena="otraClave999")
    assert respuesta.status_code == 401
    assert respuesta.json()["mensaje"] == "Correo o contraseña incorrectos."
    assert "token" not in respuesta.json()


def test_hu01_ca3_correo_no_registrado_da_el_mismo_mensaje(cliente):
    respuesta = iniciar_sesion(cliente, correo="99999999@aloe.ulima.edu.pe")
    assert respuesta.status_code == 401
    assert respuesta.json()["mensaje"] == "Correo o contraseña incorrectos."


def test_hu01_ca4_correo_no_institucional(cliente):
    respuesta = registrar(cliente, correo="ramon.ruiz@gmail.com")
    assert respuesta.status_code == 400
    assert "aloe.ulima.edu.pe" in respuesta.json()["campos"]["correo"]
    with transaccion() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM usuario")
        assert cur.fetchone()["n"] == 0


def test_hu01_ca4_subdominio_falso_no_pasa(cliente):
    respuesta = registrar(cliente, correo="x@aloe.ulima.edu.pe.hacker.com")
    assert respuesta.status_code == 400


def test_hu01_contrasenas_distintas(cliente):
    respuesta = cliente.post("/api/auth/registro", json={
        "correo": "20240001@aloe.ulima.edu.pe",
        "contrasena": "Clave2026segura", "confirmacion": "Clave2026otra",
    })
    assert respuesta.status_code == 400
    assert "confirmacion" in respuesta.json()["campos"]


def test_hu01_contrasena_corta(cliente):
    respuesta = registrar(cliente, contrasena="corta")
    assert respuesta.status_code == 400
    assert "contrasena" in respuesta.json()["campos"]


def test_hu01_ca5_cerrar_sesion_invalida_el_token(cliente, token):
    assert cliente.post("/api/auth/logout", headers=cabecera(token)).status_code == 200
    respuesta = cliente.get("/api/perfil", headers=cabecera(token))
    assert respuesta.status_code == 401


def test_hu01_sin_token_no_hay_acceso(cliente):
    assert cliente.get("/api/perfil").status_code == 401
    assert cliente.get("/api/perfil", headers=cabecera("inventado")).status_code == 401


def test_hu01_sesion_vencida_no_sirve(cliente, token):
    with transaccion() as cur:
        cur.execute("UPDATE sesion SET expira_en = NOW() - INTERVAL 1 MINUTE")
    assert cliente.get("/api/perfil", headers=cabecera(token)).status_code == 401


# ---------------- HU02 ----------------

def test_hu02_ca1_calculo_de_metas_y_persistencia(cliente, token):
    respuesta = cliente.put("/api/perfil", json=PERFIL_MOCKUP, headers=cabecera(token))
    assert respuesta.status_code == 200
    assert respuesta.json()["metas"] == {
        "bmr_kcal": 1655, "tdee_kcal": 2565, "calorias_kcal": 2822,
        "proteina_g": 122, "carbohidratos_g": 407, "grasas_g": 78,
    }
    with transaccion() as cur:
        cur.execute("SELECT calorias_kcal FROM meta_nutricional")
        assert cur.fetchone()["calorias_kcal"] == 2822


def test_hu02_ca2_fuera_de_rango_senala_campos_y_no_guarda(cliente, token):
    malo = {**PERFIL_MOCKUP, "edad": 15, "peso_kg": 251, "estatura_cm": 119}
    respuesta = cliente.put("/api/perfil", json=malo, headers=cabecera(token))
    assert respuesta.status_code == 400
    campos = respuesta.json()["campos"]
    assert set(campos) == {"edad", "peso_kg", "estatura_cm"}
    assert campos["edad"] == "La edad debe estar entre 16 y 80 años."
    assert cliente.get("/api/perfil", headers=cabecera(token)).status_code == 404


def test_hu02_ca2_limites_exactos_si_son_validos(cliente, token):
    for edad, peso, estatura in ((16, 30, 120), (80, 250, 230)):
        datos = {**PERFIL_MOCKUP, "edad": edad, "peso_kg": peso, "estatura_cm": estatura}
        assert cliente.put("/api/perfil", json=datos, headers=cabecera(token)).status_code == 200


def test_hu02_ca2_opciones_no_validas(cliente, token):
    malo = {**PERFIL_MOCKUP, "sexo": "X", "nivel_actividad": "extremo"}
    respuesta = cliente.put("/api/perfil", json=malo, headers=cabecera(token))
    assert respuesta.status_code == 400
    assert set(respuesta.json()["campos"]) == {"sexo", "nivel_actividad"}


def test_hu02_ca2_la_base_tambien_rechaza_fuera_de_rango():
    # Aunque alguien salte la API, el CHECK de MySQL/MariaDB lo impide.
    import pymysql
    import pytest
    with pytest.raises(pymysql.err.OperationalError):
        with transaccion() as cur:
            cur.execute("INSERT INTO usuario (correo, contrasena_hash) VALUES ('a@b.c', 'x')")
            cur.execute(
                "INSERT INTO perfil VALUES (LAST_INSERT_ID(), 200, 'M', 68, 172, "
                "'moderado', 'mantener', NOW())"
            )


def test_hu02_ca3_actualizar_recalcula(cliente, token):
    cliente.put("/api/perfil", json=PERFIL_MOCKUP, headers=cabecera(token))
    cambio = {**PERFIL_MOCKUP, "peso_kg": 75, "objetivo": "mantener"}
    respuesta = cliente.put("/api/perfil", json=cambio, headers=cabecera(token))
    metas = respuesta.json()["metas"]
    # BMR = 750 + 1075 − 105 + 5 = 1725; TDEE = 1725 × 1,55 = 2673,75 → 2674
    assert metas["bmr_kcal"] == 1725
    assert metas["calorias_kcal"] == 2674
    assert metas["proteina_g"] == 135
    with transaccion() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM perfil")
        assert cur.fetchone()["n"] == 1


def test_dod_datos_siguen_tras_cerrar_e_iniciar_sesion(cliente, token):
    cliente.put("/api/perfil", json=PERFIL_MOCKUP, headers=cabecera(token))
    cliente.post("/api/auth/logout", headers=cabecera(token))
    nuevo = iniciar_sesion(cliente).json()
    assert nuevo["tiene_perfil"] is True
    respuesta = cliente.get("/api/perfil", headers=cabecera(nuevo["token"]))
    assert respuesta.json()["perfil"]["peso_kg"] == 68.0
    assert respuesta.json()["metas"]["calorias_kcal"] == 2822


def test_dod_un_estudiante_no_ve_el_perfil_de_otro(cliente, token):
    cliente.put("/api/perfil", json=PERFIL_MOCKUP, headers=cabecera(token))
    registrar(cliente, correo="20249999@aloe.ulima.edu.pe")
    otro = iniciar_sesion(cliente, correo="20249999@aloe.ulima.edu.pe").json()["token"]
    # El otro estudiante solo puede pedir "mi perfil": no existe ruta con id ajeno.
    assert cliente.get("/api/perfil", headers=cabecera(otro)).status_code == 404
    otro_perfil = {**PERFIL_MOCKUP, "peso_kg": 90}
    cliente.put("/api/perfil", json=otro_perfil, headers=cabecera(otro))
    mio = cliente.get("/api/perfil", headers=cabecera(token)).json()
    assert mio["perfil"]["peso_kg"] == 68.0


def test_dod_solo_estudiantes_usan_el_perfil(cliente, token):
    with transaccion() as cur:
        cur.execute("UPDATE usuario SET rol = 'entrenador'")
    respuesta = cliente.get("/api/perfil", headers=cabecera(token))
    assert respuesta.status_code == 403
