"""Servicio de cálculo de metas nutricionales (HU02, tarea T01.6).

Reglas de negocio tomadas del informe (Capítulo 3, HU02):
- BMR (Mifflin et al., 1990): 10 × peso + 6,25 × estatura − 5 × edad + 5 (hombres)
  o − 161 (mujeres).
- TDEE = BMR × factor de actividad.
- Meta calórica = TDEE × factor del objetivo.
- Proteína 1,8 g por kg; grasas 25 % de la meta; carbohidratos, lo que resta.

Se calcula con todos los decimales y se redondea solo al final, para que los
gramos de carbohidratos salgan de las calorías exactas y no de valores ya
redondeados.
"""
from dataclasses import asdict, dataclass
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

PROTEINA_G_POR_KG = 1.8
PORCENTAJE_GRASAS = 0.25
KCAL_POR_G_PROTEINA = 4
KCAL_POR_G_CARBOHIDRATO = 4
KCAL_POR_G_GRASA = 9


@dataclass(frozen=True)
class Metas:
    bmr_kcal: int
    tdee_kcal: int
    calorias_kcal: int
    proteina_g: int
    carbohidratos_g: int
    grasas_g: int

    def como_dict(self) -> dict:
        return asdict(self)


def redondear(valor: float) -> int:
    """Redondeo comercial (0,5 sube). `round()` de Python usa redondeo bancario.

    Primero se recorta a 6 decimales para que un float como 3070,4999999999995
    (que en realidad es 1780 × 1,725 = 3070,5) se trate como 3070,5.
    """
    limpio = Decimal(str(round(valor, 6)))
    return int(limpio.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calcular_bmr(peso_kg: float, estatura_cm: float, edad: int, sexo: str) -> float:
    base = 10 * peso_kg + 6.25 * estatura_cm - 5 * edad
    return base + 5 if sexo == "M" else base - 161


def calcular_metas(
    edad: int,
    sexo: str,
    peso_kg: float,
    estatura_cm: float,
    nivel_actividad: str,
    objetivo: str,
) -> Metas:
    bmr = calcular_bmr(peso_kg, estatura_cm, edad, sexo)
    tdee = bmr * FACTORES_ACTIVIDAD[nivel_actividad]
    calorias = tdee * FACTORES_OBJETIVO[objetivo]

    proteina_g = PROTEINA_G_POR_KG * peso_kg
    grasas_g = calorias * PORCENTAJE_GRASAS / KCAL_POR_G_GRASA
    kcal_restantes = (
        calorias - proteina_g * KCAL_POR_G_PROTEINA - grasas_g * KCAL_POR_G_GRASA
    )
    carbohidratos_g = kcal_restantes / KCAL_POR_G_CARBOHIDRATO

    return Metas(
        bmr_kcal=redondear(bmr),
        tdee_kcal=redondear(tdee),
        calorias_kcal=redondear(calorias),
        proteina_g=redondear(proteina_g),
        carbohidratos_g=redondear(carbohidratos_g),
        grasas_g=redondear(grasas_g),
    )
