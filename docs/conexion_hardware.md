# Guía de Conexión y Calibración de Hardware: Sensor LM35 y Arduino

## 1. Pines del Sensor de Temperatura LM35 (Encapsulado TO-92)

Visto desde el frente (lado plano con texto hacia ti, patas hacia abajo):

```
       +--------------+
       |     LM35     |
       |  (lado plano)|
       +--------------+
          |    |    |
          1    2    3
         +Vs  Vout GND
```

| Pin | Nombre | Conexión en Arduino | Descripción |
|---|---|---|---|
| **1** | +Vs | **+5V** (o 3.3V) | Alimentación positiva de corriente continua (+4V a +30V) |
| **2** | Vout | **A0** (Pin Analógico) | Salida de voltaje lineal proporcional a la temperatura (10 mV / °C) |
| **3** | GND | **GND** | Tierra común de referencia |

---

## 2. Recomendaciones de Circuito para Minimizar Ruido Eléctrico

1. **Condensador de desacoplo de alimentación:**
   - Colocar un condensador cerámico de `0.1 µF (104)` entre el pin `+Vs` y el pin `GND` lo más cerca posible del sensor LM35.
2. **Cables de señal:**
   - Si la distancia entre el sensor y la placa Arduino supera los 20 cm, utilice cable apantallado o trenzado para evitar interferencias electromagnéticas (EMI).
3. **Carga capacitiva (Filtro RC opcional en Vout):**
   - Para cables largos, coloque una resistencia de amortiguamiento de 75 Ω a 100 Ω en serie con `Vout`, o una resistencia de 1 kΩ y un condensador de 1 µF a tierra formando un filtro pasabajas pasivo.

---

## 3. Modelo Matemático de Conversión

El sensor LM35 genera una salida lineal calibrada directamente en escala Celsius:

$$V_{out} = 10 \text{ mV/}^\circ\text{C} = 0.010 \text{ V/}^\circ\text{C}$$

En el Arduino Uno / Nano (ADC de 10 bits con rango de 0 a 1023 niveles y referencia de 5.0 V):

$$\text{Resolución por bit} = \frac{5.0 \text{ V}}{1023} \approx 4.887 \text{ mV/bit}$$

$$\text{Temperatura }(^\circ\text{C}) = \frac{\text{Lectura ADC} \times 5.0}{1023.0} \times 100.0$$
