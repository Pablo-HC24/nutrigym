import pytest

from calculo import calcular_bmr, calcular_metas, redondear


def test_mockup_sprint01_hombre_moderado_ganar_musculo():
    metas = calcular_metas(21, "M", 68, 172, "moderado", "ganar_musculo")
    assert metas == {
        "bmr_kcal": 1655, "tdee_kcal": 2565, "calorias_kcal": 2822,
        "proteina_g": 122, "carbohidratos_g": 407, "grasas_g": 78,
    }


def test_mujer_sedentaria_perder_grasa():
    metas = calcular_metas(25, "F", 60, 160, "sedentario", "perder_grasa")
    assert metas == {
        "bmr_kcal": 1314, "tdee_kcal": 1577, "calorias_kcal": 1261,
        "proteina_g": 108, "carbohidratos_g": 129, "grasas_g": 35,
    }


def test_mantener_usa_el_tdee_como_meta():
    metas = calcular_metas(30, "M", 80, 180, "intenso", "mantener")
    assert metas == {
        "bmr_kcal": 1780, "tdee_kcal": 3071, "calorias_kcal": 3071,
        "proteina_g": 144, "carbohidratos_g": 432, "grasas_g": 85,
    }
    assert metas["calorias_kcal"] == metas["tdee_kcal"]


@pytest.mark.parametrize("sexo, esperado", [("M", 1655), ("F", 1489)])
def test_bmr_difiere_166_kcal_entre_sexos(sexo, esperado):
    assert calcular_bmr(68, 172, 21, sexo) == esperado


def test_redondeo_comercial():
    assert redondear(2564.5) == 2565
    assert redondear(122.4) == 122


@pytest.mark.parametrize("edad, sexo, peso, estatura", [
    (80, "F", 250, 120),
    (80, "F", 30, 120),
    (16, "M", 250, 230),
])
def test_carbohidratos_nunca_negativos_en_los_extremos(edad, sexo, peso, estatura):
    for actividad in ("sedentario", "muy_intenso"):
        for objetivo in ("perder_grasa", "ganar_musculo"):
            metas = calcular_metas(edad, sexo, peso, estatura, actividad, objetivo)
            assert metas["carbohidratos_g"] > 0
