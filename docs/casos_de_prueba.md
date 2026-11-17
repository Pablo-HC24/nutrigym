# Casos de prueba del Sprint 01

El DoD exige documentar cada escenario Gherkin con los datos usados, el resultado esperado, el resultado obtenido y el estado. Todas las pruebas son automáticas (`pytest -v`) y corren contra la API y la base MariaDB de pruebas (`nutrigym_test`).

Última ejecución: 16/11/2026, 31 de 31 aprobadas. También se probó a mano en el navegador el recorrido completo: registro con correo de Gmail rechazado, correo duplicado, registro válido, contraseña incorrecta, perfil fuera de rango, perfil válido, metas, edición y cierre de sesión.

## HU01 – Crear cuenta e iniciar sesión

| ID | Criterio | Datos usados | Resultado esperado | Resultado obtenido | Estado |
| --- | --- | --- | --- | --- | --- |
| CP01 | CA1 Registro válido | 20240001@aloe.ulima.edu.pe / Clave2026segura | 201; después el login devuelve un token | 201; login 200 con token | Aprobado |
| CP02 | CA1 Hash de contraseña | El mismo registro | La tabla `usuario` no contiene la contraseña en texto plano | Se guarda `scrypt$sal$hash` | Aprobado |
| CP03 | CA1 Correo con mayúsculas y espacios | "  20240001@ALOE.ulima.edu.pe " | Se guarda en minúsculas y se puede iniciar sesión | Login 200 | Aprobado |
| CP04 | CA2 Correo duplicado | El mismo correo dos veces | 409 «Este correo ya está registrado. Inicia sesión.» y una sola fila | 409, 1 fila | Aprobado |
| CP05 | CA3 Contraseña incorrecta | Correo registrado + otraClave999 | 401 «Correo o contraseña incorrectos.» sin token | 401, sin token | Aprobado |
| CP06 | CA3 Correo no registrado | 99999999@aloe.ulima.edu.pe | 401 con el mismo mensaje (no revela si el correo existe) | 401 | Aprobado |
| CP07 | CA4 Correo no institucional | ramon.ruiz@gmail.com | 400, el campo correo indica @aloe.ulima.edu.pe y no se crea la cuenta | 400, 0 filas | Aprobado |
| CP08 | CA4 Dominio falso | x@aloe.ulima.edu.pe.hacker.com | 400 | 400 | Aprobado |
| CP09 | Validación | La contraseña y la confirmación no coinciden | 400 en el campo confirmación | 400 | Aprobado |
| CP10 | Validación | Contraseña «corta» | 400 en el campo contraseña | 400 | Aprobado |
| CP11 | CA5 Cierre de sesión | Logout y luego GET /api/perfil con el mismo token | 401 | 401 | Aprobado |
| CP12 | Seguridad | Sin token o con un token inventado | 401 | 401 | Aprobado |
| CP13 | Seguridad | Sesión con `expira_en` ya pasado | 401 | 401 | Aprobado |

## HU02 – Configurar el perfil y calcular metas

| ID | Criterio | Datos usados | Resultado esperado | Resultado obtenido | Estado |
| --- | --- | --- | --- | --- | --- |
| CP14 | CA1 Cálculo de metas | 21 años, M, 68 kg, 172 cm, moderado, ganar músculo | BMR 1655, TDEE 2565, meta 2822, P 122 g, C 407 g, G 78 g, guardados en `meta_nutricional` | Igual | Aprobado |
| CP15 | CA2 Fuera de rango | Edad 15, peso 251, estatura 119 | 400; se marcan exactamente edad, peso y estatura; no se guarda | 400, 3 campos, sin perfil | Aprobado |
| CP16 | CA2 Límites exactos | (16, 30, 120) y (80, 250, 230) | 200 | 200 | Aprobado |
| CP17 | CA2 Opciones no válidas | sexo «X», actividad «extremo» | 400 en sexo y nivel_actividad | 400 | Aprobado |
| CP18 | CA2 Integridad en la base | INSERT directo con edad 200 | MariaDB rechaza por CHECK | Rechazado | Aprobado |
| CP19 | CA3 Actualización | Peso de 68 a 75 y objetivo mantener | Recalcula: BMR 1725, meta 2674, P 135 g; sigue habiendo un solo perfil | Igual | Aprobado |

## Criterios adicionales del DoD (Sprint 01)

| ID | Criterio | Datos usados | Resultado esperado | Resultado obtenido | Estado |
| --- | --- | --- | --- | --- | --- |
| CP20 | Persistencia | Guardar perfil, cerrar sesión y volver a entrar | `tiene_perfil` = true y las mismas metas | Igual | Aprobado |
| CP21 | Privacidad | Dos estudiantes con su propio token | Cada uno ve solo su perfil; el segundo no altera el del primero | Igual | Aprobado |
| CP22 | Rol | Usuario con rol entrenador | 403 en /api/perfil | 403 | Aprobado |

## Valores de referencia calculados a mano (T01.6)

| Caso | BMR | TDEE | Meta | Proteína | Carbohidratos | Grasas |
| --- | --- | --- | --- | --- | --- | --- |
| 21, M, 68 kg, 172 cm, moderado, ganar músculo | 1655 | 2565 | 2822 | 122 | 407 | 78 |
| 25, F, 60 kg, 160 cm, sedentario, perder grasa | 1314 | 1577 | 1261 | 108 | 129 | 35 |
| 30, M, 80 kg, 180 cm, intenso, mantener | 1780 | 3071 | 3071 | 144 | 432 | 85 |

Desarrollo del primer caso: BMR = 10·68 + 6,25·172 − 5·21 + 5 = 1655. TDEE = 1655 × 1,55 = 2565,25. Meta = 2565,25 × 1,10 = 2821,78. Proteína = 1,8 × 68 = 122,4 g. Grasas = 2821,78 × 0,25 / 9 = 78,4 g. Carbohidratos = (2821,78 − 122,4·4 − 78,4·9) / 4 = 406,7 g.
