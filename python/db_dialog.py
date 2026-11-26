"""
==============================================================================
UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
MODULO: db_dialog.py
DESCRIPCIÓN:
    Ventana de consulta y modificación de registros en phpMyAdmin para cumplir
    con el Criterio 4 de la rúbrica ("Modificación e Integridad de la Información").
    Permite consultar en vivo la tabla `sesiones` de MySQL, modificar registros
    existentes con verificación de integridad y actualizar la base de datos.
==============================================================================
"""

from qt_compat import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, Qt, QTableWidget, QTableWidgetItem,
    QHeaderView, QTextEdit, QDoubleSpinBox, QGroupBox
)
from db_manager import DatabaseManager


class DatabaseManagementDialog(QDialog):
    """
    Diálogo para consulta y modificación en vivo de registros en phpMyAdmin / MySQL.
    """

    def __init__(self, db_manager: DatabaseManager, parent=None):
        super().__init__(parent)
        self._db_manager = db_manager
        self._selected_session_id = None

        self.setWindowTitle("Gestor de Base de Datos phpMyAdmin - Consulta y Modificación de Registros")
        self.resize(880, 580)
        self.setMinimumSize(750, 480)

        self._init_ui()
        self.load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # Encabezado
        header_layout = QHBoxLayout()
        lbl_title = QLabel("📋 Registros de Sesiones y Mediciones en phpMyAdmin (MySQL)")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #38bdf8;")
        header_layout.addWidget(lbl_title)
        header_layout.addStretch()

        self._btn_refresh = QPushButton("⟳ Recargar Datos")
        self._btn_refresh.clicked.connect(self.load_data)
        header_layout.addWidget(self._btn_refresh)

        layout.addLayout(header_layout)

        # Tabla de visualización (SELECT)
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels([
            "ID Sesión", "Sujeto / Paciente", "Sensor", "Fecha y Hora", "BPM Medio", "Operador"
        ])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.itemSelectionChanged.connect(self._on_row_selected)
        layout.addWidget(self._table, stretch=1)

        # Formulario de edición (UPDATE) para Criterio 4
        group_edit = QGroupBox("MODIFICACIÓN DE REGISTRO SELECCIONADO (UPDATE)")
        layout_edit = QVBoxLayout(group_edit)
        layout_edit.setSpacing(8)

        row_inputs = QHBoxLayout()

        row_inputs.addWidget(QLabel("Sujeto / Paciente:"))
        self._txt_sujeto = QLineEdit()
        self._txt_sujeto.setPlaceholderText("Nombre del paciente o sujeto")
        row_inputs.addWidget(self._txt_sujeto, stretch=2)

        row_inputs.addWidget(QLabel("BPM Promedio:"))
        self._spin_bpm = QDoubleSpinBox()
        self._spin_bpm.setRange(30.0, 240.0)
        self._spin_bpm.setDecimals(1)
        self._spin_bpm.setValue(75.0)
        row_inputs.addWidget(self._spin_bpm, stretch=1)

        layout_edit.addLayout(row_inputs)

        layout_edit.addWidget(QLabel("Observaciones Clínicas / Diagnóstico:"))
        self._txt_obs = QTextEdit()
        self._txt_obs.setFixedHeight(50)
        self._txt_obs.setPlaceholderText("Diagnóstico o notas modificables...")
        layout_edit.addWidget(self._txt_obs)

        # Botones de Acción sobre BD
        btn_action_layout = QHBoxLayout()

        self._btn_update = QPushButton("💾 Guardar Modificación en phpMyAdmin")
        self._btn_update.setObjectName("btn_success")
        self._btn_update.setStyleSheet("background-color: #059669; color: white; font-weight: bold; padding: 6px 14px;")
        self._btn_update.clicked.connect(self._on_update_clicked)
        btn_action_layout.addWidget(self._btn_update)

        self._btn_delete = QPushButton("🗑 Eliminar Registro")
        self._btn_delete.setStyleSheet("background-color: #dc2626; color: white; font-weight: bold; padding: 6px 14px;")
        self._btn_delete.clicked.connect(self._on_delete_clicked)
        btn_action_layout.addWidget(self._btn_delete)

        btn_action_layout.addStretch()

        self._btn_close = QPushButton("Cerrar")
        self._btn_close.clicked.connect(self.close)
        btn_action_layout.addWidget(self._btn_close)

        layout_edit.addLayout(btn_action_layout)

        layout.addWidget(group_edit)

        self._apply_styles()

    def load_data(self):
        """Consulta los registros en MySQL y los muestra en la tabla."""
        sessions = self._db_manager.get_all_sessions()
        self._table.setRowCount(len(sessions))

        for row_idx, s in enumerate(sessions):
            self._table.setItem(row_idx, 0, QTableWidgetItem(f"#{s['id']}"))
            self._table.setItem(row_idx, 1, QTableWidgetItem(str(s['sujeto_estudio'])))
            self._table.setItem(row_idx, 2, QTableWidgetItem(str(s['tipo_sensor'])))
            self._table.setItem(row_idx, 3, QTableWidgetItem(str(s['fecha_hora'])))
            self._table.setItem(row_idx, 4, QTableWidgetItem(f"{s['frecuencia_card_bpm']} BPM" if s['frecuencia_card_bpm'] else "--"))
            self._table.setItem(row_idx, 5, QTableWidgetItem(str(s.get('operador') or s.get('username') or 'Sistema')))

        self._selected_session_id = None
        self._txt_sujeto.clear()
        self._txt_obs.clear()
        self._spin_bpm.setValue(75.0)

    def _on_row_selected(self):
        """Carga los datos de la fila seleccionada en los campos de edición."""
        selected_rows = self._table.selectionModel().selectedRows()
        if not selected_rows:
            return

        row = selected_rows[0].row()
        id_str = self._table.item(row, 0).text().replace("#", "")
        self._selected_session_id = int(id_str)

        sujeto = self._table.item(row, 1).text()
        bpm_str = self._table.item(row, 4).text().replace(" BPM", "")

        self._txt_sujeto.setText(sujeto)
        try:
            self._spin_bpm.setValue(float(bpm_str))
        except ValueError:
            self._spin_bpm.setValue(75.0)

        # Buscar observaciones en memoria
        sessions = self._db_manager.get_all_sessions()
        for s in sessions:
            if s['id'] == self._selected_session_id:
                self._txt_obs.setPlainText(s.get('observaciones') or "")
                break

    def _on_update_clicked(self):
        """Ejecuta UPDATE en la base de datos MySQL (Criterio 4)."""
        if self._selected_session_id is None:
            QMessageBox.warning(self, "Selección Requerida", "Por favor seleccione una sesión de la tabla para modificar.")
            return

        nuevo_sujeto = self._txt_sujeto.text().strip()
        nuevas_obs = self._txt_obs.toPlainText().strip()
        nuevo_bpm = self._spin_bpm.value()

        if not nuevo_sujeto:
            QMessageBox.warning(self, "Campo Requerido", "El nombre del sujeto no puede quedar vacío.")
            return

        ok, msg = self._db_manager.update_session(self._selected_session_id, nuevo_sujeto, nuevas_obs, nuevo_bpm)
        if ok:
            QMessageBox.information(self, "Actualización Exitosa", msg)
            self.load_data()
        else:
            QMessageBox.critical(self, "Error de Modificación", msg)

    def _on_delete_clicked(self):
        """Ejecuta DELETE en la base de datos."""
        if self._selected_session_id is None:
            QMessageBox.warning(self, "Selección Requerida", "Por favor seleccione una sesión para eliminar.")
            return

        confirm = QMessageBox.question(
            self, "Confirmar Eliminación",
            f"¿Está seguro de eliminar la sesión #{self._selected_session_id} y todas sus mediciones asociadas en phpMyAdmin?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            ok, msg = self._db_manager.delete_session(self._selected_session_id)
            if ok:
                QMessageBox.information(self, "Eliminado", msg)
                self.load_data()
            else:
                QMessageBox.critical(self, "Error", msg)

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0b111e;
                color: #e2e8f0;
                font-family: 'Segoe UI', system-ui, sans-serif;
            }
            QTableWidget {
                background-color: #0f172a;
                border: 1px solid #1e293b;
                color: #e2e8f0;
                gridline-color: #1e293b;
                border-radius: 6px;
            }
            QHeaderView::section {
                background-color: #1e293b;
                color: #38bdf8;
                font-weight: bold;
                padding: 6px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #0284c7;
                color: #ffffff;
            }
            QGroupBox {
                background-color: #0f172a;
                border: 1px solid #1e293b;
                border-radius: 8px;
                margin-top: 14px;
                padding: 10px;
                font-weight: bold;
                color: #38bdf8;
            }
            QLineEdit, QTextEdit, QDoubleSpinBox {
                background-color: #131c31;
                border: 1px solid #24354f;
                border-radius: 6px;
                padding: 4px 8px;
                color: #f8fafc;
            }
        """)
