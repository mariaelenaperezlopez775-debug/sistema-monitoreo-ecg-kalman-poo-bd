"""
==============================================================================
PROYECTO: Monitor y Filtrado de Señales ECG (Electrocardiograma) con Filtro de Kalman
MODULO: serial_manager.py
DESCRIPCIÓN:
    Administrador de comunicación serie asíncrona para módulos ECG (ej. AD8232).
    Ejecutado sobre un QThread independiente.
    Incluye:
      - Diagnóstico automático de recepción de datos por puerto COM.
      - Auto-conversión si el Arduino envía valores ADC crudos (0-1023) o milivoltios.
      - Habilitación de líneas DTR/RTS para compatibilidad con todas las placas Arduino.
      - Generador de simulación sintética de ondas cardíacas P-Q-R-S-T a 75 BPM.
==============================================================================
"""

import time
import math
import random
import re
from typing import List, Tuple
from qt_compat import QThread, pyqtSignal
import serial
import serial.tools.list_ports


class SerialWorker(QThread):
    """
    Hilo de trabajo (QThread) que ejecuta en segundo plano la recepción continua
    de datos del sensor ECG por puerto serie.
    """

    data_received = pyqtSignal(float)             # Amplitud ECG procesada (mV)
    connection_status = pyqtSignal(bool, str)     # Estado de conexión
    error_occurred = pyqtSignal(str)              # Errores
    device_disconnected = pyqtSignal()            # Desconexión inesperada de hardware

    def __init__(self, port: str = "", baudrate: int = 115200, timeout: float = 1.0):
        super().__init__()
        self._port = port
        self._baudrate = baudrate
        self._timeout = timeout
        
        self._serial_instance = None
        self._is_running = False
        self._is_acquiring = False
        self._is_simulation = False

        # Parámetros para generador de simulación ECG con ruido configurable (Criterio 5)
        self._sim_time = 0.0
        self._heart_rate_bpm = 75.0
        self._sampling_interval = 0.02  # 50 Hz
        self._noise_amplitude = 0.06    # Amplitud de ruido configurable en mV

    def configure(self, port: str, baudrate: int):
        self._port = port
        self._baudrate = baudrate

    def set_simulation_mode(self, enabled: bool):
        self._is_simulation = enabled

    def set_simulation_noise(self, noise: float):
        """Ajusta dinámicamente el ruido del simulador para demostración (Criterio 5)."""
        self._noise_amplitude = max(0.0, float(noise))

    @property
    def is_connected(self) -> bool:
        if self._is_simulation:
            return self._is_running
        return self._is_running and self._serial_instance is not None and self._serial_instance.is_open

    @property
    def is_acquiring(self) -> bool:
        return self._is_acquiring

    @staticmethod
    def get_available_ports() -> List[Tuple[str, str]]:
        ports = []
        try:
            for port in serial.tools.list_ports.comports():
                ports.append((port.device, port.description))
        except Exception:
            pass
        return ports

    def start_acquisition(self):
        self._is_acquiring = True

    def stop_acquisition(self):
        self._is_acquiring = False

    def connect_device(self) -> bool:
        if self._is_simulation:
            self._is_running = True
            self.start()
            self.connection_status.emit(True, "Modo de simulación de ECG activado (75 BPM).")
            return True

        if not self._port:
            self.error_occurred.emit("No se ha seleccionado ningún puerto COM.")
            return False

        try:
            self._serial_instance = serial.Serial(
                port=self._port,
                baudrate=self._baudrate,
                timeout=self._timeout,
                write_timeout=self._timeout
            )
            
            # Habilitar DTR y RTS (indispensable para despertar el puerto en Arduino)
            try:
                self._serial_instance.dtr = True
                self._serial_instance.rts = True
            except Exception:
                pass

            self._serial_instance.reset_input_buffer()
            self._serial_instance.reset_output_buffer()

            self._is_running = True
            self.start()
            self.connection_status.emit(True, f"Conectado a módulo ECG en {self._port} @ {self._baudrate} bps.")
            return True

        except serial.SerialException as ex:
            self._serial_instance = None
            self._is_running = False
            self.error_occurred.emit(f"Error al abrir {self._port}: {str(ex)}")
            self.connection_status.emit(False, "Error de conexión.")
            return False

    def disconnect_device(self):
        self._is_acquiring = False
        self._is_running = False

        if self.isRunning():
            self.wait(1500)

        if self._serial_instance is not None:
            try:
                if self._serial_instance.is_open:
                    self._serial_instance.close()
            except Exception:
                pass
            self._serial_instance = None

        self.connection_status.emit(False, "Módulo ECG desconectado.")

    def run(self):
        """
        Ciclo principal de lectura con diagnóstico automático.
        """
        received_samples_count = 0
        connect_start_time = time.time()
        diagnostic_warned = False
        first_line_logged = False

        while self._is_running:
            if self._is_simulation:
                self._run_simulation_step()
                time.sleep(self._sampling_interval)
                continue

            if self._serial_instance is None or not self._serial_instance.is_open:
                break

            # Diagnóstico: Si tras 3 segundos no llega ningún byte, advertir al usuario en consola
            if not diagnostic_warned and (time.time() - connect_start_time > 3.0):
                if received_samples_count == 0:
                    self.error_occurred.emit(
                        f"AVISO: {self._port} está abierto pero el Arduino NO ha enviado ningún dato aún. "
                        "Asegúrese de haber cargado el sketch en el Arduino IDE y que la velocidad coincida."
                    )
                    diagnostic_warned = True

            try:
                if self._serial_instance.in_waiting > 0:
                    raw_line = self._serial_instance.readline().decode('utf-8', errors='ignore').strip()
                    
                    if not raw_line or raw_line.startswith('#'):
                        continue

                    # Notificar en consola la primera trama recibida para verificación
                    if not first_line_logged:
                        self.connection_status.emit(True, f"Primera trama recibida de {self._port}: '{raw_line}'")
                        first_line_logged = True

                    # Extracción inteligente de valor numérico
                    num_match = re.search(r"[-+]?\d*\.?\d+", raw_line)
                    if num_match:
                        try:
                            val = float(num_match.group(0))

                            # AUTO-CONVERSIÓN: Si el Arduino envía valores de ADC crudos (0 a 1023),
                            # convertirlos automáticamente a milivoltios centrados en 0 mV
                            if 15.0 < val <= 1024.0:
                                val = (val - 512.0) * (3.3 / 1023.0)

                            received_samples_count += 1
                            if self._is_acquiring:
                                self.data_received.emit(val)
                        except ValueError:
                            pass
                else:
                    time.sleep(0.005)

            except (serial.SerialException, OSError) as ex:
                self._is_running = False
                self._is_acquiring = False
                self.error_occurred.emit(f"Pérdida de conexión serie: {str(ex)}")
                self.device_disconnected.emit()
                break
            except Exception as ex:
                self.error_occurred.emit(f"Error de lectura serie: {str(ex)}")
                time.sleep(0.02)

    def _run_simulation_step(self):
        """
        Genera onda sintética con complejo P-Q-R-S-T a 75 BPM.
        """
        self._sim_time += self._sampling_interval
        beat_period = 60.0 / self._heart_rate_bpm
        t = self._sim_time % beat_period

        def gaussian(t_val, center, width, amp):
            return amp * math.exp(-((t_val - center) ** 2) / (2 * (width ** 2)))

        p_wave = gaussian(t, 0.12, 0.025, 0.18)
        q_wave = gaussian(t, 0.20, 0.012, -0.15)
        r_wave = gaussian(t, 0.24, 0.012, 1.45)
        s_wave = gaussian(t, 0.28, 0.015, -0.35)
        t_wave = gaussian(t, 0.44, 0.055, 0.32)

        cardiac_signal = p_wave + q_wave + r_wave + s_wave + t_wave
        baseline_wander = 0.08 * math.sin(2.0 * math.pi * 0.25 * self._sim_time)
        muscle_noise = random.gauss(0.0, self._noise_amplitude)

        ecg_sample = round(cardiac_signal + baseline_wander + muscle_noise, 3)

        if self._is_acquiring:
            self.data_received.emit(ecg_sample)
