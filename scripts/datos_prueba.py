"""Datos de prueba para la demostración del Sprint 01.

Crea (o deja como está) un estudiante con el perfil del mockup del Sprint 01:
21 años, masculino, 68 kg, 172 cm, actividad moderada, ganar músculo.
Valores de referencia calculados a mano: BMR 1655, TDEE 2565, meta 2822 kcal,
proteína 122 g, carbohidratos 407 g, grasas 78 g.

Son datos ficticios solo para la demo local; no es una cuenta real.
"""
from backend import repositorio
from backend.calculo import calcular_metas
from backend.db import transaccion
from backend.seguridad import hashear_contrasena

CORREO_DEMO = "20240001@aloe.ulima.edu.pe"
CONTRASENA_DEMO = "NutriGym2026"
PERFIL_DEMO = {
    "edad": 21,
    "sexo": "M",
    "peso_kg": 68.0,
    "estatura_cm": 172.0,
    "nivel_actividad": "moderado",
    "objetivo": "ganar_musculo",
}


def cargar() -> None:
    with transaccion() as cur:
        usuario = repositorio.buscar_usuario_por_correo(cur, CORREO_DEMO)
        if usuario:
            usuario_id = usuario["id"]
        else:
            usuario_id = repositorio.crear_usuario(
                cur, CORREO_DEMO, hashear_contrasena(CONTRASENA_DEMO)
            )
        repositorio.guardar_perfil(cur, usuario_id, PERFIL_DEMO)
        repositorio.guardar_metas(cur, usuario_id, calcular_metas(**PERFIL_DEMO).como_dict())
    print(f"Estudiante de prueba listo: {CORREO_DEMO} (contraseña en scripts/datos_prueba.py)")


if __name__ == "__main__":
    cargar()
