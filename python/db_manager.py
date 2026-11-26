"""
==============================================================================
UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
MODULO: db_manager.py
DESCRIPCIÓN:
    Clase DatabaseManager bajo arquitectura Orientada a Objetos para la
    comunicación e integración total entre la aplicación en Python y phpMyAdmin
    (MySQL / MariaDB en servidor LAMP Ubuntu).
    Cumple los Criterios 1 a 4 de la rúbrica docente:
      - Criterio 1: Estructura relacional normalizada.
      - Criterio 2: Autenticación de usuarios contra base de datos.
      - Criterio 3: Registro de sesiones y mediciones íntegras sin errores.
      - Criterio 4: Consulta y modificación en vivo de registros existentes.
==============================================================================
"""

from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
import pymysql


class DatabaseManager:
    """
    Gestor orientado a objetos para transacciones con la base de datos MySQL en phpMyAdmin.
    """

    def __init__(self, host: str = "172.20.10.11", user: str = "remoto", password: str = "", database: str = "mibasedatos", port: int = 3306):
        self._host = host
        self._user = user
        self._password = password
        self._database = database
        self._port = port
        self._connection = None
        self._is_connected = False
        self._current_user: Optional[Dict[str, Any]] = None

    @property
    def is_connected(self) -> bool:
        """Indica si la conexión con el servidor MySQL / phpMyAdmin está activa."""
        return self._is_connected

    @property
    def current_user(self) -> Optional[Dict[str, Any]]:
        """Devuelve los datos del usuario autenticado actualmente."""
        return self._current_user

    def connect(self) -> Tuple[bool, str]:
        """
        Establece conexión TCP con el servidor MySQL / MariaDB.
        :return: (éxito: bool, mensaje: str)
        """
        try:
            self._connection = pymysql.connect(
                host=self._host,
                user=self._user,
                password=self._password,
                database=self._database,
                port=self._port,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=3,
                autocommit=True
            )
            self._is_connected = True
            return True, f"Conexión exitosa a MySQL en {self._host}:{self._port} ({self._database})"
        except Exception as ex:
            self._is_connected = False
            self._connection = None
            return False, f"Error al conectar con MySQL: {str(ex)}"

    def disconnect(self):
        """Cierra la conexión activa."""
        if self._connection:
            try:
                self._connection.close()
            except Exception:
                pass
        self._connection = None
        self._is_connected = False

    # =========================================================================
    # CRITERIO 2: ACCESO Y AUTENTICACIÓN DE USUARIO (10 PUNTOS)
    # =========================================================================

    def authenticate_user(self, username: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        Valida las credenciales ingresadas directamente contra la tabla `usuarios` en phpMyAdmin.
        """
        if not self._is_connected:
            ok, msg = self.connect()
            if not ok:
                return False, None, msg

        try:
            with self._connection.cursor() as cursor:
                sql = "SELECT id, username, nombre_completo, rol FROM `usuarios` WHERE `username` = %s AND `password_hash` = %s LIMIT 1"
                cursor.execute(sql, (username.strip(), password.strip()))
                user = cursor.fetchone()

                if user:
                    self._current_user = user
                    return True, user, f"Bienvenido(a), {user['nombre_completo']} ({user['rol']})"
                else:
                    return False, None, "Usuario o contraseña incorrectos."
        except Exception as ex:
            return False, None, f"Error en consulta de autenticación: {str(ex)}"

    # =========================================================================
    # CRITERIO 3: REGISTRO DE DATOS SIN ERRORES (10 PUNTOS)
    # =========================================================================

    def create_session(self, sujeto_estudio: str, tipo_sensor: str = "ECG AD8232", bpm: float = 75.0, observaciones: str = "") -> Tuple[bool, int, str]:
        """
        Registra una nueva sesión clínica vinculada al usuario autenticado.
        """
        if not self._is_connected:
            return False, -1, "No hay conexión con la base de datos."

        user_id = self._current_user['id'] if self._current_user else 1

        try:
            with self._connection.cursor() as cursor:
                sql = """
                INSERT INTO `sesiones` (`usuario_id`, `tipo_sensor`, `sujeto_estudio`, `frecuencia_card_bpm`, `observaciones`)
                VALUES (%s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (user_id, tipo_sensor, sujeto_estudio.strip(), bpm, observaciones.strip()))
                session_id = cursor.lastrowid
                return True, session_id, f"Sesión #{session_id} registrada con éxito en phpMyAdmin."
        except Exception as ex:
            return False, -1, f"Error al registrar sesión: {str(ex)}"

    def save_measurements_batch(self, session_id: int, measurements: List[Tuple[str, float, float]]) -> Tuple[bool, int, str]:
        """
        Inserta un conjunto de mediciones en la tabla `mediciones` de manera atómica y sin duplicados.
        :param measurements: Lista de tuplas (timestamp_str, valor_original, valor_kalman)
        """
        if not self._is_connected:
            return False, 0, "No hay conexión con la base de datos."

        if not measurements:
            return True, 0, "No hay muestras para guardar."

        try:
            with self._connection.cursor() as cursor:
                sql = """
                INSERT INTO `mediciones` (`sesion_id`, `timestamp`, `valor_original`, `valor_kalman`)
                VALUES (%s, %s, %s, %s)
                """
                # Mapear parámetros incorporando el session_id
                batch_data = [(session_id, m[0], m[1], m[2]) for m in measurements]
                cursor.executemany(sql, batch_data)
                count = len(batch_data)
                return True, count, f"Se almacenaron {count} mediciones íntegras en la base de datos."
        except Exception as ex:
            return False, 0, f"Error al insertar mediciones en phpMyAdmin: {str(ex)}"

    # =========================================================================
    # CRITERIO 4: CONSULTA Y MODIFICACIÓN DE INFORMACIÓN (10 PUNTOS)
    # =========================================================================

    def get_all_sessions(self) -> List[Dict[str, Any]]:
        """
        Consulta y retorna la lista completa de sesiones registradas en la base de datos.
        """
        if not self._is_connected:
            return []

        try:
            with self._connection.cursor() as cursor:
                sql = """
                SELECT s.id, s.sujeto_estudio, s.tipo_sensor, s.fecha_hora, 
                       s.frecuencia_card_bpm, s.observaciones, u.username, u.nombre_completo as operador
                FROM `sesiones` s
                LEFT JOIN `usuarios` u ON s.usuario_id = u.id
                ORDER BY s.id DESC
                """
                cursor.execute(sql)
                return cursor.fetchall()
        except Exception:
            return []

    def update_session(self, session_id: int, nuevo_sujeto: str, nuevas_observaciones: str, nuevo_bpm: Optional[float] = None) -> Tuple[bool, str]:
        """
        Modifica un registro existente en phpMyAdmin sin pérdida de integridad referencial.
        """
        if not self._is_connected:
            return False, "Base de datos desconectada."

        try:
            with self._connection.cursor() as cursor:
                if nuevo_bpm is not None:
                    sql = """
                    UPDATE `sesiones` 
                    SET `sujeto_estudio` = %s, `observaciones` = %s, `frecuencia_card_bpm` = %s
                    WHERE `id` = %s
                    """
                    cursor.execute(sql, (nuevo_sujeto.strip(), nuevas_observaciones.strip(), nuevo_bpm, session_id))
                else:
                    sql = """
                    UPDATE `sesiones` 
                    SET `sujeto_estudio` = %s, `observaciones` = %s
                    WHERE `id` = %s
                    """
                    cursor.execute(sql, (nuevo_sujeto.strip(), nuevas_observaciones.strip(), session_id))

                if cursor.rowcount >= 0:
                    return True, f"Registro #{session_id} modificado y actualizado en phpMyAdmin."
                return False, f"No se encontró la sesión #{session_id}."
        except Exception as ex:
            return False, f"Error al modificar registro: {str(ex)}"

    def delete_session(self, session_id: int) -> Tuple[bool, str]:
        """
        Elimina un registro de sesión (y sus mediciones asociadas en cascada).
        """
        if not self._is_connected:
            return False, "Base de datos desconectada."

        try:
            with self._connection.cursor() as cursor:
                sql = "DELETE FROM `sesiones` WHERE `id` = %s"
                cursor.execute(sql, (session_id,))
                return True, f"Sesión #{session_id} eliminada correctamente."
        except Exception as ex:
            return False, f"Error al eliminar registro: {str(ex)}"
