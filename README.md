# NutriGym · Sprint 01

Incremento funcional del Sprint 01 del proyecto NutriGym (Ingeniería de Software I, sección 755, Grupo 4).

- **HU01 – Crear cuenta e iniciar sesión** (CA1 a CA5)
- **HU02 – Configurar el perfil y calcular metas nutricionales** (CA1 a CA3)

Arquitectura según la restricción 1.4.2 del informe: un frontend web (HTML, CSS y JavaScript), una API REST en Python (FastAPI) y la base relacional MySQL/MariaDB (XAMPP).

```
Navegador ──HTTP/JSON──► API REST (FastAPI) ──SQL──► MariaDB (XAMPP)
frontend/                backend/                   db/schema.sql
```

## Instalación (una sola vez por computadora)

1. Instala **XAMPP** y en su panel inicia **MySQL** (no hace falta Apache).
2. Instala **Python 3.11 o superior**.
3. En una terminal, dentro de esta carpeta:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m scripts.instalar_bd --datos-prueba
```

`instalar_bd` crea las bases `nutrigym` y `nutrigym_test`, crea un usuario de MySQL solo para la app (con contraseña aleatoria guardada en `.env`) y crea las tablas. `--datos-prueba` agrega el estudiante de la demo. Su correo y contraseña están en `scripts/datos_prueba.py`.

## Ejecutar

```bash
.venv\Scripts\python -m uvicorn backend.main:app --port 8077
```

Abre http://127.0.0.1:8077. La documentación automática de la API está en http://127.0.0.1:8077/docs.

## Pruebas

```bash
.venv\Scripts\python -m pytest -v
```

Las pruebas usan la base `nutrigym_test`; nunca tocan la de la demo. Son 31 en total: 9 del cálculo con valores de referencia calculados a mano y 22 de la API. Estas últimas cubren todos los criterios de aceptación y los criterios del DoD del Sprint 01. Ver [docs/casos_de_prueba.md](docs/casos_de_prueba.md).

## Estructura

| Archivo | Qué hace | Tarea del informe |
| --- | --- | --- |
| `db/schema.sql` | Tablas `usuario`, `sesion`, `perfil`, `meta_nutricional` con PK, FK, UNIQUE y CHECK | T01.2 |
| `backend/seguridad.py` | Hash de contraseñas (scrypt) y tokens de sesión | T01.3, T01.4 |
| `backend/main.py` | Rutas de la API, validación de dominio, middleware de autenticación y errores HTTP | T01.3, T01.4, T01.7 |
| `backend/calculo.py` | BMR (Mifflin-St Jeor), TDEE, meta calórica y macronutrientes | T01.6 |
| `backend/esquemas.py` | Validación de rangos y mensajes por campo | T01.7 |
| `backend/repositorio.py` | Todas las consultas SQL | T01.2, T01.7 |
| `frontend/index.html`, `registro.html` | Pantallas de inicio de sesión y registro | T01.5 |
| `frontend/perfil.html`, `metas.html` | Pantallas de perfil y resultado de metas | T01.8 |
| `tests/` | Casos de prueba de los criterios de aceptación | T01.9 |

## Rutas de la API

| Método | Ruta | Protección | Respuestas |
| --- | --- | --- | --- |
| POST | `/api/auth/registro` | pública | 201, 400 (dominio, contraseña), 409 (duplicado) |
| POST | `/api/auth/login` | pública | 200 con token, 401 |
| POST | `/api/auth/logout` | token | 200, 401 |
| GET | `/api/perfil` | token + rol estudiante | 200, 401, 403, 404 (sin perfil) |
| PUT | `/api/perfil` | token + rol estudiante | 200, 400 (campos fuera de rango), 401, 403 |

Las respuestas de error tienen siempre el formato `{"mensaje": "...", "campos": {"campo": "qué corregir"}}`.

## Uso de IA

Este código se generó con ayuda de Claude (Anthropic). Debe declararse en el Anexo C y respaldarse con capturas en el Anexo D del informe. Hay un borrador de la fila en [docs/anexo_c_borrador.md](docs/anexo_c_borrador.md). Antes de la exposición, cada integrante debe leer [docs/defensa.md](docs/defensa.md).
