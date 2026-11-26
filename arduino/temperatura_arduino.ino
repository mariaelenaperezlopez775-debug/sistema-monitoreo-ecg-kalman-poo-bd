/*
 * ==============================================================================
 * PROYECTO: Monitor y Filtrado de Temperatura con Sensor LM35 y Filtro de Kalman
 * ARCHIVO: temperatura_arduino.ino
 * DESCRIPCIÓN: 
 *   Lee la señal analógica del sensor de temperatura analógico LM35, 
 *   realiza sobremuestreo (oversampling) para reducir ruido inicial del ADC,
 *   convierte el valor a grados Celsius (°C) y transmite la medición por el
 *   puerto serie en formato estructurado a alta velocidad.
 * 
 * CONEXIÓN DEL SENSOR LM35:
 *   - Pin 1 (Vs/+V): Conectar a +5V (o 3.3V) de Arduino.
 *   - Pin 2 (Vout):  Conectar al Pin Analógico A0 de Arduino.
 *   - Pin 3 (GND):   Conectar a GND de Arduino.
 * 
 * ESPECIFICACIONES DEL LM35:
 *   - Escala de salida: 10 mV por cada 1 °C (0.01 V/°C).
 *   - Rango lineal: -55 °C a +150 °C (con polarización positiva: 2 °C a 150 °C).
 * ==============================================================================
 */

// --- CONFIGURACIÓN DE PINES Y PARÁMETROS ---
const int PIN_LM35 = A0;             // Pin analógico de lectura
const long SERIAL_BAUDRATE = 115200; // Velocidad de transmisión serie
const int MUESTRAS_PROMEDIO = 10;    // Sobremuestreo de hardware para reducir ruido blanco de ADC
const unsigned long INTERVALO_MS = 100; // Periodo de muestreo: 100 ms (10 Hz)

// Referencia de voltaje del conversor analógico-digital (ADC) de 10 bits (0 - 1023)
// Ajuste a 5.0 si alimenta por USB estándar, o 4.95 - 5.05 medido con multímetro.
const float VOLTAJE_REFERENCIA = 5.0; 

// Variable para control de tiempo no bloqueante (evita delay())
unsigned long tiempoAnterior = 0;

void setup() {
  // Inicialización de la comunicación serie
  Serial.begin(SERIAL_BAUDRATE);
  while (!Serial) {
    ; // Esperar a que el puerto serie se conecte (necesario en Arduino Leonardo/Micro)
  }

  // Configuración del pin analógico como entrada
  pinMode(PIN_LM35, INPUT);

  // Mensaje inicial de diagnóstico (opcional, precedido por '#' para que Python lo ignore si lo desea)
  Serial.println(F("# INICIANDO SISTEMA LM35 - MONITOR DE TEMPERATURA"));
  Serial.println(F("# Formato: <temperatura_celsius>"));
}

void loop() {
  unsigned long tiempoActual = millis();

  // Ejecución periódica según INTERVALO_MS sin bloquear el microcontrolador
  if (tiempoActual - tiempoAnterior >= INTERVALO_MS) {
    tiempoAnterior = tiempoActual;

    // 1. Lectura con sobremuestreo
    long sumaLecturas = 0;
    for (int i = 0; i < MUESTRAS_PROMEDIO; i++) {
      sumaLecturas += analogRead(PIN_LM35);
      delayMicroseconds(50); // Breve retardo para estabilización del multiplexor ADC
    }
    float promedioADC = (float)sumaLecturas / MUESTRAS_PROMEDIO;

    // 2. Conversión de valor ADC a voltaje (en milivoltios)
    // Formula: V_in = (ADC / 1023.0) * VOLTAJE_REFERENCIA * 1000 mV
    float voltaje_mV = (promedioADC / 1023.0) * (VOLTAJE_REFERENCIA * 1000.0);

    // 3. Conversión de milivoltios a Grados Celsius
    // El sensor LM35 entrega 10 mV / °C => Temp = V_mV / 10.0
    float temperaturaC = voltaje_mV / 10.0;

    // 4. Envío por puerto serie con 2 decimales de precisión
    // Formato estándar limpio: "24.52" seguido de salto de línea '\n'
    Serial.println(temperaturaC, 2);
  }
}
