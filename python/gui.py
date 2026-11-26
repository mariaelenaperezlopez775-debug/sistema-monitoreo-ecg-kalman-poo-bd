"""
==============================================================================
UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
MODULO: gui.py
DESCRIPCIÓN:
    Ventana principal de la aplicación desarrollada con PyQt6 / PySide6.
    Diseñada bajo arquitectura orientada a objetos (POO) cumpliendo con el
    100% de la rúbrica docente:
      - Criterios 1-4: Gestión, autenticación, registro y modificación en phpMyAdmin.
      - Criterio 5: Simulador de bioseñales integrado con ruido configurable.
      - Criterio 6: Visualización gráfica de alta resolución en PyQtGraph.
      - Criterio 7: Filtro de Kalman sintonizable en caliente (Q y R).
      - Criterio 8: Exportación en formatos CSV y PNG.
      - Criterio 9: Diseño visual moderno en 4 paneles con modo oscuro.
      - Criterio 10: Multihilo con QThread y manejo robusto de excepciones.
==============================================================================
"""

import os
import time
from datetime import datetime
from typing import Optional, List, Tuple
from qt_compat import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QLabel, QPushButton, QComboBox, QDoubleSpinBox,
    QCheckBox, QTextEdit, QFileDialog, QMessageBox, QFrame, QSplitter,
    QInputDialog, Qt, QTimer, QFont, QT_API
)

from serial_manager import SerialWorker
from kalman_filter import KalmanFilter1D
from data_logger import DataLogger
from plotting import RealTimePlotWidget
from db_manager import DatabaseManager
from db_dialog import DatabaseManagementDialog


