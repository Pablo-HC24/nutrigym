# Guía para defender el código del Sprint 01

El enunciado dice que el docente puede preguntar por la arquitectura, los métodos o la lógica del código generado con IA. Si alguien no sabe explicar el código, la implementación pierde validez (hasta −4). Esta guía sirve para que **cada integrante** pueda responder. Lean el código junto con ella; el backend son 3 archivos de Python (`app.py`, `basedatos.py` y `calculo.py`) más `basedatos.sql`.

## 1. Arquitectura en una frase

Cliente-servidor desacoplado: el navegador muestra páginas HTML que llaman con `fetch` a una **API REST en FastAPI**. La API valida los datos, aplica las reglas de negocio y guarda en **MariaDB** (el MySQL de XAMPP) usando SQL escrito a mano con PyMySQL.

Corresponde a los diagramas de componentes y de despliegue del capítulo 5:

- **Frontend web**: carpeta `web/`.
- **API REST**: `app.py`.
- **Acceso y permisos**: secciones 2 y 4 de `app.py` (contraseñas, tokens y la función `usuario_actual`).
- **Perfil y metas**: `calculo.py`.
- **Persistencia relacional**: `basedatos.py` y `basedatos.sql`.

## 2. Recorrido de una petición: guardar el perfil

1. `perfil.html` arma un JSON con los 6 campos y hace `PUT /api/perfil` con la cabecera `Authorization: Bearer <token>`.
2. FastAPI valida el JSON con `PerfilEntrada` (sección 1 de `app.py`): tipos, rangos y opciones. Si algo falla, el manejador `_error_validacion` responde **400** con `{"campos": {...}}` y la pantalla marca esos campos en rojo (HU02 CA2).
3. La dependencia `estudiante_actual` → `usuario_actual` calcula el SHA-256 del token y lo busca en la tabla `sesion` (abierta y no vencida). Si no está → **401**. Si el rol no es estudiante → **403**.
4. `calcular_metas` (`calculo.py`) aplica Mifflin-St Jeor, el factor de actividad y el del objetivo, y reparte los macronutrientes.
5. En **una sola transacción** se guardan el perfil y las metas (`INSERT … ON DUPLICATE KEY UPDATE`). Si falla la segunda parte, el `ROLLBACK` deshace también la primera.
6. Se responde 200 con el perfil y las metas, y el navegador pasa a `metas.html`.

## 3. Preguntas probables y respuestas

**¿Cómo guardan las contraseñas?**
Con `hashlib.scrypt`, una función de hash lenta a propósito, y una sal aleatoria de 16 bytes por usuario. En la base queda `scrypt$<sal>$<hash>`. Para iniciar sesión se vuelve a calcular el hash con la misma sal y se compara con `hmac.compare_digest`, que tarda lo mismo acierte o falle.

**¿Qué es el token y cómo se cierra la sesión?**
Es un texto aleatorio de 32 bytes (`secrets.token_urlsafe`) que se entrega al iniciar sesión. El navegador lo guarda en `localStorage` y lo envía en cada petición. La base guarda solo su SHA-256. Al cerrar sesión se llena `sesion.cerrada_en`, así que el mismo token ya no sirve (HU01 CA5). No usamos JWT porque un JWT no se puede invalidar antes de que venza sin guardar algo en la base.

**¿Cómo evitan la inyección SQL?**
Todos los valores van como parámetros `%s` de PyMySQL y nunca se concatenan al texto del SQL.

**¿Cómo se valida el correo institucional?**
Primero se normaliza: se quitan los espacios y se pasa a minúsculas. Luego se separa la parte después de la `@` y debe ser **exactamente** `aloe.ulima.edu.pe`. Por eso `x@aloe.ulima.edu.pe.hacker.com` se rechaza. El dominio se configura en `.env`.

**¿Por qué el correo duplicado da 409 y no 400?**
409 (Conflict) es el código estándar cuando el recurso ya existe. Además del `SELECT` previo, la restricción `UNIQUE` de la tabla protege el caso de dos registros al mismo tiempo. En ese caso se captura el error 1062 de MySQL. *(Nota para el grupo: el DoD lista 400, 401, 403, 404 y 500; conviene agregar 409 en el informe.)*

**¿Por qué el mismo mensaje si el correo no existe o la contraseña está mal?**
Para no revelar qué correos están registrados (enumeración de usuarios).

**¿Cómo impiden que un estudiante vea el perfil de otro?**
La ruta es `/api/perfil`, sin id. El id del usuario se saca del token en el servidor, así que no hay forma de pedir un perfil ajeno.

**¿Dónde se validan los rangos?**
En dos lugares: en la API (Pydantic, con mensaje por campo) y en la base de datos (`CHECK` en `basedatos.sql`). Aunque alguien inserte directo en MySQL, la base rechaza una edad de 200.

**¿Por qué los carbohidratos se calculan con decimales y no con lo redondeado?**
Se redondea solo al final. Si se restaran valores ya redondeados, en el ejemplo del mockup saldrían 408 g en vez de 407 g. Además se usa redondeo comercial (0,5 sube) porque `round()` de Python redondea al par: `round(2564.5)` da 2564.

**¿Pueden salir carbohidratos negativos?**
No dentro de los rangos permitidos. La meta mínima es 0,8 × 1,2 × BMR, y el 75 % de eso siempre supera los 7,2 kcal/kg que suman las proteínas. Hay una prueba con los valores extremos.

**¿Cómo prueban los criterios de aceptación?**
Con `pytest` contra una base aparte (`nutrigym_test`), usando el cliente de pruebas de FastAPI. Cada criterio tiene al menos un caso (`docs/casos_de_prueba.md`).

**¿Qué es una transacción y dónde la usan?**
Un grupo de operaciones que se confirma completo (`COMMIT`) o se deshace completo (`ROLLBACK`). Está en `transaccion()` de `basedatos.py` y se usa en cada ruta.

## 4. Tablas (para el diagrama de base de datos)

- `usuario` (id PK, correo UNIQUE, contrasena_hash, rol, creado_en)
- `sesion` (id PK, usuario_id FK → usuario, token_hash UNIQUE, creada_en, expira_en, cerrada_en)
- `perfil` (usuario_id PK y FK → usuario, edad, sexo, peso_kg, estatura_cm, nivel_actividad, objetivo, actualizado_en) con CHECK de rangos
- `meta_nutricional` (usuario_id PK y FK → perfil, bmr_kcal, tdee_kcal, calorias_kcal, proteina_g, carbohidratos_g, grasas_g, calculado_en)

Relaciones: usuario 1 — N sesion; usuario 1 — 0..1 perfil; perfil 1 — 1 meta_nutricional.

## 5. Guion de la demo (unos 4 minutos)

1. Registro con un correo de Gmail → mensaje de correo institucional (CA4).
2. Registro con `20240001@aloe.ulima.edu.pe` → mensaje de correo ya registrado (CA2).
3. Registro con un correo nuevo → cuenta creada (CA1).
4. Inicio de sesión con contraseña equivocada → «Correo o contraseña incorrectos» (CA3). Luego con la correcta.
5. Perfil con edad 15 → se marca el campo y no se guarda (HU02 CA2).
6. Perfil del mockup → 1655 / 2565 / 2822 kcal, 122 / 407 / 78 g (HU02 CA1).
7. Editar perfil: cambiar el peso → las metas se recalculan (HU02 CA3).
8. Cerrar sesión, volver a entrar → los datos siguen ahí; con el token viejo no se entra (CA5).
9. Mostrar en phpMyAdmin o en la consola de MySQL que la contraseña está con hash y que las metas están guardadas.
