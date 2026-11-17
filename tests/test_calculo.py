"""Valores de referencia del cálculo (HU02, tarea T01.6).

Cada caso se calculó a mano con las reglas de negocio del informe; la prueba
comprueba que el servicio da exactamente lo mismo.
"""
import pytest

from backend.calculo import calcular_bmr, calcular_metas, redondear


def test_mockup_sprint01_hombre_moderado_ganar_musculo():
    # BMR = 10·68 + 6,25·172 − 5·21 + 5 = 1655
    # TDEE = 1655 × 1,55 = 2565,25 → 2565
    # Meta = 2565,25 × 1,10 = 2821,78 → 2822
    # Proteína = 1,8 × 68 = 122,4 → 122
    # Grasas = 2821,78 × 0,25 / 9 = 78,38 → 78
    # Carbohidratos = (2821,78 − 122,4·4 − 78,38·9) / 4 = 406,67 → 407
    metas = calcular_metas(21, "M", 68, 172, "moderado", "ganar_musculo")
    assert metas.como_dict() == {
        "bmr_kcal": 1655, "tdee_kcal": 2565, "calorias_kcal": 2822,
        "proteina_g": 122, "carbohidratos_g": 407, "grasas_g": 78,
    }


def test_mujer_sedentaria_perder_grasa():
    # BMR = 10·60 + 6,25·160 − 5·25 − 161 = 1314
    # TDEE = 1314 × 1,2 = 1576,8 → 1577
    # Meta = 1576,8 × 0,80 = 1261,44 → 1261
    # Proteína = 108 g; grasas = 1261,44 × 0,25 / 9 = 35,04 → 35
    # Carbohidratos = (1261,44 − 432 − 315,36) / 4 = 128,52 → 129
    metas = calcular_metas(25, "F", 60, 160, "sedentario", "perder_grasa")
    assert metas.como_dict() == {
        "bmr_kcal": 1314, "tdee_kcal": 1577, "calorias_kcal": 1261,
        "proteina_g": 108, "carbohidratos_g": 129, "grasas_g": 35,
    }


def test_mantener_usa_el_tdee_como_meta():
    metas = calcular_metas(30, "M", 80, 180, "intenso", "mantener")
    # BMR = 800 + 1125 − 150 + 5 = 1780; TDEE = 1780 × 1,725 = 3070,5 → 3071
    # Proteína 144 g; grasas 3070,5 × 0,25 / 9 = 85,29 → 85
    # Carbohidratos = (3070,5 − 576 − 767,625) / 4 = 431,72 → 432
    assert metas.como_dict() == {
        "bmr_kcal": 1780, "tdee_kcal": 3071, "calorias_kcal": 3071,
        "proteina_g": 144, "carbohidratos_g": 432, "grasas_g": 85,
    }
    assert metas.calorias_kcal == metas.tdee_kcal


@pytest.mark.parametrize("sexo, esperado", [("M", 1655), ("F", 1489)])
def test_bmr_difiere_166_kcal_entre_sexos(sexo, esperado):
    assert calcular_bmr(68, 172, 21, sexo) == esperado


def test_redondeo_comercial():
    # round() de Python daría 2564 (redondeo bancario); la regla es 0,5 hacia arriba.
    assert redondear(2564.5) == 2565
    assert redondear(122.4) == 122


@pytest.mark.parametrize("edad, sexo, peso, estatura", [
    (80, "F", 250, 120),   # mucho peso y poca estatura: la proteína pesa más
    (80, "F", 30, 120),    # valores mínimos
    (16, "M", 250, 230),   # valores máximos
])
def test_carbohidratos_nunca_negativos_en_los_extremos(edad, sexo, peso, estatura):
    for actividad in ("sedentario", "muy_intenso"):
        for objetivo in ("perder_grasa", "ganar_musculo"):
            metas = calcular_metas(edad, sexo, peso, estatura, actividad, objetivo)
            assert metas.carbohidratos_g > 0
