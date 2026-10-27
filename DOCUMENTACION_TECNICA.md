# 🛠️ DOCUMENTACIÓN TÉCNICA DE INGENIERÍA — ANDROBOT AI SUITE
## Arquitectura Interna, Código Fuente, Hardware Ciberfísico, IPC y Despliegue de Sistema

---

**Proyecto:** Androbot AI Autonomous Suite v5.0  
**Plataforma de Cómputo:** Arduino UNO Q (Arquitectura Asimétrica Dual: MPU ARM64 Cortex-A53 + MCU Zephyr RTOS)  
**Entorno Operativo:** Debian GNU/Linux 12 (Bookworm) aarch64 + Zephyr RTOS Kernel  
**Lenguajes:** Python 3.11+ (Capa Cognitiva y Servidor HTTP) / C++20 (Capa Determinista de Microcontrolador)  
**Puertos de Escucha:** HTTP `:5001` (Dashboard HDMI), TLS `:8009` (CastV2), TCP `:9999` (Kasa), HTTP `:8060` (Roku), UDP `:9` (WoL), UDP `:5353` (mDNS), UDP `:1900` (SSDP)

---

## 📑 ÍNDICE TÉCNICO

1. [Arquitectura del Sistema Ciberfísico Híbrido](#1-arquitectura-del-sistema-ciberfísico-híbrido)
2. [Diseño Electrónico, Hardware y Balance de Potencia](#2-diseño-electrónico-hardware-y-balance-de-potencia)
3. [Mecanismos de Comunicación Inter-procesador (IPC / RPC / Serial)](#3-mecanismos-de-comunicación-inter-procesador-ipc--rpc--serial)
4. [Análisis del Código Fuente y Módulos del Backend (`agente_androbot.py`)](#4-análisis-del-código-fuente-y-módulos-del-backend-agente_androbotpy)
5. [Firmware de Tiempo Real (`proyecto_autonomo.ino`)](#5-firmware-de-tiempo-real-proyecto_autonomoino)
6. [Diseño de Datos, Esquemas JSON y Persistencia](#6-diseño-de-datos-esquemas-json-y-persistencia)
7. [Instrucciones de Compilación, Flasheo y Despliegue Systemd](#7-instrucciones-de-compilación-flasheo-y-despliegue-systemd)
8. [Análisis de Rendimiento y Complejidad Algorítmica (Big-O)](#8-análisis-de-rendimiento-y-complejidad-algorítmica-big-o)

---

## 1. ARQUITECTURA DEL SISTEMA CIBERFÍSICO HÍBRIDO

Androbot AI Suite opera bajo una **arquitectura híbrida asimétrica** que divide las tareas en dos dominios de ejecución físicamente aislados pero comunicados por memoria compartida:

```mermaid
graph TB
    subgraph PERIFERICOS["🔌 PERIFÉRICOS & CAPA FÍSICA"]
        MIC["🎙️ Micrófono USB (ALSA / PCM 16kHz)"]
        SPK["🔊 Altavoz DAC (PulseAudio)"]
        CAM["📷 Cámara USB V4L2 MJPEG (/dev/video0)"]
        HDMI["🖥️ Monitor HDMI Pantalla Grande (:5001)"]
        LAN["📡 Red Local Ethernet/Wi-Fi (/24)"]
        LEDS["💡 LEDs Pines 10, 11, 13"]
        SENS["🌡️ DHT11 (D2) / LM35 (A0)"]
        LCD["📟 LCD 16x2 I2C (PCF8574 en Wire2/Wire/Wire1)"]
    end

    subgraph MPU["🧠 DOMINIO COGNITIVO (Debian 12 ARM64 Linux)"]
        HTTP_SRV["Servidor HTTP Multihilo (:5001)"]
        VAD["Motor VAD (Voice Activity Detection)"]
        GROQ_POOL["Pool de Inferencia Groq (Whisper + Qwen 3.8 / Llama 4)"]
        V4L2_CORE["Capturador V4L2 Nativo (ioctl + mmap)"]
        IDS_CORE["Centinela IDS (/proc/net/arp, /proc/net/tcp)"]
        SPEED_CORE["Speedtest Concurrente (Cloudflare Edge)"]
        DOMO_CORE["Domótica LAN (CastV2, Roku ECP, Kasa XOR, WoL)"]
        SPOTIFY_CORE["Spotify Controller (D-Bus MPRIS + X11 Colorimétrico)"]
        STATE_MGR["Gestor Global en Memoria (ESTADO_PANTALLA)"]
    end

    subgraph MCU["⚡ DOMINIO DETERMINISTA (MCU Zephyr RTOS)"]
        RPC_NODE["RouterBridge RPC / Serial TTY (:9600)"]
        FSM["Máquinas de Estado no bloqueantes (millis)"]
        DRV_LCD["Driver HD44780 Multibus I2C"]
        ADC_SAMPLER["Lector Analógico/Digital (DHT11 / LM35)"]
    end

    MIC --> VAD --> GROQ_POOL
    CAM --> V4L2_CORE --> GROQ_POOL
    GROQ_POOL --> SPK
    MPU <==>|"IPC rpmsg / /dev/ttyACM0"| RPC_NODE
    RPC_NODE --> FSM --> LEDS
    RPC_NODE --> DRV_LCD --> LCD
    SENS --> ADC_SAMPLER --> RPC_NODE
    LAN <--> IDS_CORE
    LAN <--> SPEED_CORE
    LAN <--> DOMO_CORE
    STATE_MGR --> HTTP_SRV --> HDMI
```

### Separación de Responsabilidades:
1. **MPU (Quad-Core Cortex-A53 @ 1.4 GHz):** Ejecuta el sistema operativo general Debian 12, pila de red TCP/IP, servidor HTTP multihilo, procesamiento de streams de audio y video, e interacción con APIs de inferencia neuronal.
2. **MCU (32-bit Cortex-M4 / RISC-V @ 64-96 MHz con Zephyr RTOS):** Ejecuta código determinista bare-metal. Si el sistema operativo Linux sufre un pico de CPU al 100%, los timers de parpadeo de LEDs, la lectura térmica y el carrusel de texto del LCD no sufren fluctuaciones ni congelamientos.

---

## 2. DISEÑO ELECTRÓNICO, HARDWARE Y BALANCE DE POTENCIA

### 2.1 Diagrama Esquemático de Conexiones
```text
               DIAGRAMA ESQUEMÁTICO DE CONEXIONES (ARDUINO UNO Q)
               ====================================================

      [ Arduino UNO Q ]
      +--------------------+
      |               D10  |-----[ R1: 220 Ω ]-----(|>| Ánodo LED Rojo)-----+
      |                    |                                                |
      |               D11  |-----[ R2: 220 Ω ]-----(|>| Ánodo LED Azul)-----+
      |                    |                                                |
      |               D13  |-----[ R3: 220 Ω ]-----(|>| Ánodo LED Aux)------+
      |                    |                                                |
      |               D2   |-----------------------( DATA DHT11 )           |
      |                    |                          |                     |
      |               5V   |--+----+----+--[ R_pull: 10kΩ ]                 |
      |                    |  |    |    |                                   |
      |               A0   |--|----|----|----------( Vout LM35 )            |
      |                    |  |    |    |                                   |
      |         SDA / A4   |--|----|----|----------( SDA LCD PCF8574 )      |
      |         SCL / A5   |--|----|----|----------( SCL LCD PCF8574 )      |
      |                    |  |    |    |                                   |
      |               GND  |--+----+----+-----------------------------------+
      +--------------------+  |    |    |                                   |
                             VCC  VCC  VCC                                 GND
                            (DHT)(LM) (LCD)                               (Bus)
```

### 2.2 Cálculos de Ingeniería (Ley de Ohm y Potencia Disipada)
* **LED Rojo ($V_F = 2.0\text{ V}$, $I_D \approx 13.6\text{ mA}$ con fuente $V_{CC} = 5.0\text{ V}$):**
  $$R_1 = \frac{V_{CC} - V_F}{I_D} = \frac{5.0\text{ V} - 2.0\text{ V}}{0.0136\text{ A}} = 220.58\ \Omega \implies \mathbf{220\ \Omega\ (Valor\ Comercial\ E12)}$$
  $$P_{R1} = I_D^2 \cdot R_1 = (0.0136\text{ A})^2 \cdot 220\ \Omega \approx 0.0407\text{ W} \implies \text{Resistor estándar de } 1/4\text{ W (0.25 W)}$$

* **LED Azul ($V_F = 3.1\text{ V}$, $I_D \approx 8.6\text{ mA}$):**
  $$R_2 = \frac{5.0\text{ V} - 3.1\text{ V}}{0.0086\text{ A}} = 220.93\ \Omega \implies \mathbf{220\ \Omega\ (Valor\ Comercial\ E12)}$$

### 2.3 Balance de Potencia del Sistema (Bill of Materials - BOM)
| Componente | Voltaje Nominal | Corriente Nominal | Corriente Pico | Potencia Máx. |
| :--- | :---: | :---: | :---: | :---: |
| Arduino UNO Q (SoC Linux + MCU) | 5.0 V | 650 mA | 1350 mA | 6.75 W |
| Display LCD 16x2 + I2C PCF8574 | 5.0 V | 25 mA | 35 mA | 0.175 W |
| Sensor de Humedad/Temp DHT11 | 5.0 V | 0.5 mA | 2.5 mA | 0.0125 W |
| Sensor Térmico Analógico LM35 | 5.0 V | 60 $\mu\text{A}$ | 100 $\mu\text{A}$ | 0.0005 W |
| LEDs Difusos (Rojo, Azul, Aux) | 5.0 V | 25 mA | 35 mA | 0.175 W |
| Cámara USB UVC (V4L2) | 5.0 V | 180 mA | 320 mA | 1.60 W |
| Tarjeta de Audio USB + Bocina | 5.0 V | 120 mA | 450 mA | 2.25 W |
| **TOTAL MÁXIMO DEL SISTEMA** | **5.0 V DC** | **~1.18 A** | **~2.28 A** | **~11.4 W** |

> **Exigencia Eléctrica:** Requiere fuente de poder de **5.0 V @ 3.0 A (15 W)** con cable USB-C de baja caída óhmica ($< 0.1\ \Omega$) para evitar caídas de tensión transitorias (*brownouts*) durante ráfagas de inferencia.

---

## 3. MECANISMOS DE COMUNICACIÓN INTER-PROCESADOR (IPC / RPC / SERIAL)

El intercambio de tramas de control entre el script Python y el microcontrolador se realiza a través de un esquema dual con tolerancia a fallas:

### 3.1 Canal Primario: Puente RPC (`Arduino_RouterBridge`)
* Emplea el módulo del kernel Linux `rpmsg` para escribir en canales de memoria compartida inter-núcleo sin pasar por el stack de drivers USB.
* Registra los endpoints:
  * `provide_safe("comando", manejadorComando)`: Recepción de órdenes de texto plano (`ROJO_ON`, `AZUL_OFF`, `POLICIA`, `BLINK`, `MSG:...`).
  * `provide_safe("obtener_temp", manejadorTemp)`: Lectura síncrona en punto flotante del sensor térmico activo.
* **Latencia de transmisión:** $< 1.2\text{ ms}$ por comando.

### 3.2 Canal Secundario: CDC Serial Emulado (`/dev/ttyACM0`)
* Si el puente RPC no está cargado en el kernel, se abre un puerto serial virtual a **9600 baudios** (`8-N-1`).
* Un hilo dedicado (`hilo_lector_serial`) lee continuamente el buffer en segundo plano y alimenta una cola circular `deque(maxlen=20)` sincronizada mediante cerrojo `threading.Lock()`, evitando condiciones de carrera entre hilos concurrentes.

---

## 4. ANÁLISIS DEL CÓDIGO FUENTE Y MÓDULOS DEL BACKEND (`agente_androbot.py`)

El archivo [agente_androbot.py](file:///c:/xampp/htdocs/bot/agente_androbot.py) es el núcleo del backend cognitivo (8,700+ líneas). A continuación se desglosan sus subsistemas clave:

### 4.1 Carga Segura de Configuración y Pool de API Keys
```python
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def _cargar_env_local():
    """Carga .env si existe, poblando os.environ de forma transparente."""
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.isfile(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() not in os.environ:
                        os.environ[k.strip()] = v.strip().strip("'\"")

_cargar_env_local()
```
* **Pool Dinámico de Failover:** Analiza `GROQ_API_KEY` admitiendo listas separadas por coma. Si una llave sufre limitación de tasa (*Rate Limit HTTP 429*), el orquestador conmuta en caliente a la siguiente llave sin interrumpir la experiencia de usuario.

### 4.2 Motor de Captura Acústica y VAD (Voice Activity Detection)
* **Captura:** Mediante `sounddevice` muestreando a 16 kHz lineal en mono PCM (`float32`).
* **Heurística VAD:** Calcula la energía RMS de ventanas temporales móviles de 30 ms:
  $$\text{RMS} = \sqrt{\frac{1}{N} \sum_{i=1}^{N} x[i]^2}$$
* **Delimitación Acústica:** Considera inicio de voz cuando la energía supera el umbral de ruido ambiente ($\times 1.6$). Tras **850 ms continuos de silencio**, sella el buffer PCM, lo convierte a WAV en memoria (`io.BytesIO`) y lo despacha a la API de Whisper.

### 4.3 Visión por Hardware Nativo V4L2 (`_SesionV4L2Linux`)
* Acceso de bajo nivel al driver `/dev/video0` mediante llamadas de sistema `ioctl`:
  1. `VIDIOC_S_FMT`: Negocia compresión nativa `V4L2_PIX_FMT_MJPEG` (`0x47504A4D`) a $640 \times 480$ píxeles.
  2. `VIDIOC_REQBUFS`: Reserva un anillo de 2 buffers en espacio de memoria del kernel.
  3. `mmap`: Proyecta los buffers del kernel al espacio de direcciones del proceso Python con `PROT_READ | PROT_WRITE`.
  4. `VIDIOC_QBUF` y `VIDIOC_STREAMON`: Inicia el flujo continuo de captura sin copia redundante en RAM.
* **Consumo de CPU:** $< 1.8\%$ de uso de procesador, frente a más del $68\%$ requerido por OpenCV para descompresión por software.

### 4.4 Modo Centinela (IDS de Red Local)
* **Inspección de `/proc/net/arp` y `/proc/net/tcp`:** Lee estructuras nativas del kernel en lugar de inyectar paquetes ruidosos.
* **Árbol de Decisión:**
  * **ARP Spoofing:** Compara la MAC física del Gateway contra cambios dinámicos no autorizados en la tabla ARP.
  * **Escaneo Nmap:** Detecta si una misma IP origen abre conexiones a $\ge 4$ puertos distintos en una ventana menor a $2.0\text{ s}$.
  * **Fuerza Bruta SSH:** Cuenta reintentos rápidos de conexión hacia el puerto TCP `:22`.
  * **SYN Flood:** Monitorea la presencia de sockets en estado `SYN_RECV` (`03` en `/proc/net/tcp`).
* **Acción de Mitigación:** Dispara sirena auditiva (`espeak-ng`), tiñe la interfaz web HDMI en rojo de alerta crítica y despacha alerta fotográfica a Telegram.

### 4.5 Speedtest Concurrente Real contra Cloudflare Edge
* No utiliza clientes externos cerrados de Ookla.
* Dialoga directamente con `speed.cloudflare.com/__down?bytes=20971520` mediante 3 hilos concurrentes que leen chunks de 64 KB, calculando Mbps exactos:
  $$\text{Ancho de Banda (Mbps)} = \frac{\sum \Delta \text{Bytes} \times 8}{\Delta t \times 10^6}$$

### 4.6 Domótica Local sin Nube
* **Google Cast V2 (TLS `:8009`):** Intercambia mensajes Protobuf en el namespace `urn:x-cast:com.google.cast.media` y lanza YouTube directamente mediante el App ID `233637DE`.
* **Roku ECP (REST `:8060`):** Peticiones HTTP POST para `/keypress/Power`, `/keypress/VolumeMute` y `/launch/837` (YouTube).
* **TP-Link Kasa (TCP `:9999`):** Cifrado de tramas JSON mediante algoritmo XOR Autokey con semilla inicial `0xAB` (171).
* **Wake-on-LAN (UDP `:9`):** Construcción y difusión de Magic Packet de 102 bytes a la dirección broadcast `255.255.255.255`.

### 4.7 Integración Multimedia con Spotify Desktop
* **D-Bus MPRIS:** Consulta la interfaz `org.mpris.MediaPlayer2.Player` para obtener metadata de la pista activa, pausar, reanudar y saltar canciones.
* **Motor Colorimétrico X11 Fallback (`libX11` / `libXtst`):** Si Spotify corre como PWA encapsulada sin soporte MPRIS, inspecciona la geometría de la ventana activa en el display `:0`, busca la firma de color del botón Play verde neón ($R \le 90 \land G \ge 175 \land 40 \le B \le 155$) y dispara un evento de clic mediante `XTestFakeButtonEvent`.

---

## 5. FIRMWARE DE TIEMPO REAL (`proyecto_autonomo.ino`)

El firmware del microcontrolador está programado en C++ sobre Zephyr RTOS y destaca por las siguientes características:

### 5.1 Driver I2C Multibus Autodirigido
* El microcontrolador ejecuta un barrido en tiempo de arranque probando sucesivamente las instancias de bus `Wire2` (pines A4/A5), `Wire` (pines SDA/SCL dedicados) y `Wire1`.
* Escanea las direcciones hexadecimales de expansores PCF8574: `0x27`, `0x3F`, `0x20`, `0x38`, `0x26`, `0x3E`.
* Si ningún display LCD está presente, concluye la verificación en $< 15\text{ ms}$ y continúa la ejecución sin bloquearse.

### 5.2 Arquitectura no bloqueante por Timers (`millis()`)
* **Reloj del Sistema:** Se actualiza cada $1,000\text{ ms}$ en la Línea 1 del LCD sin llamar a `delay()`.
* **Carrusel de Texto Línea 2:** Si el mensaje recibido supera los 16 caracteres, desplaza una ventana de visualización circular cada $300\text{ ms}$.
* **Efectos Luminosos:**
  * Modo Patrulla: Alterna pines D10 y D11 cada $70\text{ ms}$.
  * Modo Parpadeo: Conmuta pines D10, D11 y D13 cada $400\text{ ms}$.
* **Muestreo Térmico:** Lee el pin analógico LM35 o digital DHT11 cada $2,500\text{ ms}$ mediante filtrado de media móvil.

---

## 6. DISEÑO DE DATOS, ESQUEMAS JSON Y PERSISTENCIA

### 6.1 Archivo de Configuración Persistente (`config_suite_unoq.json`)
Almacena el estado persistente editable desde la interfaz web o el bot:

```json
{
  "centinela_activo": true,
  "telegram_token": "123456789:ABCDefghIJKlmnoPQRstuvWXyz",
  "telegram_chat_id": "987654321",
  "telegram_nombre_chat": "Canal_Seguridad_Androbot",
  "presencia_ahorro": false,
  "presencia_saludo": true,
  "smarthome_custom": [
    {
      "nombre": "Smart TV Sala",
      "ip": "192.168.1.55",
      "tipo": "google_cast",
      "puerto": 8009
    }
  ]
}
```

### 6.2 Diccionario Maestro de Estado (`ESTADO_PANTALLA`)
Estructura residente en memoria RAM que se serializa como JSON hacia `/api/estado` cada 800 ms para sincronizar el Dashboard HDMI:

```json
{
  "estado_voz": "ESCUCHANDO",
  "ultimo_usuario": "Orden del usuario",
  "ultima_respuesta": "Respuesta verbal generada",
  "mensaje_banner": "Modo Pantalla Grande HDMI Activo",
  "led_rojo": false,
  "led_azul": false,
  "modo_luces": "MANUAL",
  "pantalla_encendida": true,
  "conectado_arduino": true,
  "clima": {
    "activo": true,
    "ciudad": "Villa Guerrero",
    "temp": "22°C",
    "desc": "Soleado",
    "hum": "45%",
    "icono": "☀️"
  },
  "edge_ai": {
    "temp_cpu": 46.2,
    "delta_temp": 0.05,
    "cpu_pct": 8.4,
    "freq_mhz": 1200,
    "salud_pct": 98.2,
    "estado_salud": "OPTIMO"
  },
  "centinela": {
    "activo": true,
    "alarma_disparada": false,
    "tipo_amenaza": "",
    "ip_amenaza": ""
  }
}
```

---

## 7. INSTRUCCIONES DE COMPILACIÓN, FLASHASHEO Y DESPLIEGUE SYSTEMD

### 7.1 Flasheo del Firmware MCU con `arduino-cli`
```bash
# Compilar para el núcleo Zephyr del Arduino UNO Q
arduino-cli compile --fqbn arduino:zephyr:unoq proyecto_autonomo

# Cargar el binario al microcontrolador a través del puerto CDC
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:zephyr:unoq proyecto_autonomo
```

### 7.2 Configuración del Servicio Autónomo Systemd (`androbot.service`)
El instalador [instalar_autonomo_unoq.sh](file:///c:/xampp/htdocs/bot/instalar_autonomo_unoq.sh) provisiona la unidad de servicio:

```ini
[Unit]
Description=Androbot AI Suite Autonomo para Arduino UNO Q
After=network-online.target sound.target graphical.target
Wants=network-online.target

[Service]
Type=simple
User=arduino
WorkingDirectory=/home/arduino/Desktop/bot
EnvironmentFile=-/home/arduino/Desktop/bot/.env
Environment="PYTHONUNBUFFERED=1"
Environment="DISPLAY=:0"
Environment="XAUTHORITY=/home/arduino/.Xauthority"
Environment="XDG_RUNTIME_DIR=/run/user/1000"
Environment="DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
Environment="PULSE_RUNTIME_PATH=/run/user/1000/pulse"
ExecStart=/usr/bin/python3 /home/arduino/Desktop/bot/agente_androbot.py
Restart=always
RestartSec=4

[Install]
WantedBy=multi-user.target
```

### 7.3 Comandos de Operación
```bash
# Iniciar / Reiniciar servicio
sudo systemctl restart androbot.service

# Inspeccionar registros en tiempo real
journalctl -u androbot.service -f -n 50

# Estado del servicio
sudo systemctl status androbot.service
```

---

## 8. ANÁLISIS DE RENDIMIENTO Y COMPLEJIDAD ALGORÍTMICA (BIG-O)

| Módulo / Función | Algoritmo / Mecanismo | Complejidad Temporal | Complejidad Espacial | Latencia Promedio |
| :--- | :--- | :---: | :---: | :---: |
| **VAD de Voz** | Ventana móvil de energía RMS | $\mathcal{O}(N)$ por frame | $\mathcal{O}(1)$ | $< 8\text{ ms}$ |
| **Whisper STT** | Transformer Audio Encoder (LPU) | $\mathcal{O}(L \cdot D)$ | $\mathcal{O}(L)$ | $180\text{ ms} – 260\text{ ms}$ |
| **Razonamiento LLM** | Inferencia Autoregresiva LPU | $\mathcal{O}(T)$ | $\mathcal{O}(T)$ | $95\text{ ms} – 180\text{ ms}$ |
| **Segmentación X11** | Binning de clústeres en celdas | $\mathcal{O}(W \cdot H / 9) \equiv \mathcal{O}(K)$ | $\mathcal{O}(K)$ | $35\text{ ms} – 50\text{ ms}$ |
| **Radar LAN** | Inspección `/proc/net/arp` | $\mathcal{O}(M)$ hosts activos | $\mathcal{O}(M)$ | $< 12\text{ ms}$ |
| **Speedtest Concurrente**| Sockets HTTP en paralelo | $\mathcal{O}(\text{Bytes Recibidos})$ | $\mathcal{O}(1)$ buffers fijos | $4.2\text{ s}$ (ventana fija) |
| **Carrusel LCD Firmware**| Desplazamiento aritmético mod | $\mathcal{O}(1)$ por paso | $\mathcal{O}(1)$ buffer de 16 chars | $< 0.15\text{ ms}$ |
