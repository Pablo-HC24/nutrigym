# NutriGym · Sprint 01

Incremento funcional del Sprint 01 del proyecto NutriGym (Ingeniería de Software I, sección 755, Grupo 4).

- **HU01 – Crear cuenta e iniciar sesión** (CA1 a CA5)
- **HU02 – Configurar el perfil y calcular metas nutricionales** (CA1 a CA3)

## Archivos

```
NutriGym/
├── app.py          API REST: rutas, validación, contraseñas, sesión y errores
├── calculo.py      BMR, TDEE, meta calórica y macronutrientes
├── basedatos.py    conexión a MySQL y todas las consultas SQL
├── basedatos.sql   las 4 tablas (usuario, sesion, perfil, meta_nutricional)
├── instalar.py     crea la base y el estudiante de demo (se corre una vez)
├── web/            las 4 pantallas + estilos.css + api.js
├── pruebas/        31 pruebas automáticas de los criterios de aceptación
└── docs/           casos de prueba, guía de defensa y borrador del Anexo C
```

Arquitectura según la restricción 1.4.2 del informe: frontend web, API REST y base relacional.

```
Navegador (web/) ──HTTP/JSON──► API REST (app.py) ──SQL──► MySQL/MariaDB de XAMPP
```

## Instalación (una vez por computadora)

1. Instala **XAMPP** y en su panel inicia **MySQL** (Apache no hace falta).
2. Instala **Python 3.11 o superior**.
3. En una terminal, dentro de esta carpeta:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python instalar.py --datos-prueba
```

`instalar.py` crea las bases `nutrigym` y `nutrigym_test` y un usuario de MySQL solo para la app. La contraseña de ese usuario es aleatoria y queda guardada en `.env`. También crea las tablas y, con `--datos-prueba`, el estudiante de la demo, cuyo correo y contraseña están al inicio de `instalar.py`.

## Ejecutar

```bash
.venv\Scripts\python -m uvicorn app:app --port 8077
```

Abre http://127.0.0.1:8077. La API se documenta sola en http://127.0.0.1:8077/docs.

## Pruebas

```bash
.venv\Scripts\python -m pytest pruebas -v
```

Las pruebas usan la base `nutrigym_test`; nunca tocan la de la demo. Son 9 del cálculo, con valores calculados a mano, y 22 de la API, que cubren cada criterio de aceptación y el DoD del Sprint 01. Ver [docs/casos_de_prueba.md](docs/casos_de_prueba.md).

## Qué tarea del informe cubre cada archivo

| Archivo | Tareas |
| --- | --- |
| `basedatos.sql`, `basedatos.py` | T01.2 tablas y restricciones |
| `app.py` | T01.3 registro, T01.4 sesión y autenticación, T01.7 perfil con validación |
| `calculo.py` | T01.6 cálculo de BMR, TDEE y metas |
| `web/index.html`, `web/registro.html` | T01.5 pantallas de registro e inicio de sesión |
| `web/perfil.html`, `web/metas.html` | T01.8 pantallas de perfil y metas |
| `pruebas/` | T01.9 casos de prueba |

## Rutas de la API

| Método | Ruta | Quién puede | Respuestas |
| --- | --- | --- | --- |
| POST | `/api/auth/registro` | cualquiera | 201, 400 (dominio, contraseña), 409 (duplicado) |
| POST | `/api/auth/login` | cualquiera | 200 con token, 401 |
| POST | `/api/auth/logout` | con token | 200, 401 |
| GET | `/api/perfil` | estudiante con token | 200, 401, 403, 404 (sin perfil) |
| PUT | `/api/perfil` | estudiante con token | 200, 400 (fuera de rango), 401, 403 |

Las respuestas de error siempre tienen la forma `{"mensaje": "...", "campos": {"campo": "qué corregir"}}`.

## Uso de IA

Este código se hizo con ayuda de IA. Hay que declararlo en el Anexo C y respaldarlo con capturas en el Anexo D (borrador en [docs/anexo_c_borrador.md](docs/anexo_c_borrador.md)). Antes de la exposición, cada integrante debe leer [docs/defensa.md](docs/defensa.md).