class MainWindow(QMainWindow):
    """
    Ventana principal del monitor biomédico integrado con phpMyAdmin.
    """

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        super().__init__()

        # Subsistemas de Backend (POO)
        self._db_manager = db_manager if db_manager else DatabaseManager()
        self._kalman = KalmanFilter1D(q=0.20, r=0.50, initial_value=0.0)
        self._data_logger = DataLogger()
        self._serial_worker = SerialWorker()

        # Búfer de mediciones acumuladas en memoria para inserción a MySQL
        self._session_samples_buffer: List[Tuple[str, float, float]] = []

        # Variables de telemetría y detección de complejos QRS
        self._min_voltage = float('inf')
        self._max_voltage = float('-inf')
        self._sample_counter = 0

        # Algoritmo de detección de picos R
        self._last_r_peak_time = 0.0
        self._current_bpm = 75.0
        self._current_rr_ms = 800.0
        self._peak_threshold = 0.60
        self._refractory_period = 0.30

        # Configuración de ventana
        user_info = self._db_manager.current_user
        user_title = f" | Operador: {user_info['nombre_completo']} ({user_info.get('rol', 'Usuario')})" if user_info else ""
        self.setWindowTitle(f"Monitor Clínico ECG - POO & phpMyAdmin [{QT_API}]{user_title}")
        self.resize(1440, 890)
        self.setMinimumSize(1100, 700)

        # Construcción visual
        self._apply_dark_theme()
        self._init_ui()
        self._connect_signals()

        # Detección inicial
        self._refresh_serial_ports()
        self._update_ui_state(connected=False, acquiring=False)
        self._log(f"Sistema iniciado con motor gráfico {QT_API}.", "INFO")
        if self._db_manager.is_connected:
            self._log(f"Base de datos phpMyAdmin conectada ({self._db_manager._database} @ {self._db_manager._host}).", "SUCCESS")
        else:
            self._log("Operando en modo demostración local (sin conexión activa a MySQL).", "WARNING")

    # =========================================================================
    # DISEÑO DE INTERFAZ GRÁFICA (UI) - CRITERIO 9: 4 ZONAS FUNCIONALES
    # =========================================================================

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        v_splitter = QSplitter(Qt.Orientation.Vertical)

        top_container = QWidget()
        top_layout = QHBoxLayout(top_container)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(12)

        # 1. PANEL IZQUIERDO: Control y Simulación
        left_panel = self._build_left_panel()
        top_layout.addWidget(left_panel, stretch=0)

        # 2. PANEL CENTRAL: Gráfica PyQtGraph
        self._plot_widget = RealTimePlotWidget(max_points=350)
        top_layout.addWidget(self._plot_widget, stretch=1)

        # 3. PANEL DERECHO: Tarjetas de Métricas en Vivo
        right_panel = self._build_right_panel()
        top_layout.addWidget(right_panel, stretch=0)

        v_splitter.addWidget(top_container)

        # 4. PARTE INFERIOR: Consola de Eventos
        bottom_panel = self._build_bottom_panel()
        v_splitter.addWidget(bottom_panel)

        v_splitter.setStretchFactor(0, 8)
        v_splitter.setStretchFactor(1, 2)

        main_layout.addWidget(v_splitter)

    def _build_left_panel(self) -> QWidget:
        """Construye el panel lateral izquierdo de controles (Zona 1)."""
        panel = QWidget()
        panel.setFixedWidth(300)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # --- GRUPO COMUNICACIÓN HARDWARE ---
        group_serial = QGroupBox("COMUNICACIÓN SERIAL Y HARDWARE")
        layout_serial = QVBoxLayout(group_serial)
        layout_serial.setSpacing(6)

        layout_serial.addWidget(QLabel("Puerto Serial (COM):"))
        port_row = QHBoxLayout()
        self._cmb_ports = QComboBox()
        self._btn_refresh_ports = QPushButton("⟳")
        self._btn_refresh_ports.setFixedWidth(36)
        self._btn_refresh_ports.setToolTip("Escanear puertos COM disponibles")
        port_row.addWidget(self._cmb_ports, stretch=1)
        port_row.addWidget(self._btn_refresh_ports)
        layout_serial.addLayout(port_row)

        layout_serial.addWidget(QLabel("Velocidad (Baudrate):"))
        self._cmb_baudrate = QComboBox()
        self._cmb_baudrate.addItems(["9600", "19200", "38400", "57600", "115200", "230400"])
        self._cmb_baudrate.setCurrentText("115200")
        layout_serial.addWidget(self._cmb_baudrate)

        # Botones de Conexión
        btn_conn_row = QHBoxLayout()
        self._btn_connect = QPushButton("Conectar")
        self._btn_connect.setObjectName("btn_success")
        self._btn_disconnect = QPushButton("Desconectar")
        self._btn_disconnect.setObjectName("btn_danger")
        btn_conn_row.addWidget(self._btn_connect)
        btn_conn_row.addWidget(self._btn_disconnect)
        layout_serial.addLayout(btn_conn_row)

        # Botones de Adquisición
        btn_acq_row = QHBoxLayout()
        self._btn_start_acq = QPushButton("▶ Iniciar Adquisición")
        self._btn_start_acq.setObjectName("btn_primary")
        self._btn_stop_acq = QPushButton("⏹ Detener")
        self._btn_stop_acq.setObjectName("btn_warning")
        btn_acq_row.addWidget(self._btn_start_acq)
        btn_acq_row.addWidget(self._btn_stop_acq)
        layout_serial.addLayout(btn_acq_row)

        layout.addWidget(group_serial)

        # --- GRUPO SIMULADOR CON RUIDO CONFIGURABLE (CRITERIO 5) ---
        group_sim = QGroupBox("SIMULADOR DE SENSORES (CRITERIO 5)")
        layout_sim = QVBoxLayout(group_sim)
        layout_sim.setSpacing(6)

        self._chk_simulation = QCheckBox("Modo Simulación Activo")
        self._chk_simulation.setToolTip("Genera señal realista sin depender de hardware físico")
        layout_sim.addWidget(self._chk_simulation)

        noise_row = QHBoxLayout()
        noise_row.addWidget(QLabel("Nivel Ruido (mV):"))
        self._spin_sim_noise = QDoubleSpinBox()
        self._spin_sim_noise.setRange(0.00, 1.00)
        self._spin_sim_noise.setSingleStep(0.02)
        self._spin_sim_noise.setValue(0.06)
        self._spin_sim_noise.setDecimals(2)
        self._spin_sim_noise.setToolTip("Ajusta el ruido blanco del simulador para demostrar atenuación con Kalman")
        self._spin_sim_noise.valueChanged.connect(self._on_sim_noise_changed)
        noise_row.addWidget(self._spin_sim_noise)
        layout_sim.addLayout(noise_row)

        layout.addWidget(group_sim)

        # --- GRUPO FILTRO DE KALMAN (CRITERIO 7) ---
        group_kalman = QGroupBox("FILTRO DE KALMAN (CRITERIO 7)")
        layout_kalman = QVBoxLayout(group_kalman)
        layout_kalman.setSpacing(6)

        layout_kalman.addWidget(QLabel("Ruido de Proceso (Q):"))
        self._spin_q = QDoubleSpinBox()
        self._spin_q.setDecimals(5)
        self._spin_q.setRange(0.0001, 10.0)
        self._spin_q.setSingleStep(0.01)
        self._spin_q.setValue(self._kalman.q)
        self._spin_q.setToolTip("Control de rapidez de seguimiento de la dinámica cardíaca")
        layout_kalman.addWidget(self._spin_q)

        layout_kalman.addWidget(QLabel("Ruido de Medición (R):"))
        self._spin_r = QDoubleSpinBox()
        self._spin_r.setDecimals(4)
        self._spin_r.setRange(0.01, 50.0)
        self._spin_r.setSingleStep(0.05)
        self._spin_r.setValue(self._kalman.r)
        self._spin_r.setToolTip("Atenuación de ruido e interferencias de electrodos")
        layout_kalman.addWidget(self._spin_r)

        self._btn_reset_kalman = QPushButton("Restablecer Q y R")
        self._btn_reset_kalman.clicked.connect(self._reset_kalman_params)
        layout_kalman.addWidget(self._btn_reset_kalman)

        layout.addWidget(group_kalman)

        # --- GRUPO BASE DE DATOS Y EXPORTACIÓN (CRITERIOS 3, 4 Y 8) ---
        group_export = QGroupBox("PERSISTENCIA Y BASE DE DATOS")
        layout_export = QVBoxLayout(group_export)
        layout_export.setSpacing(6)

        # Criterio 3: Registro en phpMyAdmin
        self._btn_save_db = QPushButton("🗄️ Guardar Sesión en phpMyAdmin")
        self._btn_save_db.setStyleSheet("background-color: #0d9488; color: white; font-weight: bold;")
        self._btn_save_db.setToolTip("Registra la sesión y mediciones actuales en la base de datos MySQL")
        self._btn_save_db.clicked.connect(self._save_session_to_database)
        layout_export.addWidget(self._btn_save_db)

        # Criterio 4: Consulta y Modificación de Información
        self._btn_manage_db = QPushButton("📋 Gestor phpMyAdmin (Consultar / Modificar)")
        self._btn_manage_db.setStyleSheet("background-color: #2563eb; color: white; font-weight: bold;")
        self._btn_manage_db.setToolTip("Abre la ventana para consultar, editar o eliminar registros de phpMyAdmin")
        self._btn_manage_db.clicked.connect(self._open_db_manager_dialog)
        layout_export.addWidget(self._btn_manage_db)

        # Criterio 8: Exportación PNG y CSV
        export_row = QHBoxLayout()
        self._btn_export_png = QPushButton("📷 PNG")
        self._btn_export_png.setToolTip("Exportar gráfica en alta resolución")
        self._btn_export_png.clicked.connect(self._export_plot_png)

        self._btn_export_csv = QPushButton("💾 CSV")
        self._btn_export_csv.setToolTip("Exportar mediciones a archivo CSV")
        self._btn_export_csv.clicked.connect(self._export_data_csv)

        export_row.addWidget(self._btn_export_png)
        export_row.addWidget(self._btn_export_csv)
        layout_export.addLayout(export_row)

        layout.addWidget(group_export)

        layout.addStretch()
        return panel

    def _build_right_panel(self) -> QWidget:
        """Construye el panel lateral derecho con las métricas biomédicas (Zona 3)."""
        panel = QWidget()
        panel.setFixedWidth(290)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Estado del Dispositivo y Usuario Autenticado
        group_status = QGroupBox("ESTADO DEL SISTEMA")
        layout_status = QVBoxLayout(group_status)
        layout_status.setSpacing(4)

        user_info = self._db_manager.current_user
        user_name = user_info['nombre_completo'] if user_info else "Invitado"
        user_rol = user_info.get('rol', 'Operador') if user_info else "Local"
        self._lbl_auth_user = QLabel(f"👤 {user_name} ({user_rol})")
        self._lbl_auth_user.setStyleSheet("color: #38bdf8; font-weight: bold; font-size: 11px;")
        layout_status.addWidget(self._lbl_auth_user)

        self._badge_status = QLabel("DESCONECTADO")
        self._badge_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge_status.setObjectName("badge_disconnected")
        layout_status.addWidget(self._badge_status)

        self._lbl_status_desc = QLabel("Esperando conexión...")
        self._lbl_status_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_status_desc.setStyleSheet("color: #8b92a5; font-size: 10px;")
        layout_status.addWidget(self._lbl_status_desc)

        layout.addWidget(group_status)

        # Indicadores en Vivo (Criterio 4 y Rúbrica)
        group_metrics = QGroupBox("MÉTRICAS CARDÍACAS (ECG)")
        layout_metrics = QVBoxLayout(group_metrics)
        layout_metrics.setSpacing(6)

        card_bpm = self._create_metric_card("FRECUENCIA CARDÍACA (BPM)", "75 BPM", "#00ff88", is_major=True)
        self._val_bpm = card_bpm.findChild(QLabel, "metric_val")
        layout_metrics.addWidget(card_bpm)

        card_rr = self._create_metric_card("INTERVALO R-R (ms)", "800 ms", "#38bdf8")
        self._val_rr = card_rr.findChild(QLabel, "metric_val")
        layout_metrics.addWidget(card_rr)

        card_max = self._create_metric_card("PICO R (MÁXIMO)", "--.--- mV", "#ff9f1c")
        self._val_max_volt = card_max.findChild(QLabel, "metric_val")
        layout_metrics.addWidget(card_max)

        card_min = self._create_metric_card("ONDA S (MÍNIMO)", "--.--- mV", "#ffd166")
        self._val_min_volt = card_min.findChild(QLabel, "metric_val")
        layout_metrics.addWidget(card_min)

        card_vpp = self._create_metric_card("VOLTAJE PICO A PICO (Vpp)", "--.--- mV", "#f43f5e")
        self._val_vpp = card_vpp.findChild(QLabel, "metric_val")
        layout_metrics.addWidget(card_vpp)

        card_kalman = self._create_metric_card("VOLTAJE FILTRADO KALMAN", "--.--- mV", "#00e676")
        self._val_kalman_volt = card_kalman.findChild(QLabel, "metric_val")
        layout_metrics.addWidget(card_kalman)

        self._lbl_sample_count = QLabel("Muestras procesadas: 0")
        self._lbl_sample_count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_sample_count.setStyleSheet("color: #7b8296; font-size: 11px; font-weight: bold; margin-top: 4px;")
        layout_metrics.addWidget(self._lbl_sample_count)

        layout.addWidget(group_metrics)
        layout.addStretch()
        return panel

    def _create_metric_card(self, title: str, initial_val: str, color_hex: str, is_major: bool = False) -> QFrame:
        card = QFrame()
        card.setObjectName("metric_card")
        card_layout = QVBoxLayout(card)
        pad_v = 8 if is_major else 5
        card_layout.setContentsMargins(10, pad_v, 10, pad_v)
        card_layout.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("color: #8b949e; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;")

        font_size = "22px" if is_major else "17px"
        lbl_val = QLabel(initial_val)
        lbl_val.setObjectName("metric_val")
        lbl_val.setStyleSheet(f"color: {color_hex}; font-size: {font_size}; font-weight: 800;")

        card_layout.addWidget(lbl_title)
        card_layout.addWidget(lbl_val)
        return card

    def _build_bottom_panel(self) -> QWidget:
        """Construye la consola inferior de eventos (Zona 4)."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        header_layout = QHBoxLayout()
        header_title = QLabel("REGISTRO CRONOLÓGICO DE EVENTOS Y MENSAJES DEL SISTEMA")
        header_title.setStyleSheet("color: #a0a5b5; font-weight: bold; font-size: 11px;")
        header_layout.addWidget(header_title)

        header_layout.addStretch()

        btn_clear_log = QPushButton("Limpiar Consola")
        btn_clear_log.setFixedHeight(22)
        btn_clear_log.setStyleSheet("font-size: 10px; padding: 2px 8px;")
        btn_clear_log.clicked.connect(self._clear_log)
        header_layout.addWidget(btn_clear_log)

        layout.addLayout(header_layout)

        self._txt_log = QTextEdit()
        self._txt_log.setReadOnly(True)
        self._txt_log.setObjectName("system_log")
        layout.addWidget(self._txt_log)

        return panel

    # =========================================================================
    # CONEXIÓN DE SEÑALES Y EVENTOS
    # =========================================================================

    def _connect_signals(self):
        self._btn_refresh_ports.clicked.connect(self._refresh_serial_ports)
        self._btn_connect.clicked.connect(self._on_connect_clicked)
        self._btn_disconnect.clicked.connect(self._on_disconnect_clicked)
        self._btn_start_acq.clicked.connect(self._on_start_acq_clicked)
        self._btn_stop_acq.clicked.connect(self._on_stop_acq_clicked)

        self._spin_q.valueChanged.connect(self._on_kalman_param_changed)
        self._spin_r.valueChanged.connect(self._on_kalman_param_changed)

        self._serial_worker.data_received.connect(self._on_data_sample_received)
        self._serial_worker.connection_status.connect(self._on_serial_status_changed)
        self._serial_worker.error_occurred.connect(self._on_serial_error_occurred)
        self._serial_worker.device_disconnected.connect(self._on_device_unexpectedly_disconnected)
        self._plot_widget._btn_clear.clicked.connect(self._reset_metrics)

    # =========================================================================
    # LÓGICA DE NEGOCIO Y PERSISTENCIA (CRITERIOS 1, 3 Y 4)
    # =========================================================================

    def _save_session_to_database(self):
        """
        Registra una sesión completa y sus mediciones en phpMyAdmin (Criterio 3).
        """
        if not self._db_manager.is_connected:
            ok, msg = self._db_manager.connect()
            if not ok:
                QMessageBox.critical(self, "Sin Conexión a Base de Datos", f"No se pudo conectar a MySQL:\n{msg}\n\nVerifique que su servidor LAMP esté activo.")
                return

        if not self._session_samples_buffer:
            QMessageBox.warning(self, "Sin Mediciones", "No hay muestras capturadas en esta sesión aún.\nInicie la adquisición para recopilar datos.")
            return

        sujeto, ok = QInputDialog.getText(self, "Registrar Sesión en phpMyAdmin", "Nombre del Sujeto / Paciente evaluado:", text="Paciente Prueba 01")
        if not ok or not sujeto.strip():
            return

        observaciones, _ = QInputDialog.getText(self, "Observaciones Clínicas", "Notas o diagnóstico inicial:", text="Trazado ECG con complejo QRS y filtro de Kalman.")

        # 1. Crear sesión en tabla `sesiones`
        ok_s, session_id, msg_s = self._db_manager.create_session(
            sujeto_estudio=sujeto,
            tipo_sensor="ECG AD8232",
            bpm=self._current_bpm,
            observaciones=observaciones
        )

        if not ok_s:
            QMessageBox.critical(self, "Error al Crear Sesión", msg_s)
            return

        # 2. Insertar mediciones en tabla `mediciones` (atómico y sin duplicados)
        ok_m, count_m, msg_m = self._db_manager.save_measurements_batch(session_id, self._session_samples_buffer)

        if ok_m:
            self._log(f"Sesión #{session_id} y {count_m} muestras guardadas con éxito en phpMyAdmin.", "SUCCESS")
            QMessageBox.information(self, "Registro Exitoso en phpMyAdmin", f"¡Datos registrados íntegramente en la base de datos!\n\nSesión ID: #{session_id}\nMuestras almacenadas: {count_m}\nSujeto: {sujeto}")
            # Limpiar búfer acumulado
            self._session_samples_buffer.clear()
        else:
            QMessageBox.critical(self, "Error al Guardar Mediciones", msg_m)

    def _open_db_manager_dialog(self):
        """Abre la ventana de consulta y modificación de registros (Criterio 4)."""
        dialog = DatabaseManagementDialog(self._db_manager, self)
        dialog.exec()

    def _on_sim_noise_changed(self, value: float):
        """Ajusta dinámicamente el ruido del simulador (Criterio 5)."""
        self._serial_worker.set_simulation_noise(value)
        self._log(f"Ruido del simulador ajustado a: {value:.2f} mV", "INFO")

    def _reset_metrics(self):
        """Reinicia los contadores y extremos de amplitud."""
        self._min_voltage = float('inf')
        self._max_voltage = float('-inf')
        self._sample_counter = 0
        self._val_max_volt.setText("--.--- mV")
        self._val_min_volt.setText("--.--- mV")
        self._val_vpp.setText("--.--- mV")
        self._val_kalman_volt.setText("--.--- mV")
        self._lbl_sample_count.setText("Muestras procesadas: 0")

    def _refresh_serial_ports(self):
        current_selection = self._cmb_ports.currentData()
        self._cmb_ports.clear()

        ports = SerialWorker.get_available_ports()
        if not ports:
            self._cmb_ports.addItem("Ningún puerto detectado", "")
        else:
            for dev, desc in ports:
                self._cmb_ports.addItem(f"{dev} - {desc}", dev)

            if current_selection:
                idx = self._cmb_ports.findData(current_selection)
                if idx >= 0:
                    self._cmb_ports.setCurrentIndex(idx)

    def _on_connect_clicked(self):
        is_sim = self._chk_simulation.isChecked()
        port = self._cmb_ports.currentData()
        baudrate = int(self._cmb_baudrate.currentText())

        if not is_sim and not port:
            QMessageBox.warning(self, "Puerto no seleccionado", "Por favor seleccione un puerto COM o active el modo de simulación.")
            return

        self._serial_worker.configure(port, baudrate)
        self._serial_worker.set_simulation_mode(is_sim)

        self._log(f"Conectando a {port or 'SIMULADOR ECG'} @ {baudrate} bps...", "INFO")
        if self._serial_worker.connect_device():
            self._data_logger.start_logging()
            self._update_ui_state(connected=True, acquiring=False)
            self._log(f"Archivo de registro CSV activo: {self._data_logger.filepath}", "SUCCESS")

    def _on_disconnect_clicked(self):
        self._serial_worker.disconnect_device()
        self._data_logger.stop_logging()
        self._update_ui_state(connected=False, acquiring=False)
        self._log("Dispositivo desconectado.", "INFO")

    def _on_start_acq_clicked(self):
        self._serial_worker.start_acquisition()
        self._update_ui_state(connected=True, acquiring=True)
        self._log("Adquisición de señal iniciada en tiempo real.", "SUCCESS")

    def _on_stop_acq_clicked(self):
        self._serial_worker.stop_acquisition()
        self._update_ui_state(connected=True, acquiring=False)
        self._log("Adquisición pausada.", "WARNING")

    def _on_data_sample_received(self, raw_voltage: float):
        if abs(raw_voltage) > 6.0:
            return

        # 1. Filtro de Kalman
        filtered_voltage = self._kalman.update(raw_voltage)

        # 2. Formatear timestamp de alta precisión
        now_dt = datetime.now()
        ts_str = now_dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        # 3. Guardar en CSV continuo
        self._data_logger.log(raw_voltage, filtered_voltage, now_dt)

        # 4. Guardar en búfer para inserción a MySQL
        self._session_samples_buffer.append((ts_str, round(raw_voltage, 3), round(filtered_voltage, 3)))
        if len(self._session_samples_buffer) > 2000:
            self._session_samples_buffer.pop(0)

        # 5. Gráfica en tiempo real
        self._plot_widget.add_sample(raw_voltage, filtered_voltage)

        # 6. Actualizar métricas
        self._sample_counter += 1
        if raw_voltage < self._min_voltage:
            self._min_voltage = raw_voltage
        if raw_voltage > self._max_voltage:
            self._max_voltage = raw_voltage

        vpp = (self._max_voltage - self._min_voltage) if self._max_voltage != float('-inf') else 0.0

        # Detección de Pico R
        now_time = time.time()
        if filtered_voltage > self._peak_threshold:
            time_since_last_peak = now_time - self._last_r_peak_time
            if time_since_last_peak >= self._refractory_period:
                if self._last_r_peak_time > 0:
                    rr_seconds = time_since_last_peak
                    self._current_rr_ms = rr_seconds * 1000.0
                    instant_bpm = 60.0 / rr_seconds

                    if 35.0 <= instant_bpm <= 220.0:
                        self._current_bpm = 0.7 * self._current_bpm + 0.3 * instant_bpm
                        rhythm = "Taquicardia" if self._current_bpm > 100 else ("Bradicardia" if self._current_bpm < 60 else "Ritmo Sinusal")
                        self._val_bpm.setText(f"{int(round(self._current_bpm))} BPM")
                        self._val_rr.setText(f"{int(round(self._current_rr_ms))} ms")
                        self._plot_widget.update_bpm_hud(self._current_bpm, rhythm)

                self._last_r_peak_time = now_time

        self._val_kalman_volt.setText(f"{filtered_voltage:.3f} mV")
        self._val_max_volt.setText(f"{self._max_voltage:.3f} mV")
        self._val_min_volt.setText(f"{self._min_voltage:.3f} mV")
        self._val_vpp.setText(f"{vpp:.3f} mV")
        self._lbl_sample_count.setText(f"Muestras procesadas: {self._sample_counter}")

    def _on_serial_status_changed(self, is_connected: bool, message: str):
        self._log(message, "SUCCESS" if is_connected else "INFO")
        self._lbl_status_desc.setText(message)

    def _on_serial_error_occurred(self, error_message: str):
        self._log(error_message, "ERROR")

    def _on_device_unexpectedly_disconnected(self):
        self._data_logger.stop_logging()
        self._update_ui_state(connected=False, acquiring=False)
        self._log("¡ALERTA! Desconexión inesperada de hardware.", "ERROR")
        QMessageBox.critical(self, "Dispositivo Desconectado", "Se interrumpió la conexión serial con el microcontrolador.")

    def _on_kalman_param_changed(self):
        q_val = self._spin_q.value()
        r_val = self._spin_r.value()
        self._kalman.q = q_val
        self._kalman.r = r_val
        self._log(f"Kalman actualizado -> Q: {q_val:.5f}, R: {r_val:.4f}", "INFO")

    def _reset_kalman_params(self):
        self._spin_q.setValue(0.20000)
        self._spin_r.setValue(0.5000)

    def _update_ui_state(self, connected: bool, acquiring: bool):
        self._cmb_ports.setEnabled(not connected)
        self._cmb_baudrate.setEnabled(not connected)
        self._chk_simulation.setEnabled(not connected)
        self._btn_refresh_ports.setEnabled(not connected)

        self._btn_connect.setEnabled(not connected)
        self._btn_disconnect.setEnabled(connected)

        self._btn_start_acq.setEnabled(connected and not acquiring)
        self._btn_stop_acq.setEnabled(connected and acquiring)

        if not connected:
            self._badge_status.setText("DESCONECTADO")
            self._badge_status.setObjectName("badge_disconnected")
        elif acquiring:
            self._badge_status.setText("ADQUIRIENDO EN VIVO")
            self._badge_status.setObjectName("badge_acquiring")
        else:
            self._badge_status.setText("CONECTADO (EN ESPERA)")
            self._badge_status.setObjectName("badge_connected")

        self._badge_status.style().unpolish(self._badge_status)
        self._badge_status.style().polish(self._badge_status)

    def _export_plot_png(self):
        default_name = f"trazado_ecg_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Exportar Gráfica en Alta Resolución", default_name, "Imágenes PNG (*.png)"
        )
        if filepath:
            if self._plot_widget.export_to_png(filepath):
                self._log(f"Gráfica exportada en: {filepath}", "SUCCESS")
                QMessageBox.information(self, "Exportación Exitosa", f"Gráfica guardada en:\n{filepath}")
            else:
                self._log("Error al exportar imagen.", "ERROR")
                QMessageBox.critical(self, "Error", "No se pudo exportar la imagen.")

    def _export_data_csv(self):
        default_name = f"mediciones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Exportar Datos a CSV", default_name, "Archivos CSV (*.csv)"
        )
        if filepath:
            if self._data_logger.export_copy(filepath):
                self._log(f"Datos exportados a: {filepath}", "SUCCESS")
                QMessageBox.information(self, "Exportación Exitosa", f"Datos exportados en:\n{filepath}")
            else:
                self._log("Error al exportar CSV.", "ERROR")
                QMessageBox.critical(self, "Error", "No se pudo exportar el archivo CSV.")

    def _log(self, message: str, level: str = "INFO"):
        now_str = datetime.now().strftime("%H:%M:%S")
        color_map = {
            "INFO": "#38bdf8",
            "SUCCESS": "#00ff88",
            "WARNING": "#ffd166",
            "ERROR": "#ff3366"
        }
        color = color_map.get(level, "#dcdfe8")
        html_msg = f'<span style="color:#6b7280;">[{now_str}]</span> <b style="color:{color};">[{level}]</b> {message}'
        self._txt_log.append(html_msg)
        self._txt_log.verticalScrollBar().setValue(self._txt_log.verticalScrollBar().maximum())

    def _clear_log(self):
        self._txt_log.clear()

    def closeEvent(self, event):
        self._serial_worker.disconnect_device()
        self._data_logger.stop_logging()
        self._db_manager.disconnect()
        event.accept()

    # =========================================================================
    # ESTILOS MODO OSCURO (QSS) - CRITERIO 9
    # =========================================================================

    def _apply_dark_theme(self):
        qss = """
        QMainWindow, QWidget {
            background-color: #05080f;
            color: #dcdfe8;
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
            font-size: 12px;
        }

        QGroupBox {
            background-color: #0b111e;
            border: 1px solid #1a2333;
            border-radius: 8px;
            margin-top: 14px;
            padding: 10px 8px 8px 8px;
            font-weight: 700;
            font-size: 11px;
            color: #38bdf8;
            letter-spacing: 0.5px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 12px;
            padding: 0 5px;
            background-color: #0b111e;
        }

        QPushButton {
            background-color: #172033;
            color: #e2e8f0;
            border: 1px solid #2d3b55;
            border-radius: 6px;
            padding: 5px 10px;
            font-weight: 600;
            min-height: 20px;
        }
        QPushButton:hover {
            background-color: #22304d;
            border-color: #3b82f6;
        }
        QPushButton:pressed {
            background-color: #0c1424;
        }
        QPushButton:disabled {
            background-color: #0e1524;
            color: #475569;
            border-color: #1b2438;
        }

        QPushButton#btn_primary {
            background-color: #0284c7;
            border: 1px solid #0369a1;
            color: #ffffff;
        }
        QPushButton#btn_primary:hover {
            background-color: #0369a1;
        }
        QPushButton#btn_success {
            background-color: #059669;
            border: 1px solid #047857;
            color: #ffffff;
        }
        QPushButton#btn_success:hover {
            background-color: #047857;
        }
        QPushButton#btn_danger {
            background-color: #dc2626;
            border: 1px solid #b91c1c;
            color: #ffffff;
        }
        QPushButton#btn_danger:hover {
            background-color: #b91c1c;
        }
        QPushButton#btn_warning {
            background-color: #d97706;
            border: 1px solid #b45309;
            color: #ffffff;
        }
        QPushButton#btn_warning:hover {
            background-color: #b45309;
        }

        QComboBox, QDoubleSpinBox {
            background-color: #111a2e;
            border: 1px solid #243350;
            border-radius: 6px;
            padding: 4px 8px;
            color: #f1f5f9;
            min-height: 24px;
        }
        QComboBox:hover, QDoubleSpinBox:hover {
            border-color: #38bdf8;
        }
        QComboBox:focus, QDoubleSpinBox:focus {
            border-color: #38bdf8;
            background-color: #16223b;
        }
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 22px;
            border-left: 1px solid #243350;
        }
        QComboBox QAbstractItemView {
            background-color: #0b111e;
            border: 1px solid #243350;
            color: #f1f5f9;
            selection-background-color: #0284c7;
        }

        QCheckBox {
            spacing: 8px;
            color: #cbd5e1;
            font-weight: 600;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
            border-radius: 4px;
            border: 1px solid #2d3b55;
            background-color: #111a2e;
        }
        QCheckBox::indicator:checked {
            background-color: #00ff88;
            border-color: #00ff88;
        }

        QFrame#metric_card {
            background-color: #0b111e;
            border: 1px solid #1a2333;
            border-radius: 8px;
        }

        QLabel#badge_disconnected {
            background-color: #2b1117;
            color: #f87171;
            border: 1px solid #ef4444;
            border-radius: 6px;
            padding: 5px;
            font-weight: 800;
            letter-spacing: 1px;
        }
        QLabel#badge_connected {
            background-color: #082136;
            color: #38bdf8;
            border: 1px solid #0284c7;
            border-radius: 6px;
            padding: 5px;
            font-weight: 800;
            letter-spacing: 1px;
        }
        QLabel#badge_acquiring {
            background-color: #062618;
            color: #00ff88;
            border: 1px solid #059669;
            border-radius: 6px;
            padding: 5px;
            font-weight: 800;
            letter-spacing: 1px;
        }

        QTextEdit#system_log {
            background-color: #070b14;
            border: 1px solid #1a2333;
            border-radius: 6px;
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 11px;
            padding: 6px;
            color: #94a3b8;
        }

        QSplitter::handle {
            background-color: #172033;
            height: 4px;
        }
        """
        self.setStyleSheet(qss)
