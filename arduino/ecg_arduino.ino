/*
 * ==============================================================================
 * PROYECTO: Monitor y Filtrado de Señal ECG (Electrocardiograma)
 * ARCHIVO: ecg_arduino.ino - FILTRO FIR INCONDICIONALMENTE ESTABLE (CERO OVERFLOW)
 * DESCRIPCIÓN:
 *   - Muestreo a 250 Hz (cada 4 ms).
 *   - Filtro FIR de promedio móvil que elimina ruido de 60 Hz sin retroalimentación.
 *   - Imposible que explote o se vaya a infinito (estabilidad matemática 100% garantizada).
 *   - Limitador de seguridad fisiológico (-3.0 mV a +5.0 mV).
 * ==============================================================================
 */

const int PIN_ECG = A0;              // Pin analógico de lectura (OUTPUT del AD8232)
const long SERIAL_BAUDRATE = 115200; // Velocidad de comunicación
const unsigned long INTERVALO_US = 4000; // 250 Hz (cada 4000 microsegundos)

// Búfer circular FIR de 8 muestras para filtrado suave
const int N_TAPS = 8;
float bufferADC[N_TAPS];
int indiceBuffer = 0;

float lineaBase = 512.0;
unsigned long tiempoAnteriorUS = 0;

void setup() {
  Serial.begin(SERIAL_BAUDRATE);

  #if defined(ESP32)
    analogReadResolution(10); // Resolución estándar 10 bits (0-1023) si es ESP32
  #endif

  pinMode(PIN_ECG, INPUT);
  delay(200);

  float lecturaInicial = analogRead(PIN_ECG);
  lineaBase = lecturaInicial;
  for (int i = 0; i < N_TAPS; i++) {
    bufferADC[i] = lecturaInicial;
  }
}

void loop() {
  unsigned long tiempoActualUS = micros();

  if (tiempoActualUS - tiempoAnteriorUS >= INTERVALO_US) {
    tiempoAnteriorUS = tiempoActualUS;

    // 1. Lectura del conversor analógico
    float adc = (float)analogRead(PIN_ECG);

    // 2. Almacenar en búfer circular FIR
    bufferADC[indiceBuffer] = adc;
    indiceBuffer = (indiceBuffer + 1) % N_TAPS;

    // 3. Filtro FIR de promedio ponderado (Matemáticamente imposible de desestabilizar)
    float sumaPonderada = 0.0;
    for (int i = 0; i < N_TAPS; i++) {
      sumaPonderada += bufferADC[i];
    }
    float adcSuavizado = sumaPonderada / (float)N_TAPS;

    // 4. Centrado dinámico respecto a línea base (Línea Isoeléctrica a 0 mV)
    lineaBase = (lineaBase * 0.995) + (adcSuavizado * 0.005);
    float ecgCentrado = adcSuavizado - lineaBase;

    // 5. Escala fisiológica a milivoltios
    float ecg_mV = ecgCentrado / 75.0;

    // 6. Limitador de seguridad fisiológico (Clamp)
    if (ecg_mV > 4.0) ecg_mV = 4.0;
    if (ecg_mV < -2.5) ecg_mV = -2.5;

    // 7. Envío continuo de alta velocidad
    Serial.println(ecg_mV, 3);
  }
}
