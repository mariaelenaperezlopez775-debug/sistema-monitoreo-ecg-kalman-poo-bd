"""
==============================================================================
PROYECTO: Monitor y Filtrado de Señales ECG (Electrocardiograma) con Filtro de Kalman
MODULO: kalman_filter.py
DESCRIPCIÓN:
    Implementación del Filtro de Kalman Unidimensional (1D) optimizado para
    el filtrado de señales de electrocardiografía (ECG). Permite atenuar
    artefactos de movimiento y ruido electromiográfico (EMG) preservando la
    amplitud y nitidez del complejo QRS (Pico R).
==============================================================================
"""

class KalmanFilter1D:
    """
    Filtro de Kalman discreto de una dimensión (escalar) para señales biomédicas.
    
    Modelo:
      x_k = x_{k-1} + w_k,    w_k ~ N(0, Q)   [Dinámica cardíaca]
      z_k = x_k + v_k,        v_k ~ N(0, R)   [Ruido de electrodo / EMG / 60 Hz]
    """

    def __init__(self, q: float = 0.05, r: float = 0.8, initial_value: float = 0.0, initial_error: float = 1.0):
        """
        :param q: Varianza del ruido de proceso (Q). En ECG debe ser suficiente
                  para permitir transiciones rápidas del complejo QRS sin atenuar el pico R.
        :param r: Varianza del ruido de medición (R). Pondera la atenuación de ruido
                  muscular e interferencias de electrodos.
        :param initial_value: Estimación inicial de amplitud (0.0 mV).
        :param initial_error: Incertidumbre inicial.
        """
        self._q = float(q)
        self._r = float(r)
        
        self._x = float(initial_value)
        self._p = float(initial_error)
        self._k = 0.0
        self._is_initialized = False

    @property
    def q(self) -> float:
        return self._q

    @q.setter
    def q(self, value: float):
        if value > 0:
            self._q = float(value)

    @property
    def r(self) -> float:
        return self._r

    @r.setter
    def r(self, value: float):
        if value > 0:
            self._r = float(value)

    @property
    def state(self) -> float:
        return self._x

    @property
    def kalman_gain(self) -> float:
        return self._k

    def update(self, measurement: float) -> float:
        """
        Procesa una muestra de potencial ECG y retorna la estimación suavizada.

        :param measurement: Amplitud cruda de la señal ECG en mV.
        :return: Amplitud filtrada por Kalman.
        """
        measurement = float(measurement)

        if not self._is_initialized:
            self._x = measurement
            self._p = self._r
            self._is_initialized = True
            return self._x

        # Predicción
        x_pred = self._x
        p_pred = self._p + self._q

        # Corrección
        self._k = p_pred / (p_pred + self._r)
        self._x = x_pred + self._k * (measurement - x_pred)
        self._p = (1.0 - self._k) * p_pred

        return self._x

    def reset(self, initial_value: float = 0.0, initial_error: float = 1.0):
        self._x = float(initial_value)
        self._p = float(initial_error)
        self._k = 0.0
        self._is_initialized = False
