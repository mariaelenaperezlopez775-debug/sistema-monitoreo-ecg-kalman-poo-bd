"""
==============================================================================
PROYECTO: Monitor y Procesamiento de Señales ECG con Filtro de Kalman
MODULO: plotting.py
DESCRIPCIÓN:
    Widget de graficado en tiempo real de ALTA VELOCIDAD Y DEFINICIÓN QRS.
    Características:
      - Renderizado a 60 FPS (16 ms) para máxima fluidez y rapidez.
      - Selector de velocidad de barrido clínico (Detalle QRS 50 mm/s o Estándar 25 mm/s).
      - Ventana de visualización que expande la onda para apreciar claramente
        el complejo QRS: Onda P, Valle Q, Pico R agudo, Valle S y Domo T.
      - Cuadrícula médica con contraste hospitalario.
      - HUD de Frecuencia Cardíaca (BPM) y ritmo en tiempo real.
==============================================================================
"""

from collections import deque
from typing import Optional
from qt_compat import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, Qt, pyqtSignal, QColor, QTimer
)
import pyqtgraph as pg
import pyqtgraph.exporters


class RealTimePlotWidget(QWidget):
    """
    Componente visual que emula una pantalla de monitor hospitalario de alta velocidad
    con detalle fisiológico expandido del complejo QRS.
    """

    cursor_moved = pyqtSignal(float, float)

    def __init__(self, max_points: int = 350, parent: Optional[QWidget] = None):
        """
        :param max_points: 350 muestras a 250 Hz permiten ver 1.4 segundos en pantalla,
                           lo que ensancha y define con gran belleza cada complejo QRS.
        """
        super().__init__(parent)
        self._max_points = max_points

        # Búferes circulares O(1)
        self._raw_data = deque(maxlen=self._max_points)
        self._kalman_data = deque(maxlen=self._max_points)
        self._time_indices = deque(maxlen=self._max_points)
        self._sample_index = 0
        self._data_dirty = False

        self._bpm_display = 75
        self._rhythm_status = "Ritmo Sinusal"

        self._init_ui()

        # Temporizador desacoplado de renderizado a 60 FPS (16 ms) para máxima rapidez
        self._render_timer = QTimer(self)
        self._render_timer.timeout.connect(self._render_curves)
        self._render_timer.start(16)

    def _init_ui(self):
        """Configura la interfaz y la estética de monitor clínico."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        toolbar_layout = QHBoxLayout()
        toolbar_layout.setContentsMargins(8, 4, 8, 2)

        # Indicador de pulsaciones HUD en vivo
        self._lbl_bpm_hud = QLabel("❤️ HR: 75 BPM")
        self._lbl_bpm_hud.setStyleSheet("""
            color: #00ff88;
            font-size: 15px;
            font-weight: 900;
            background-color: #0d2818;
            border: 1px solid #00e676;
            border-radius: 4px;
            padding: 2px 10px;
        """)
        toolbar_layout.addWidget(self._lbl_bpm_hud)

        # Selector de Velocidad de Barrido
        toolbar_layout.addWidget(QLabel("Barrido:"))
        self._cmb_sweep_speed = QComboBox()
        self._cmb_sweep_speed.addItems([
            "Rápido (Detalle QRS - 50 mm/s)",
            "Estándar (Clínico - 25 mm/s)",
            "Panorámico (Ritmo - 12.5 mm/s)"
        ])
        self._cmb_sweep_speed.setCurrentIndex(0)  # Rápido por defecto
        self._cmb_sweep_speed.currentIndexChanged.connect(self._on_speed_changed)
        toolbar_layout.addWidget(self._cmb_sweep_speed)

        toolbar_layout.addStretch()

        self._lbl_cursor_info = QLabel("Cursor: --.--- mV | Muestra: ---")
        self._lbl_cursor_info.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 500;")
        toolbar_layout.addWidget(self._lbl_cursor_info)

        self._btn_autoscale = QPushButton("⟳ Autoescalar")
        self._btn_autoscale.setToolTip("Restablecer autoescalado óptimo")
        self._btn_autoscale.clicked.connect(self.autoscale)
        toolbar_layout.addWidget(self._btn_autoscale)

        self._btn_clear = QPushButton("🗑 Limpiar")
        self._btn_clear.setToolTip("Vaciar trazado de la pantalla")
        self._btn_clear.clicked.connect(self.clear_data)
        toolbar_layout.addWidget(self._btn_clear)

        layout.addLayout(toolbar_layout)

        # Configuración de fondo oscuro médico para contraste óptimo
        pg.setConfigOptions(antialias=True, background='#040711', foreground='#cbd5e1')

        self._plot_widget = pg.PlotWidget()
        self._plot_item = self._plot_widget.getPlotItem()

        self._plot_item.showGrid(x=True, y=True, alpha=0.35)
        self._plot_item.setLabel('left', 'Amplitud Cardíaca', units='mV', **{'color': '#38bdf8', 'font-size': '12px', 'font-weight': 'bold'})
        self._plot_item.setLabel('bottom', 'Tiempo Continuo (Detalle Complejo QRS)', **{'color': '#94a3b8', 'font-size': '11px'})
        self._plot_item.setTitle("MONITOR DE ELECTROCARDIOGRAMA - ALTA DEFINICIÓN QRS (250 Hz)", color="#f8fafc", size="12pt")

        legend = self._plot_item.addLegend(offset=(15, 15), brush=pg.mkBrush(4, 7, 17, 230), pen=pg.mkPen('#1e293b'))
        legend.setScale(0.95)

        # 1. Curva Cruda (Azul Cian): Entrada con ruido
        pen_raw = pg.mkPen(color=QColor('#38bdf8'), width=1.4, style=Qt.PenStyle.SolidLine)
        self._curve_raw = self._plot_item.plot(
            name="Señal ECG Cruda (AD8232)",
            pen=pen_raw
        )

        # 2. Curva Filtrada (Verde Neón Médico): Señal limpia y nítida
        pen_kalman = pg.mkPen(color=QColor('#00ff88'), width=2.8, style=Qt.PenStyle.SolidLine)
        self._curve_kalman = self._plot_item.plot(
            name="Señal ECG Filtrada (Complejo QRS)",
            pen=pen_kalman
        )

        # Línea isoeléctrica central (0.0 mV)
        isoelectric_line = pg.InfiniteLine(angle=0, pos=0.0, pen=pg.mkPen('#334155', width=1, style=Qt.PenStyle.DashDotLine))
        self._plot_item.addItem(isoelectric_line, ignoreBounds=True)

        # Mira de inspección (Crosshair)
        self._v_line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('#fbbf24', width=1.2, style=Qt.PenStyle.DashLine))
        self._h_line = pg.InfiniteLine(angle=0, movable=False, pen=pg.mkPen('#fbbf24', width=1.2, style=Qt.PenStyle.DashLine))
        self._v_line.setVisible(False)
        self._h_line.setVisible(False)
        self._plot_item.addItem(self._v_line, ignoreBounds=True)
        self._plot_item.addItem(self._h_line, ignoreBounds=True)

        self._plot_widget.scene().sigMouseMoved.connect(self._on_mouse_moved)

        # Rango vertical clínico predeterminado (-0.6 mV a +1.8 mV)
        self._plot_item.setYRange(-0.6, 1.8, padding=0.05)

        layout.addWidget(self._plot_widget)

    def _on_speed_changed(self, index: int):
        """Ajusta el ancho de la ventana para controlar la velocidad aparente de barrido."""
        speeds = [350, 650, 1100]
        new_size = speeds[index] if index < len(speeds) else 350
        self.set_buffer_size(new_size)

    def add_sample(self, raw_value: float, kalman_value: float):
        """Agrega la muestra a la memoria. El pintado ocurre a 60 FPS en QTimer."""
        self._sample_index += 1
        self._time_indices.append(self._sample_index)
        self._raw_data.append(raw_value)
        self._kalman_data.append(kalman_value)
        self._data_dirty = True

    def _render_curves(self):
        """Actualiza el trazado en pantalla a 60 FPS con fluidez total."""
        if self._data_dirty and len(self._time_indices) > 0:
            x_array = list(self._time_indices)
            self._curve_raw.setData(x_array, list(self._raw_data))
            self._curve_kalman.setData(x_array, list(self._kalman_data))
            self._data_dirty = False

    def update_bpm_hud(self, bpm: float, rhythm: str = "Ritmo Sinusal"):
        """Actualiza el indicador HUD de BPM."""
        self._bpm_display = int(round(bpm))
        self._rhythm_status = rhythm
        self._lbl_bpm_hud.setText(f"❤️ HR: {self._bpm_display} BPM ({rhythm})")

    def autoscale(self):
        """Autoescala los ejes X e Y asegurando límites ECG realistas."""
        self._plot_item.enableAutoRange(axis=pg.ViewBox.XAxis, enable=True)
        self._plot_item.setYRange(-0.8, 1.8, padding=0.08)

    def clear_data(self):
        """Limpia el trazado y restablece la escala normal."""
        self._raw_data.clear()
        self._kalman_data.clear()
        self._time_indices.clear()
        self._sample_index = 0
        self._curve_raw.clear()
        self._curve_kalman.clear()
        self._v_line.setVisible(False)
        self._h_line.setVisible(False)
        self._lbl_cursor_info.setText("Cursor: --.--- mV | Muestra: ---")
        self._plot_item.setYRange(-0.8, 1.8, padding=0.08)

    def set_buffer_size(self, size: int):
        """Modifica el tamaño de la ventana de muestras."""
        if size > 50:
            self._max_points = size
            self._raw_data = deque(self._raw_data, maxlen=size)
            self._kalman_data = deque(self._kalman_data, maxlen=size)
            self._time_indices = deque(self._time_indices, maxlen=size)

    def export_to_png(self, filepath: str) -> bool:
        """Exporta una imagen de alta resolución del trazado."""
        try:
            exporter = pg.exporters.ImageExporter(self._plot_item)
            exporter.parameters()['width'] = 1920
            exporter.export(filepath)
            return True
        except Exception:
            try:
                pixmap = self._plot_widget.grab()
                return pixmap.save(filepath, "PNG")
            except Exception:
                return False

    def _on_mouse_moved(self, pos):
        """Inspecciona las ondas con el cursor."""
        if self._plot_item.sceneBoundingRect().contains(pos):
            mouse_point = self._plot_item.vb.mapSceneToView(pos)
            x_val = mouse_point.x()
            y_val = mouse_point.y()

            self._v_line.setPos(x_val)
            self._h_line.setPos(y_val)
            self._v_line.setVisible(True)
            self._h_line.setVisible(True)

            self._lbl_cursor_info.setText(f"Cursor ECG: {y_val:.3f} mV | Muestra: {int(round(x_val))}")
            self.cursor_moved.emit(x_val, y_val)
        else:
            self._v_line.setVisible(False)
            self._h_line.setVisible(False)
