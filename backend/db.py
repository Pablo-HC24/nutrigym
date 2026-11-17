"""Conexión a MySQL / MariaDB con PyMySQL.

Cada petición abre una conexión, trabaja dentro de una transacción y la cierra.
Si algo falla a mitad de camino se hace ROLLBACK y no queda nada a medias
(por ejemplo, un perfil guardado sin sus metas).
"""
from contextlib import contextmanager

import pymysql
import pymysql.cursors

from . import config


def conectar():
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,  # filas como diccionarios
        autocommit=False,
    )


@contextmanager
def transaccion():
    """Uso: `with transaccion() as cur: cur.execute(...)`."""
    conexion = conectar()
    try:
        with conexion.cursor() as cursor:
            yield cursor
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()
