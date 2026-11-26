"""
==============================================================================
PROYECTO: Monitor y Filtrado de Señales ECG (Electrocardiograma) con Filtro de Kalman
MODULO: data_logger.py
DESCRIPCIÓN:
    Módulo para el registro persistente de trazas de electrocardiografía (ECG) en CSV.
    Guarda las señales crudas y filtradas por Kalman con timestamp de milisegundos.
==============================================================================
"""

import os
import csv
import shutil
from datetime import datetime
from typing import Optional


class DataLogger:
    """
    Gestiona el almacenamiento y exportación de datos ECG en formato CSV.
    
    Estructura de columnas:
        timestamp,ecg_original,ecg_kalman
    """

    DEFAULT_FILENAME = "mediciones_ecg.csv"

    def __init__(self, data_directory: Optional[str] = None):
        if data_directory is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            self._data_dir = os.path.join(base_dir, "datos")
        else:
            self._data_dir = data_directory

        os.makedirs(self._data_dir, exist_ok=True)

        self._current_filepath = os.path.join(self._data_dir, self.DEFAULT_FILENAME)
        self._file_handle = None
        self._csv_writer = None
        self._is_logging = False
        self._record_count = 0

    @property
    def is_logging(self) -> bool:
        return self._is_logging

    @property
    def record_count(self) -> int:
        return self._record_count

    @property
    def filepath(self) -> str:
        return self._current_filepath

    def start_logging(self, custom_path: Optional[str] = None):
        if self._is_logging:
            return

        if custom_path:
            self._current_filepath = custom_path
            os.makedirs(os.path.dirname(os.path.abspath(custom_path)), exist_ok=True)

        file_exists = os.path.exists(self._current_filepath) and os.path.getsize(self._current_filepath) > 0

        self._file_handle = open(self._current_filepath, mode="a", newline="", encoding="utf-8")
        self._csv_writer = csv.writer(self._file_handle)

        if not file_exists:
            self._csv_writer.writerow(["timestamp", "ecg_original", "ecg_kalman"])
            self._file_handle.flush()

        self._is_logging = True
        self._record_count = 0

    def log(self, ecg_original: float, ecg_kalman: float, dt: Optional[datetime] = None):
        if not self._is_logging or self._csv_writer is None:
            return

        if dt is None:
            dt = datetime.now()

        timestamp_str = dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        self._csv_writer.writerow([
            timestamp_str,
            f"{ecg_original:.3f}",
            f"{ecg_kalman:.3f}"
        ])
        
        self._record_count += 1

        if self._record_count % 10 == 0:
            self._file_handle.flush()

    def stop_logging(self):
        if not self._is_logging:
            return

        if self._file_handle and not self._file_handle.closed:
            self._file_handle.flush()
            self._file_handle.close()

        self._file_handle = None
        self._csv_writer = None
        self._is_logging = False

    def export_copy(self, destination_path: str) -> bool:
        try:
            if self._file_handle and not self._file_handle.closed:
                self._file_handle.flush()

            if os.path.exists(self._current_filepath):
                shutil.copy2(self._current_filepath, destination_path)
                return True
            return False
        except Exception:
            return False
