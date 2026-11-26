"""
==============================================================================
PROYECTO: Monitor y Filtrado de Temperatura con Sensor LM35 y Filtro de Kalman
MODULO: qt_compat.py
DESCRIPCIÓN:
    Capa de abstracción y compatibilidad dual para PySide6 y PyQt6.
    Prioriza PySide6 para evitar restricciones de directivas de seguridad
    de Windows (Smart App Control / WDAC) que suelen bloquear el binario sip.pyd
    de PyQt6. Si PySide6 no está, realiza fallback automático a PyQt6.
==============================================================================
"""

import os
import sys

QT_API = None

# Intento 1: PySide6 (Oficial de The Qt Company, recomendado en Windows 11)
try:
    import PySide6
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt, QThread, Signal as pyqtSignal, QTimer
    from PySide6.QtGui import QColor, QFont, QIcon
    from PySide6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QGridLayout, QGroupBox, QLabel, QPushButton, QComboBox,
        QDoubleSpinBox, QCheckBox, QTextEdit, QFileDialog, QMessageBox,
        QFrame, QSplitter, QDialog, QLineEdit, QTableWidget, QTableWidgetItem,
        QHeaderView, QInputDialog
    )
    os.environ['PYQTGRAPH_QT_LIB'] = 'PySide6'
    QT_API = 'PySide6'
except Exception:
    # Intento 2: PyQt6
    try:
        import PyQt6
        from PyQt6 import QtCore, QtGui, QtWidgets
        from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
        from PyQt6.QtGui import QColor, QFont, QIcon
        from PyQt6.QtWidgets import (
            QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
            QGridLayout, QGroupBox, QLabel, QPushButton, QComboBox,
            QDoubleSpinBox, QCheckBox, QTextEdit, QFileDialog, QMessageBox,
            QFrame, QSplitter, QDialog, QLineEdit, QTableWidget, QTableWidgetItem,
            QHeaderView, QInputDialog
        )
        os.environ['PYQTGRAPH_QT_LIB'] = 'PyQt6'
        QT_API = 'PyQt6'
    except Exception as ex:
        raise ImportError(
            f"Error crítico: No se pudo cargar PySide6 ni PyQt6 en su entorno de Python.\nDetalle: {ex}"
        )
    