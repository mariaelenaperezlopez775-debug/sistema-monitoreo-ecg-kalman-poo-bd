# Sistema Profesional de Monitoreo de Electrocardiograma (ECG) con Filtro de Kalman

[![Python Version](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12%20%7C%203.14-blue)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/GUI-PySide6%20%2F%20PyQt6-green)](https://wiki.qt.io/Qt_for_Python)
[![Plotting](https://img.shields.io/badge/Plotting-PyQtGraph-orange)](https://www.pyqtgraph.org/)
[![License](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)

Aplicación de escritorio biomédica desarrollada en **Python** con **PySide6 / PyQt6**, orientada a la adquisición en tiempo real, monitoreo clínico y estimación estocástica de señales de **Electrocardiografía (ECG)** capturadas con el módulo **AD8232** acoplado a un microcontrolador **Arduino**.

El sistema emula una **pantalla de monitor de signos vitales hospitalario**, integrando detección en tiempo real del complejo QRS (Pico R), cálculo de Frecuencia Cardíaca (BPM), intervalo R-R, amplitud pico a pico ($V_{pp}$) y un **Filtro de Kalman 1D** dinámico para la eliminación de ruido electromiográfico (EMG), temblor muscular y deriva de línea base por respiración.

<p align="center">
  <img src="captura_interfaz_monitor.png" alt="Monitor Clínico de ECG en Tiempo Real" width="850">
</p>

---

## 🌟 Características Principales

- **Trazado Clínico de ECG en Tiempo Real:**
  - Barrido continuo con capacidad para 900 muestras (3 a 6 complejos cardíacos P-Q-R-S-T simultáneos).
  - **Curva Azul Cian (`#38bdf8`):** Señal ECG cruda con ruido de electrodo y EMG.
  - **Curva Verde Neón (`#00ff88`):** Señal limpia filtrada con Kalman.
  - Línea isoeléctrica de referencia a 0.0 mV.
  - Cuadrícula médica de calibración (10 mm/mV, 25 mm/s).
- **Parámetros Cardíacos Extraídos en Vivo:**
  - **Frecuencia Cardíaca (HR / BPM):** Detección automática de picos R con clasificador de ritmo (Ritmo Sinusal, Taquicardia, Bradicardia).
  - **Intervalo R-R (ms):** Tiempo transcurrido entre latidos sucesivos.
  - **Amplitud del Pico R (Máximo en mV)**.
  - **Amplitud de la Onda S (Mínimo en mV)**.
  - **Voltaje Pico a Pico ($V_{pp}$ en mV)**.
  - **Potencial Instantáneo Filtrado (mV)**.
- **Filtro de Kalman 1D Sintonizable:**
  - Parámetros $Q$ (proceso) y $R$ (medición) ajustables en caliente mediante spinboxes.
  - Sintonizado para respetar la acelerada pendiente del complejo QRS sin achatamiento.
- **Modo Simulación ECG Fisiológico (75 BPM):**
  - Permite probar y demostrar el sistema completo sin necesidad de tener los electrodos conectados al cuerpo humano.
- **Multihilo Asíncrono con `QThread`:**
  - Adquisición en segundo plano sin congelamiento de interfaz.
  - Detección automática de desconexión física de electrodos / cable USB.
- **Almacenamiento Continuo y Exportación:**
  - Guarda automáticamente cada muestra con timestamp en [datos/mediciones_ecg.csv](datos/mediciones_ecg.csv).
  - Exportación instantánea del trazado a imagen PNG de alta resolución.
- **Compatibilidad Dual Total:**
  - Soporta **PySide6** y **PyQt6** de forma transparente mediante la capa `qt_compat.py`.

---

## 📐 Estructura del Proyecto

```text
proyecto_temperatura/
│
├── arduino/
│   ├── ecg_arduino.ino           # Firmware Arduino para sensor AD8232 con detección Leads-Off
│   └── temperatura_arduino.ino   # Firmware de respaldo para sensor térmico
│
├── python/
│   ├── main.py                   # Punto de entrada de la aplicación
│   ├── gui.py                    # Ventana principal del monitor ECG y telemetría cardíaca
│   ├── serial_manager.py         # QThread serie y generador de simulación sintética de ECG
│   ├── kalman_filter.py          # Clase del Filtro de Kalman 1D optimizado para ECG
│   ├── data_logger.py            # Gestor de persistencia en disco CSV (ecg_original, ecg_kalman)
│   ├── plotting.py               # Gráfica de monitor hospitalario con PyQtGraph y HUD
│   └── qt_compat.py              # Capa de compatibilidad unificada PySide6 / PyQt6
│
├── datos/
│   ├── mediciones_ecg.csv        # Registro histórico de bioseñales
│   └── crear_tabla_e_insertar.sql# Script SQL para LAMP / MySQL / phpMyAdmin
│
├── docs/
│   ├── conexion_ecg_ad8232.md    # Esquema de pines, triángulo de Einthoven y morfología P-Q-R-S-T
│   └── conexion_hardware.md      # Documentación complementaria
│
├── requirements.txt              # Dependencias de Python requeridas
├── README.md                     # Documentación técnica completa
└── LICENSE                       # Licencia MIT
```

---

## 🔄 Diagrama de Flujo del Sistema Biomédico

```mermaid
flowchart TD
    A["Electrodos Ag/AgCl (3 Derivaciones)"] --> B["Módulo AD8232 (Filtro Analógico y Amplificador)"]
    B --> C["Arduino ADC (Lectura Pin A0 @ 50 Hz)"]
    C --> D["Transmisión Serie UART (115200 bps)"]
    D --> E["SerialWorker (QThread en Segundo Plano)"]
    E --> F["MainWindow (Recepción de Amplitud en mV)"]
    F --> G["KalmanFilter1D (Eliminación de Ruido EMG y Red)"]
    G --> H["Detector de Picos R (QRS Detector)"]
    H --> I["Cálculo de BPM e Intervalo R-R (ms)"]
    G --> J["RealTimePlotWidget (Trazado ECG Azul y Verde Neón)"]
    G --> K["DataLogger (Escritura en mediciones_ecg.csv)"]
    I --> L["Panel de Telemetría Cardíaca (HR, R-R, Vpp, Picos)"]
```

---

## 🏛 Arquitectura Orientada a Objetos (UML)

```mermaid
classDiagram
    class MainWindow {
        -KalmanFilter1D _kalman
        -DataLogger _data_logger
        -SerialWorker _serial_worker
        -RealTimePlotWidget _plot_widget
        -float _current_bpm
        -float _current_rr_ms
        +init_ui()
        +connect_signals()
        +on_data_sample_received(raw_voltage)
        +detect_r_peak(filtered_voltage)
        +export_plot_png()
        +export_data_csv()
    }

    class SerialWorker {
        +pyqtSignal data_received
        +pyqtSignal connection_status
        +pyqtSignal device_disconnected
        -bool _is_running
        -bool _is_simulation
        +configure(port, baudrate)
        +connect_device() bool
        +disconnect_device()
        +run()
        -run_simulation_step()
    }

    class KalmanFilter1D {
        -float _q
        -float _r
        -float _x
        -float _p
        -float _k
        +update(measurement) float
        +set_parameters(q, r)
        +reset()
    }

    class RealTimePlotWidget {
        -deque _raw_data
        -deque _kalman_data
        -PlotCurveItem _curve_raw
        -PlotCurveItem _curve_kalman
        +add_sample(raw_mv, kalman_mv)
        +update_bpm_hud(bpm, rhythm)
        +autoscale()
        +clear_data()
        +export_to_png(filepath) bool
    }

    class DataLogger {
        -str _current_filepath
        -bool _is_logging
        +start_logging(path)
        +log(ecg_original, ecg_kalman)
        +stop_logging()
        +export_copy(dest_path) bool
    }

    MainWindow *-- SerialWorker
    MainWindow *-- KalmanFilter1D
    MainWindow *-- RealTimePlotWidget
    MainWindow *-- DataLogger
```

---

## ⚡ Conexión del Sensor AD8232 a Arduino

| Pin AD8232 | Conexión Arduino | Función |
|---|---|---|
| **3.3V** | **3.3V** | Alimentación positiva de bajo ruido |
| **GND** | **GND** | Tierra común de referencia |
| **OUTPUT** | **A0** | Señal analógica de electrocardiograma |
| **LO-** | **D10** | Detección de electrodo negativo desconectado |
| **LO+** | **D11** | Detección de electrodo positivo desconectado |

### Colocación de Electrodos (Triángulo de Einthoven)
- **Rojo (RA - Brazo Derecho):** Clavícula derecha.
- **Amarillo (LA - Brazo Izquierdo):** Clavícula izquierda.
- **Verde (RL - Pierna Derecha):** Costilla inferior derecha (electrodo de referencia de tierra).

---

## 🚀 Instalación y Ejecución

### 1. Cargar el Firmware en el Arduino
1. Abra el **Arduino IDE**.
2. Abra el archivo: `arduino/ecg_arduino.ino`.
3. Seleccione la placa (Arduino Uno / Nano) y el puerto COM.
4. Presione **Subir (Upload)**.

### 2. Instalar Dependencias en Python
Abra una consola en la carpeta del proyecto:

```powershell
cd C:\Users\maria\.gemini\antigravity\scratch\proyecto_temperatura
py -m pip install -r requirements.txt
```

### 3. Iniciar el Monitor de ECG
```powershell
cd python
py main.py
```

> [!TIP]
> Si no tiene el sensor físico conectado en este momento, active la casilla **Modo Simulación ECG (75 BPM)** y presione **Conectar** e **Iniciar Monitoreo** para observar el trazado cardíaco inmediato con todos los parámetros fisiológicos.

---

## 📄 Licencia

Este proyecto está distribuido bajo la [Licencia MIT](LICENSE). Libre para investigación académica, docencia y desarrollo de ingeniería biomédica.
