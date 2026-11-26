# Guía Biomédica: Conexión del Módulo ECG AD8232 y Detección de Señal Cardíaca

## 1. Conexión del Hardware: AD8232 a Arduino Uno / Nano

El módulo **AD8232** es un circuito integrado de acondicionamiento de señales bioeléctricas para electrocardiografía (ECG).

```
   +-------------------+              +-------------------+
   |   Módulo AD8232   |              |    Arduino Uno    |
   +-------------------+              +-------------------+
   | 3.3V              | -----------> | 3.3V              |
   | GND               | -----------> | GND               |
   | OUTPUT            | -----------> | Pin Analógico A0  |
   | LO- (Leads Off -) | -----------> | Pin Digital 10    |
   | LO+ (Leads Off +) | -----------> | Pin Digital 11    |
   | SDN (Shutdown)    | -----------> | No conectado (NC) |
   +-------------------+              +-------------------+
```

---

## 2. Colocación de los 3 Electrodos (Triángulo de Einthoven)

El módulo AD8232 utiliza un cable estándar de 3 derivaciones con electrodos adhesivos de Ag/AgCl:

```
                  [ CUELLO ]
                      |
        (ROJO / RA)       (AMARILLO / LA)
         Clavícula           Clavícula
          Derecha            Izquierda
              \                 /
               \    [CORAZÓN]  /
                \             /
                 \           /
               (VERDE / RL o NEGRO)
                 Parte Inferior
                 Costilla Derecha
                    (Tierra)
```

| Código de Color | Identificador | Posición en el Cuerpo Humano | Función |
|---|---|---|---|
| **Rojo** | **RA** (*Right Arm*) | Clavícula derecha o muñeca derecha | Entrada Inversora (-) |
| **Amarillo** | **LA** (*Left Arm*) | Clavícula izquierda o muñeca izquierda | Entrada No Inversora (+) |
| **Verde / Negro** | **RL** (*Right Leg*) | Costilla inferior derecha o tobillo | Referencia de Tierra / Pierna Derecha |

---

## 3. Morfología de la Señal ECG y Parámetros Medidos

```
           R (Despolarización Ventricular: Pico agudo ~1.0 a 1.8 mV)
          /\
         /  \
  P     /    \        T (Repolarización Ventricular)
 _/\_  /      \     _--_
/    \/        \   /    \
      Q         \ /
                 S
|<- Intervalo PR ->|<-- Complejo QRS -->|<-- Segmento ST -->|
|<---------------------- Intervalo R-R -------------------->|
```

1. **Onda P:** Despolarización auricular (contracción de las aurículas). Amplitud típica: $0.1 - 0.25\text{ mV}$.
2. **Complejo QRS (Ondas Q, R, S):** Despolarización de los ventrículos cardíacos. El **Pico R** es el pulso más rápido y de mayor amplitud.
3. **Onda T:** Repolarización eléctrica de los ventrículos.
4. **Intervalo R-R:** Tiempo transcurrido entre dos picos R sucesivos.  
   $$\text{Frecuencia Cardíaca (BPM)} = \frac{60}{\text{Intervalo } R-R \text{ (segundos)}}$$

---

## 4. Función del Filtro de Kalman en Señales ECG

En la práctica médica, la señal de ECG sufre tres fuentes principales de ruido:
1. **Deriva de línea base (0.1 - 0.5 Hz):** Causada por la respiración del paciente.
2. **Ruido electromiográfico (EMG):** Microvoltajes generados por temblores musculares.
3. **Interferencia de red eléctrica (50 / 60 Hz):** Ruido electromagnético ambiental.

El **Filtro de Kalman 1D** pondera el modelo dinámico cardíaco frente a la incertidumbre de medición:
- **$Q$ (Ruido de Proceso = $0.05$):** Permite al filtro seguir las pendientes pronunciadas del complejo QRS sin recortar el pico R.
- **$R$ (Ruido de Medición = $0.80$):** Suprime el temblor muscular de alta frecuencia y las oscilaciones parásitas.
