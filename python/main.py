"""
==============================================================================
UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
MODULO: main.py
DESCRIPCIÓN:
    Punto de entrada principal para el software de escritorio.
    Ejecuta el flujo de autenticación contra phpMyAdmin (Criterio 2)
    e inicializa la ventana principal con todos los subsistemas (POO).
==============================================================================
"""

import sys
import os

# Asegurar que el directorio 'python' esté en el path de búsqueda de módulos
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from qt_compat import QApplication, Qt, QT_API, QDialog
from gui import MainWindow
from db_manager import DatabaseManager
from login_dialog import LoginDialog


def main():
    """Función principal de arranque de la aplicación."""
    # Configuración de atributos para soporte de pantallas de alta densidad (HiDPI)
    if hasattr(Qt, 'ApplicationAttribute'):
        if hasattr(Qt.ApplicationAttribute, 'AA_EnableHighDpiScaling'):
            QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
        if hasattr(Qt.ApplicationAttribute, 'AA_UseHighDpiPixmaps'):
            QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(f"Monitor ECG - Filtro Kalman & phpMyAdmin ({QT_API})")
    app.setOrganizationName("Universidad Politécnica de Chiapas")
    app.setApplicationVersion("2.0.0")

    # 1. Instanciar el Administrador de Base de Datos (POO)
    db_manager = DatabaseManager()

    # 2. Criterio 2: Ventana Modal de Autenticación de Usuario
    login = LoginDialog(db_manager)
    if login.exec() == QDialog.DialogCode.Accepted and login.authenticated:
        # 3. Lanzar la ventana principal con la sesión activa
        window = MainWindow(db_manager)
        window.show()
        sys.exit(app.exec())
    else:
        # El usuario cerró la ventana de login
        sys.exit(0)


if __name__ == "__main__":
    main()
