"""Cálculo de metas nutricionales (HU02, tarea T01.6).

Reglas de negocio del informe (Capítulo 3, HU02):
- BMR (Mifflin et al., 1990): 10 × peso + 6,25 × estatura − 5 × edad + 5 (hombres)
  o − 161 (mujeres).
- TDEE = BMR × factor de actividad.
- Meta calórica = TDEE × factor del objetivo.
- Proteína 1,8 g por kg; grasas 25 % de la meta; carbohidratos, lo que resta.

Se calcula con todos los decimales y se redondea solo al final, para que los
carbohidratos salgan de las calorías exactas y no de valores ya redondeados.
"""
from decimal import ROUND_HALF_UP, Decimal

FACTORES_ACTIVIDAD = {
    "sedentario": 1.2,
    "ligero": 1.375,
    "moderado": 1.55,
    "intenso": 1.725,
    "muy_intenso": 1.9,
}

FACTORES_OBJETIVO = {
    "perder_grasa": 0.80,
    "mantener": 1.00,
    "ganar_musculo": 1.10,
}


def redondear(valor):
    """Redondeo comercial (0,5 sube). `round()` de Python redondea al par.

    Primero se recorta a 6 decimales para que un float como 3070,4999999999995
    (que en realidad es 1780 × 1,725 = 3070,5) se trate como 3070,5.
    """
    limpio = Decimal(str(round(valor, 6)))
    return int(limpio.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calcular_bmr(peso_kg, estatura_cm, edad, sexo):
    base = 10 * peso_kg + 6.25 * estatura_cm - 5 * edad
    return base + 5 if sexo == "M" else base - 161


def calcular_metas(edad, sexo, peso_kg, estatura_cm, nivel_actividad, objetivo):
    """Devuelve un diccionario con BMR, TDEE, calorías y gramos de cada macro."""
    bmr = calcular_bmr(peso_kg, estatura_cm, edad, sexo)
    tdee = bmr * FACTORES_ACTIVIDAD[nivel_actividad]
    calorias = tdee * FACTORES_OBJETIVO[objetivo]

    proteina_g = 1.8 * peso_kg
    grasas_g = calorias * 0.25 / 9                           # 9 kcal por gramo de grasa
    carbohidratos_g = (calorias - proteina_g * 4 - grasas_g * 9) / 4  # 4 kcal por gramo

    return {
        "bmr_kcal": redondear(bmr),
        "tdee_kcal": redondear(tdee),
        "calorias_kcal": redondear(calorias),
        "proteina_g": redondear(proteina_g),
        "carbohidratos_g": redondear(carbohidratos_g),
        "grasas_g": redondear(grasas_g),
    }
