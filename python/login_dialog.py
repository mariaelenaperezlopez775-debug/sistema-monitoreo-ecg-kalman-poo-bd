"""
==============================================================================
UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
MODULO: login_dialog.py
DESCRIPCIÓN:
    Diálogo modal de inicio de sesión y autenticación para cumplir con el
    Criterio 2 de la rúbrica docente ("Acceso y Autenticación de Usuario").
    Valida las credenciales ingresadas directamente contra la tabla `usuarios`
    en phpMyAdmin (MySQL en Ubuntu).
==============================================================================
"""

from qt_compat import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, Qt, QFrame
)
from db_manager import DatabaseManager


class LoginDialog(QDialog):
    """
    Ventana modal de autenticación previa al acceso de la aplicación principal.
    """

    def __init__(self, db_manager: DatabaseManager, parent=None):
        super().__init__(parent)
        self._db_manager = db_manager
        self.authenticated = False

        self.setWindowTitle("Acceso al Sistema - Monitor Biomédico (POO & BD)")
        self.setFixedSize(440, 480)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(12)

        # Encabezado Institucional
        title_box = QVBoxLayout()
        lbl_inst = QLabel("UNIVERSIDAD POLITÉCNICA DE CHIAPAS")
        lbl_inst.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_inst.setStyleSheet("color: #7dd3fc; font-size: 11px; font-weight: 800; letter-spacing: 1px;")
        
        lbl_career = QLabel("Ingeniería Biomédica | POO y Bases de Datos")
        lbl_career.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_career.setStyleSheet("color: #94a3b8; font-size: 10px; font-weight: 600; margin-bottom: 8px;")

        lbl_app = QLabel("🔐 Autenticación de Usuario")
        lbl_app.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_app.setStyleSheet("color: #f8fafc; font-size: 18px; font-weight: 800;")

        title_box.addWidget(lbl_inst)
        title_box.addWidget(lbl_career)
        title_box.addWidget(lbl_app)
        layout.addLayout(title_box)

        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #1e293b; margin: 4px 0 10px 0;")
        layout.addWidget(sep)

        # Campos de Servidor MySQL
        layout.addWidget(QLabel("Servidor MySQL (IP o localhost):"))
        self._txt_host = QLineEdit("172.20.10.11")
        self._txt_host.setPlaceholderText("ej. localhost o 172.20.10.11")
        layout.addWidget(self._txt_host)

        # Campos de Credenciales
        layout.addWidget(QLabel("Usuario del Sistema:"))
        self._txt_user = QLineEdit("admin")
        self._txt_user.setPlaceholderText("Nombre de usuario")
        layout.addWidget(self._txt_user)

        layout.addWidget(QLabel("Contraseña:"))
        self._txt_pass = QLineEdit("admin123")
        self._txt_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self._txt_pass.setPlaceholderText("Contraseña")
        layout.addWidget(self._txt_pass)

        # Botón Mostrar Contraseña
        show_pass_row = QHBoxLayout()
        self._btn_toggle_pass = QPushButton("👁 Mostrar contraseña")
        self._btn_toggle_pass.setCheckable(True)
        self._btn_toggle_pass.setStyleSheet("font-size: 10px; padding: 2px 6px; background-color: transparent; border: none; color: #38bdf8;")
        self._btn_toggle_pass.clicked.connect(self._toggle_password_visibility)
        show_pass_row.addStretch()
        show_pass_row.addWidget(self._btn_toggle_pass)
        layout.addLayout(show_pass_row)

        layout.addSpacing(10)

        # Botón de Login
        self._btn_login = QPushButton("Ingresar al Sistema")
        self._btn_login.setFixedHeight(38)
        self._btn_login.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                font-size: 13px;
                font-weight: bold;
                border-radius: 6px;
                border: 1px solid #0369a1;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)
        self._btn_login.clicked.connect(self._on_login_clicked)
        layout.addWidget(self._btn_login)

        # Botón de Modo Demostración
        self._btn_offline = QPushButton("Modo Demostración (Offline / Sin BD)")
        self._btn_offline.setFixedHeight(30)
        self._btn_offline.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #94a3b8;
                font-size: 11px;
                font-weight: 600;
                border-radius: 6px;
                border: 1px solid #334155;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #f1f5f9;
            }
        """)
        self._btn_offline.clicked.connect(self._on_offline_clicked)
        layout.addWidget(self._btn_offline)

        layout.addStretch()

        # Nota de ayuda para el docente y equipo
        lbl_hint = QLabel("Usuarios de prueba: admin (admin123) | docente (ibanez2026)")
        lbl_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_hint.setStyleSheet("color: #64748b; font-size: 10px; font-style: italic;")
        layout.addWidget(lbl_hint)

        self._apply_dialog_styles()

    def _toggle_password_visibility(self):
        if self._btn_toggle_pass.isChecked():
            self._txt_pass.setEchoMode(QLineEdit.EchoMode.Normal)
            self._btn_toggle_pass.setText("🔒 Ocultar contraseña")
        else:
            self._txt_pass.setEchoMode(QLineEdit.EchoMode.Password)
            self._btn_toggle_pass.setText("👁 Mostrar contraseña")

    def _on_login_clicked(self):
        host = self._txt_host.text().strip()
        username = self._txt_user.text().strip()
        password = self._txt_pass.text().strip()

        if not username or not password:
            QMessageBox.warning(self, "Campos Vacíos", "Por favor ingrese su usuario y contraseña.")
            return

        # Actualizar host configurado en DatabaseManager
        self._db_manager._host = host if host else "localhost"

        self._btn_login.setEnabled(False)
        self._btn_login.setText("Verificando en phpMyAdmin...")

        # Autenticar contra MySQL
        success, user_data, msg = self._db_manager.authenticate_user(username, password)

        self._btn_login.setEnabled(True)
        self._btn_login.setText("Ingresar al Sistema")

        if success:
            self.authenticated = True
            QMessageBox.information(self, "Acceso Concedido", f"{msg}\nRol: {user_data.get('rol', 'Usuario')}")
            self.accept()
        else:
            QMessageBox.critical(self, "Fallo de Autenticación", f"{msg}\n\nVerifique que MySQL esté corriendo en su servidor y que haya importado la base de datos 'sistema_biomedico'.")

    def _on_offline_clicked(self):
        self.authenticated = True
        self._db_manager._current_user = {
            "id": 1,
            "username": "invitado",
            "nombre_completo": "Usuario Invitado (Modo Offline)",
            "rol": "Demostración"
        }
        self.accept()

    def _apply_dialog_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0b111e;
                color: #e2e8f0;
                font-family: 'Segoe UI', system-ui, sans-serif;
            }
            QLabel {
                color: #94a3b8;
                font-weight: 600;
                font-size: 11px;
            }
            QLineEdit {
                background-color: #121c2e;
                border: 1px solid #24354f;
                border-radius: 6px;
                padding: 6px 10px;
                color: #f8fafc;
                font-size: 12px;
            }
            QLineEdit:focus {
                border-color: #0284c7;
                background-color: #16243b;
            }
        """)
