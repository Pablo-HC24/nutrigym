-- NutriGym - Sprint 01 (HU01 y HU02)
-- Motor: MySQL / MariaDB (XAMPP). Tablas InnoDB para tener llaves foraneas.
-- Los rangos de HU02 se validan en la API y tambien aqui (CHECK), asi la base
-- de datos nunca guarda un perfil fuera de rango aunque alguien inserte a mano.

CREATE TABLE IF NOT EXISTS usuario (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    correo          VARCHAR(120) NOT NULL,
    contrasena_hash VARCHAR(255) NOT NULL,
    rol             VARCHAR(30)  NOT NULL DEFAULT 'estudiante',
    creado_en       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_usuario_correo UNIQUE (correo),
    CONSTRAINT ck_usuario_rol CHECK (rol IN ('estudiante', 'administrador_cafeteria',
                                             'entrenador', 'administrador_sistema'))
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- Cada inicio de sesion crea una fila. El navegador guarda el token y la base
-- guarda solo su hash SHA-256. Cerrar sesion llena cerrada_en (HU01 CA5).
CREATE TABLE IF NOT EXISTS sesion (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT      NOT NULL,
    token_hash CHAR(64) NOT NULL,
    creada_en  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expira_en  DATETIME NOT NULL,
    cerrada_en DATETIME NULL,
    CONSTRAINT uq_sesion_token UNIQUE (token_hash),
    CONSTRAINT fk_sesion_usuario FOREIGN KEY (usuario_id)
        REFERENCES usuario (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- Un perfil por estudiante: la llave primaria es la misma del usuario.
CREATE TABLE IF NOT EXISTS perfil (
    usuario_id      INT              PRIMARY KEY,
    edad            TINYINT UNSIGNED NOT NULL,
    sexo            CHAR(1)          NOT NULL,
    peso_kg         DECIMAL(4, 1)    NOT NULL,
    estatura_cm     DECIMAL(4, 1)    NOT NULL,
    nivel_actividad VARCHAR(15)      NOT NULL,
    objetivo        VARCHAR(15)      NOT NULL,
    actualizado_en  DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP
                                     ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_perfil_usuario FOREIGN KEY (usuario_id)
        REFERENCES usuario (id) ON DELETE CASCADE,
    CONSTRAINT ck_perfil_edad     CHECK (edad BETWEEN 16 AND 80),
    CONSTRAINT ck_perfil_sexo     CHECK (sexo IN ('M', 'F')),
    CONSTRAINT ck_perfil_peso     CHECK (peso_kg BETWEEN 30 AND 250),
    CONSTRAINT ck_perfil_estatura CHECK (estatura_cm BETWEEN 120 AND 230),
    CONSTRAINT ck_perfil_actividad CHECK (nivel_actividad IN
        ('sedentario', 'ligero', 'moderado', 'intenso', 'muy_intenso')),
    CONSTRAINT ck_perfil_objetivo CHECK (objetivo IN
        ('perder_grasa', 'mantener', 'ganar_musculo'))
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- Metas calculadas a partir del perfil. Depende del perfil: sin perfil no hay metas.
CREATE TABLE IF NOT EXISTS meta_nutricional (
    usuario_id      INT               PRIMARY KEY,
    bmr_kcal        SMALLINT UNSIGNED NOT NULL,
    tdee_kcal       SMALLINT UNSIGNED NOT NULL,
    calorias_kcal   SMALLINT UNSIGNED NOT NULL,
    proteina_g      SMALLINT UNSIGNED NOT NULL,
    carbohidratos_g SMALLINT UNSIGNED NOT NULL,
    grasas_g        SMALLINT UNSIGNED NOT NULL,
    calculado_en    DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP
                                      ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_meta_perfil FOREIGN KEY (usuario_id)
        REFERENCES perfil (usuario_id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;
