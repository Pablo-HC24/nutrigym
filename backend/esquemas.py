"""Formato y validación de los datos que llegan a la API (Pydantic).

Si un campo no cumple su tipo o su rango, FastAPI lanza un error de
validación; main.py lo convierte en una respuesta 400 que indica qué campo
corregir (HU02 CA2).
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

NivelActividad = Literal["sedentario", "ligero", "moderado", "intenso", "muy_intenso"]
Objetivo = Literal["perder_grasa", "mantener", "ganar_musculo"]


class RegistroEntrada(BaseModel):
    correo: str = Field(min_length=3, max_length=120)
    contrasena: str = Field(min_length=8, max_length=128)
    confirmacion: str = Field(max_length=128)


class LoginEntrada(BaseModel):
    correo: str = Field(max_length=120)
    contrasena: str = Field(max_length=128)


class PerfilEntrada(BaseModel):
    edad: int = Field(ge=16, le=80)
    sexo: Literal["M", "F"]
    peso_kg: float = Field(ge=30, le=250)
    estatura_cm: float = Field(ge=120, le=230)
    nivel_actividad: NivelActividad
    objetivo: Objetivo

    @field_validator("peso_kg", "estatura_cm")
    @classmethod
    def un_decimal(cls, valor: float) -> float:
        # La base guarda un decimal; se calcula con el mismo valor que se guarda.
        return round(valor, 1)


# Mensajes que ve el estudiante cuando un campo no pasa la validación.
MENSAJES_CAMPO = {
    "correo": "Ingresa tu correo institucional.",
    "contrasena": "La contraseña debe tener entre 8 y 128 caracteres.",
    "confirmacion": "Confirma tu contraseña.",
    "edad": "La edad debe estar entre 16 y 80 años.",
    "sexo": "Selecciona tu sexo biológico.",
    "peso_kg": "El peso debe estar entre 30 y 250 kg.",
    "estatura_cm": "La estatura debe estar entre 120 y 230 cm.",
    "nivel_actividad": "Selecciona tu nivel de actividad.",
    "objetivo": "Selecciona tu objetivo.",
}
