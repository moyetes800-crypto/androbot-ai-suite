# 🤖 MANUAL MAESTRO DE REPLICACIÓN PASO A PASO — ANDROBOT AI SUITE

> **Guía Definitiva de Construcción, Configuración y Despliegue (Versión Evaluación & Taller Guiado)**  
> **Plataforma Principal:** Arduino UNO Q (Arquitectura Dual Asimétrica: MPU Debian 12 ARM64 + MCU Zephyr RTOS)  
> **Plataforma Alternativa / Híbrida:** PC o Laptop con Windows 10/11 o Linux (con o sin Arduino UNO Q por USB)  
> **Repositorio Base:** `https://github.com/moyetes800-crypto/androbot-ai-suite.git`  
> **Puerto del Dashboard Web ("Pantalla Grande"):** `http://127.0.0.1:5001`

---

## 🎯 Propósito de este Manual y Cómo Usarlo en tu Evaluación

Este manual está diseñado con **doble propósito**:

1. **Para tus compañeros (Replicadores):** Contiene cada comando exacto, archivo, conexión, librería, credencial y prueba necesaria para recrear **exactamente el mismo bot que ustedes construyeron**, sin pasos faltantes ni errores ocultos, ya sea directamente en un **Arduino UNO Q autónomo** o probándolo/desplegándolo desde una **laptop Windows o Linux**.
2. **Para ti (Instructor / Guía):** Al final de cada paso encontrarás bloques de **✅ Checkpoint de Verificación** y **🎓 Nota para el Guía**, de modo que puedas llevar al grupo sincronizado paso a paso, verificar que nadie se quedó atrás y resolver al instante cualquier contratiempo en vivo.

---

## 0. Visión Arquitectónica, Estructura del Proyecto y Agenda de Sesión

### 0.1 ¿Cómo funciona Androbot AI Suite?

Androbot AI Suite es un **Sistema Ciberfísico Autónomo 5-en-1** construido sobre una **arquitectura dual asimétrica** que divide el trabajo en dos capas coordinadas:

| Capa | Hardware / Entorno | Archivo Principal | Responsabilidades Exactas |
| :--- | :--- | :--- | :--- |
| **🧠 Capa Cognitiva y de Red (MPU)** | Debian 12 ARM64 en Arduino UNO Q (o PC Windows/Linux) con Python 3.11+ | `agente_androbot.py` (8,979 líneas) | Voz manos libres (`VAD → Whisper STT → LLM Groq → TTS multilingüe`), Visión Artificial (`V4L2` nativo / OpenCV / WebRTC + Groq Vision), Telemetría Edge AI, Centinela IDS, Radar LAN, Speedtest Cloudflare, Telegram forense, Domótica LAN sin nube (`CastV2`, `Roku`, `Kasa`, `Samsung/LG`, `WoL`), control de Spotify (`MPRIS`/`X11`/`Windows`) y servidor web HDMI (`:5001`). |
| **⚡ Capa Determinista (MCU)** | Coprocesador de tiempo real STM32 / Zephyr RTOS (`arduino:zephyr:unoq`) | `proyecto_autonomo/proyecto_autonomo.ino` (528 líneas) | Control físico `< 1 ms` sin `delay()`: Driver LCD 16x2 I2C multibus (`PCF8574` en `Wire2`/`Wire`/`Wire1`), reloj interno con carrusel de texto, control de LEDs (`D10`, `D11`, `D13`), modos Patrulla/Parpadeo y lectura de sensores (`DHT11` en `D2` / `LM35` en `A0`). |
| **🔗 Puente IPC / Serial** | Memoria compartida interna o USB CDC | `Arduino_RouterBridge` / `pyserial` (`9600 bps`) | En el UNO Q usa `arduino.app_utils.Bridge` / `arduino.router_bridge.Bridge` (`Bridge.provide_safe`); en PC o como respaldo abre `/dev/ttyACM0` o `COMx` a 9600 baudios. |

```text
[ Micrófono USB ] ──► VAD (16kHz PCM) ──► Groq Whisper STT ──► Router Local Instantáneo
[ Cámara UVC/Pixel ] ──► V4L2 mmap / WebRTC ──► Groq Vision          │
[ Red LAN /24 ] ◄──► Centinela IDS + Radar + Speedtest + Domótica    ├──► Groq LLM (Qwen 3.8 / GPT-OSS)
                                                                     │          │
[ Monitor HDMI :5001 ] ◄── Servidor HTTP Multihilo (Vanilla JS) ◄────┤          ▼
[ Celular Telegram ]   ◄── Bot API HTTPS (Texto + Foto Cámara) ◄─────┘    TTS Multilingüe ──► [ Bocina USB ]
                                                                     │
                           Puente RPC (RouterBridge) / USB Serial ───┴──► [ MCU Zephyr RTOS ]
                                                                            ├── LCD 16x2 I2C (PCF8574)
                                                                            ├── LEDs (D10, D11, D13)
                                                                            └── Temp (DHT11 D2 / LM35 A0)
```

### 0.2 Estructura Exacta de Carpetas y Archivos

> **⚠️ Regla crítica de carpeta Arduino:** `proyecto_autonomo.ino` **DEBE** vivir dentro de una subcarpeta llamada exactamente `proyecto_autonomo/`. Tanto `arduino-cli` como `agente_androbot.py` (`CARPETA_PROYECTO = os.path.join(BASE_DIR, "proyecto_autonomo")`) exigen esa ruta. Si se coloca el `.ino` suelto en la raíz, la compilación fallará.

```text
androbot-ai-suite/
├── agente_androbot.py              # Orquestador Python completo + Dashboard HDMI embebido (:5001)
├── proyecto_autonomo/
│   └── proyecto_autonomo.ino       # Firmware determinista C++ para Zephyr RTOS (LCD + LEDs + Temp)
├── requirements.txt                # Dependencias Python (Linux ARM64 y condicionales para Windows)
├── app.yaml                        # Manifiesto de aplicación del Arduino UNO Q (puerto 5001)
├── .env.example                    # Plantilla limpia de variables de entorno
├── .env                            # Credenciales reales (NO se sube a Git; protegido por .gitignore)
├── config_suite_unoq.json          # Persistencia local (Centinela, Telegram, presencia, webhooks)
├── instalar_autonomo_unoq.sh       # Instalador Debian ARM64 (apt + pip + servicio systemd)
├── .gitignore                      # Reglas de exclusión (.env, arduino-cli, .venv, cachés, logs)
├── README.md                       # Resumen del repositorio
└── DOCUMENTACION_TECNICA.md        # Especificación técnica de ingeniería
```

### 0.3 Plan Sugerido de Sesión y Reparto para el Equipo de 3 Expositores (60 a 90 minutos)

| Expositor | Pasos a Cargo | Tiempo Estimado | Meta / Entregable de los Compañeros |
| :--- | :--- | :---: | :--- |
| **👤 Guía 1 (Setup y Hardware)** | **Sección 0 y Pasos 1–4** | 25–30 min | Descargas listas, hardware conectado (UNO Q o Laptop), API Keys (Groq + Telegram), repo clonado, `.env`, dependencias instaladas y firmware flasheado (`DHT.h`). |
| **👤 Guía 2 (IA, Voz, Visión y Seguridad)** | **Pasos 5–8** | 25–30 min | Arranque de `agente_androbot.py`, pruebas de Voz Multilingüe, Visión IA (`V4L2`/WebRTC), Telemetría Edge AI + Estrés, Radar LAN, Speedtest, Centinela IDS y Telegram. |
| **👤 Guía 3 (Domótica, Web y Cierre)** | **Pasos 9–11** | 20–25 min | Smart Home LAN + Spotify, Dashboard HDMI (`:5001`), servicio `systemd` (UNO Q), aprobación del Checklist de 9 pruebas y soporte en vivo (Troubleshooting). |

### 0.4 Centro de Descargas Directas (`https://...`) y Prerrequisitos Previos a Clase

Comparte esta tabla con tus compañeros **un día antes** para que descarguen todo sin saturar el Wi-Fi del salón:

| Recurso / Programa | Obligatorio | Enlace Directo (`https://...`) | Notas de Instalación |
| :--- | :---: | :--- | :--- |
| **Código Androbot (ZIP directo)** | **Sí** | `https://github.com/moyetes800-crypto/androbot-ai-suite/archive/refs/heads/main.zip` | Descarga directa sin usar Git; conserva la subcarpeta `proyecto_autonomo/`. |
| **Repositorio GitHub** | **Sí** | `https://github.com/moyetes800-crypto/androbot-ai-suite` | Para clonar con `git clone`. |
| **Groq Cloud Console (API Keys)** | **Sí** | `https://console.groq.com/keys` | Crear cuenta gratis y generar 1 o 2 claves `gsk_...` (failover). |
| **Python 3.11+ (Oficial)** | **Sí** | `https://www.python.org/downloads/` | En Windows marcar obligatoriamente **"Add Python to PATH"**. |
| **Git (Oficial)** | Recomendado | `https://git-scm.com/downloads` | Necesario solo si clonan con `git clone`. |
| **Arduino CLI (Oficial)** | Solo UNO Q | `https://arduino.github.io/arduino-cli/latest/installation/` | Binarios Windows/Linux en `https://github.com/arduino/arduino-cli/releases`. |
| **Telegram `@BotFather`** | Opcional | `https://t.me/BotFather` | Enviar `/newbot`, copiar Token y escribir `"Hola"` a tu bot creado. |
| **Spotify (Desktop / Web)** | Opcional | `https://www.spotify.com/download/` | Para probar reproducción por voz (`open.spotify.com` también sirve). |
| **Visual Studio Code** | Opcional | `https://code.visualstudio.com/download` | Editor cómodo para abrir `.env` y revisar código en clase. |

> **🎓 Nota para el Guía (Kit de Respaldo del Equipo):** Lleven en una **memoria USB** la carpeta limpia del proyecto (sin tu `.env` personal) y el binario `arduino-cli.exe`, además de publicar la guía web interactiva (`docs/index.html`) en GitHub Pages (`https://moyetes800-crypto.github.io/androbot-ai-suite/`) para que el grupo entre desde un enlace `https://...` y copie comandos con 1 clic.

---

## PASO 1 • Preparación de Hardware y Conexiones (Modo Híbrido)

El sistema fue diseñado para operar en **tres configuraciones válidas** sin cambiar el código fuente. Elige la que corresponda al equipo de cada compañero:

### 1.1 Escenario A — Arduino UNO Q en Modo 100% Autónomo (Hub USB-C)

1. **Alimentación estable:** Conecta una fuente USB-C de **5.0 V @ 3.0 A (15 W)** con cable corto de buena calidad al puerto de energía/Hub PD. El sistema completo (SoC + HDMI + Audio USB + Cámara + LCD) alcanza picos de **~2.28 A (~11.4 W)**; usar un cargador débil provoca reinicios o cortes de audio.
2. **Periféricos en el Hub USB-C (lado Linux ARM64):**
   - **🎙️ Micrófono USB:** Para captura PCM continua a 16 kHz.
   - **🔊 Bocina USB o DAC con salida 3.5 mm:** Para las respuestas de voz TTS, sirena del Centinela y música.
   - **🖥️ Monitor o TV por HDMI:** Proyectará automáticamente el Dashboard *Pantalla Grande* (`http://127.0.0.1:5001`).
   - **📷 Cámara Web USB UVC o Smartphone Android (opcional):** Compatible con webcams USB estándar o un celular (ej. Google Pixel) conectado por USB en modo **Cámara web USB**.
   - **📡 Red:** Conecta el Arduino UNO Q al mismo Wi-Fi/Ethernet que tu laptop y dispositivos Smart TV.

```text
               [ Monitor / TV HDMI ]
                         ▲
                         │ HDMI
             ┌───────────┴───────────┐
[ 5V 3A ] ──►│      HUB USB-C        │──► [ 🎙️ Micrófono USB ]
             │  (conectado al UNO Q) │──► [ 🔊 Bocina / DAC USB ]
             └───────────┬───────────┘──► [ 📷 Webcam UVC / Celular ]
                         │
             ┌───────────▼───────────┐
             │    ARDUINO UNO Q      │ ◄── (Opcional) LCD 16x2 I2C + Protoboard
             └───────────────────────┘
```

### 1.2 Escenario B — Conexiones Físicas Opcionales (LCD 16x2 I2C y Protoboard)

> **Operación sin bloqueo:** Si un compañero **no tiene protoboard ni LCD**, el sistema funciona al 100% sin detenerse: el firmware detecta en `< 15 ms` que no hay pantalla I2C y proyecta todos los indicadores en el Dashboard HDMI.

Si se conecta electrónica física a los pines del Arduino UNO Q, sigue exactamente este pinout (coincide línea por línea con `proyecto_autonomo/proyecto_autonomo.ino`):

| Pin Arduino UNO Q | Componente | Conexión Eléctrica Exacta | Función en el Bot |
| :---: | :--- | :--- | :--- |
| **`SDA / SCL`** o **`A4 / A5`** | Display LCD 16x2 I2C (`PCF8574`) | `VCC → 5V`, `GND → GND`, `SDA/SCL` al bus I2C (`0x27` o `0x3F`). | Reloj `HH:MM:SS` + temperatura (Línea 1) y mensajes con carrusel (Línea 2). |
| **`D10`** | LED Rojo | `D10 → Resistencia 220 Ω → Ánodo (+) → Cátodo (-) → GND` | Control por voz (`ROJO_ON/OFF`) y estrobo rojo en Modo Patrulla. |
| **`D11`** | LED Azul | `D11 → Resistencia 220 Ω → Ánodo (+) → Cátodo (-) → GND` | Control por voz (`AZUL_ON/OFF`) y estrobo azul en Modo Patrulla. |
| **`D13`** | LED Auxiliar | `D13 → Resistencia 220 Ω → Ánodo (+) → Cátodo (-) → GND` | Encendido total (`ON`) y Modo Parpadeo (`BLINK`). |
| **`D2`** | Sensor `DHT11` (opcional) | `VCC → 5V`, `GND → GND`, `DATA → D2` (con pull-up `10 kΩ` a `5V`). | Temperatura y humedad ambiental real. |
| **`A0`** | Sensor `LM35` (respaldo opcional) | `VCC → 5V`, `GND → GND`, `Vout → A0` (escala 3.3V ADC). | Respaldo automático si el `DHT11` no responde. |

### 1.3 Escenario C — Replicación en Laptop Windows 10/11 o Linux

Tus compañeros también pueden replicar y correr el bot directamente en su laptop:
- **Sin placa física:** Usa el micrófono, bocinas y webcam de la laptop. El Dashboard `:5001` simula visualmente el estado de los LEDs y muestra telemetría, red, Centinela, Telegram, Visión IA, Smart Home y Spotify.
- **Con Arduino UNO Q conectado por cable USB a la laptop:** El bot detecta automáticamente el puerto (`COMx` en Windows o `/dev/ttyACM0` en Linux, VID `0x2341`) y controla la placa física en tiempo real a 9600 baudios.

> **✅ Checkpoint Paso 1:** Todos los equipos tienen energía estable, conexión a Internet/LAN, micrófono y bocina conectados (o integrados en laptop) y, si aplica, la placa Arduino UNO Q conectada.

---

## PASO 2 • Creación de Credenciales (Groq Cloud API y Bot de Telegram)

Antes de arrancar el agente, cada compañero necesita sus propias claves privadas (jamás se comparten en GitHub).

### 2.1 Obtener tu API Key Gratuita de Groq Cloud (Obligatoria para Voz STT, LLM y Visión)

1. Abre en el navegador **`https://console.groq.com`** e inicia sesión (con cuenta de Google o GitHub).
2. En el menú lateral izquierdo entra a **API Keys**.
3. Haz clic en **Create API Key**, ponle un nombre (ejemplo: `androbot-clase`) y copia la clave generada (empieza con `gsk_...`).
4. **Opcional pero recomendado (Failover automático):** Puedes crear una segunda clave de respaldo (`GROQ_API_KEY_2`). El agente soporta rotación automática si una clave alcanza límite de peticiones (`HTTP 429`).

### 2.2 Crear tu Bot de Telegram para Alertas Forenses y Fotos (Opcional / Recomendado)

1. Abre Telegram en tu celular o PC y busca la cuenta verificada **`@BotFather`**.
2. Envíale el comando `/newbot`.
3. Escribe un **nombre visible** (ej. `Androbot Seguridad`) y luego un **usuario terminado en `bot`** (ej. `androbot_equipo1_bot`).
4. `@BotFather` te entregará un **HTTP API Token** con el formato `123456789:AAH...`. **Guárdalo**.
5. **Paso indispensable que suele olvidarse:** Busca el enlace de tu nuevo bot en el mensaje de `@BotFather`, ábrelo y presiona **Iniciar** (o envíale el mensaje `"Hola"`). Sin ese primer mensaje, Telegram no permite autodetectar tu `Chat ID`.

> **✅ Checkpoint Paso 2:** Cada compañero tiene copiada su clave `gsk_...` de Groq y, si va a probar Telegram, su Token de `@BotFather` con al menos un mensaje enviado a su bot.

---

## PASO 3 • Obtención del Proyecto, Estructura `.env` e Instalación de Dependencias

### 3.1 Clonar el Repositorio Exacto

**En Arduino UNO Q (terminal Debian ARM64) o PC Linux:**
```bash
cd ~/Desktop
git clone https://github.com/moyetes800-crypto/androbot-ai-suite.git bot
cd bot
ls -la
```

**En Windows (PowerShell):**
```powershell
cd C:\Users\$env:USERNAME\Desktop
git clone https://github.com/moyetes800-crypto/androbot-ai-suite.git bot
cd bot
dir
```

*(Si no tienen `git` instalado, pueden descargar el ZIP desde GitHub o copiar la carpeta completa de la práctica, asegurándose de conservar la subcarpeta `proyecto_autonomo/proyecto_autonomo.ino`.)*

### 3.2 Configurar el Archivo de Variables de Entorno (`.env`)

`agente_androbot.py` carga automáticamente el archivo `.env` desde su misma carpeta usando `_cargar_env_local()` (con módulos estándar `os` y `re`, sin requerir `python-dotenv`).

**En Linux / Arduino UNO Q:**
```bash
cp .env.example .env
nano .env
```

**En Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
notepad .env
```

Pega tus datos siguiendo exactamente esta plantilla:
```env
# Clave principal de Groq Cloud (puedes separar varias por coma para failover automático)
GROQ_API_KEY="gsk_PEGA_AQUI_TU_CLAVE_REAL"

# Opcional: Claves de respaldo adicionales
# GROQ_API_KEY_2="gsk_tu_segunda_clave"
# GROQ_API_KEY_3="gsk_tu_tercera_clave"

# Puerto HTTP del Dashboard "Pantalla Grande"
PORT=5001

# Opcional: También se puede vincular visualmente desde el Dashboard web
TELEGRAM_BOT_TOKEN=""
TELEGRAM_CHAT_ID=""
```

Guarda el archivo (en `nano`: `Ctrl + O`, `Enter`, `Ctrl + X`). Verifica también que `app.yaml` declare `ports: [5001]` y que `config_suite_unoq.json` exista (si no existiera, `cargar_config_suite()` lo crea automáticamente al guardar cambios).

### 3.3 Instalar Paquetes del Sistema y Librerías Python

Aquí debes elegir el bloque según el sistema operativo donde estén replicando tus compañeros:

#### Opción A — En Arduino UNO Q (Debian 12 ARM64) o Linux

> **⚠️ ADVERTENCIA CRÍTICA DEL INSTRUCTOR (2 errores típicos en clase):**
> 1. Si el proyecto se transfirió desde Windows, `instalar_autonomo_unoq.sh` puede tener saltos de línea Windows (`\r\n`). **Límpialo siempre con `sed`** antes de ejecutarlo.
> 2. **NO ejecutes `sudo ./instalar_autonomo_unoq.sh`.** Ejecútalo como usuario normal (`./instalar_autonomo_unoq.sh`), ya que el script usa `whoami` e `id -u` para configurar PulseAudio y X11 (`DISPLAY=:0`, `/run/user/1000/pulse`) y pide `sudo` internamente solo para `apt` y `systemctl`. Si lo lanzas con `sudo`, tomará `root` y la voz/pantalla HDMI fallarán en `systemd`.

Si prefieres instalar primero solo las dependencias y probar en terminal (dejando el servicio `systemd` para el Paso 10):
```bash
# 1. Paquetes base del sistema Linux (audio USB, TTS, cámara V4L2, MPRIS Spotify y X11)
sudo apt-get update -y
sudo apt-get install -y \
    python3-pip python3-numpy python3-serial python3-psutil \
    portaudio19-dev alsa-utils pulseaudio-utils \
    v4l-utils dbus libx11-6 libxtst6 mpv espeak-ng playerctl

# 2. Librerías Python de requirements.txt
pip3 install --upgrade -r requirements.txt --break-system-packages || \
pip3 install --upgrade -r requirements.txt
```

**¿Qué instala cada paquete aquí y dónde se usa?**
- `portaudio19-dev`, `alsa-utils`, `pulseaudio-utils`: Capa de audio del sistema para `sounddevice` (micrófono USB) y reproducción por altavoz (`aplay`/`paplay`).
- `mpv`, `espeak-ng`: Reproductor de audio MP3 de `edge-tts`/Google TTS y sintetizador 100% offline de respaldo.
- `v4l-utils`: Utilidades para validar cámaras UVC `/dev/video*`.
- `dbus`, `playerctl`, `libx11-6`, `libxtst6`: Control de Spotify por D-Bus MPRIS y clic colorimétrico X11 vía `ctypes.CDLL`.
- `requirements.txt` instala: `groq>=0.11.0`, `pyserial>=3.5`, `numpy>=1.24.0`, `sounddevice>=0.4.6`, `edge-tts>=6.1.12`, `psutil>=5.9.0`.

#### Opción B — En Laptop Windows 10/11 (PowerShell)

Requisitos previos en Windows: **Python 3.11+** instalado desde `python.org` marcando **"Add Python to PATH"**.

```powershell
# 1. Crear y activar entorno virtual aislado
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# (Si PowerShell bloquea scripts, ejecutar una sola vez:)
# Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# 2. Actualizar pip e instalar todas las dependencias del proyecto
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Opcional: instalar OpenCV para usar la webcam USB / cámara integrada en Windows
pip install opencv-python
```

**¿Qué instala automáticamente en Windows?**
Además de `groq`, `pyserial`, `numpy`, `sounddevice`, `edge-tts` y `psutil`, las líneas condicionales (`sys_platform == "win32"`) de `requirements.txt` instalan:
- `pywin32>=306`: Habilita `pythoncom` y `win32com.client` (`SAPI.SpVoice`) para voz nativa en Windows.
- `Pillow>=10.0.0`: Habilita `PIL.ImageGrab` para localizar el botón verde Play de Spotify en Windows.
- `opencv-python` (opcional): Habilita la captura de cámara en Windows (`cv2.VideoCapture(0, cv2.CAP_DSHOW)`).

> **✅ Checkpoint Paso 3:** Ejecuta `python3 -c "import groq, serial, numpy, sounddevice, psutil; print('OK')"` (en Linux) o `python -c "import groq, serial, numpy, sounddevice, psutil, win32com.client; print('OK')"` (en Windows). Si imprime `OK`, el entorno Python está perfecto.

---

## PASO 4 • Firmware Determinista del MCU (`proyecto_autonomo.ino`) y Flasheo

*(Si un compañero está replicando solo en laptop sin placa Arduino UNO Q física, puede leer la explicación técnica de este paso para la evaluación y pasar directo al Paso 5.)*

### 4.1 Instalar `arduino-cli`, Core `arduino:zephyr` y Librería `DHT.h`

> **⚠️ Paso indispensable que evita el error `DHT.h: No such file or directory`:**  
> `proyecto_autonomo/proyecto_autonomo.ino` importa en sus 3 primeras líneas:
> - `#include <Arduino_RouterBridge.h>` (incluida en el core `arduino:zephyr`)
> - `#include <Wire.h>` (incluida en el core `arduino:zephyr`, expone `arduino::ZephyrI2C` sobre `Wire`, `Wire1`, `Wire2`)
> - `#include <DHT.h>` (**librería externa** `DHT sensor library` — debe instalarse con `arduino-cli lib install`).

**En Arduino UNO Q / Linux ARM64:**
```bash
# 1. Verificar si arduino-cli ya está instalado; si no, instalarlo en /usr/local/bin
which arduino-cli || curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | sudo BINDIR=/usr/local/bin sh

# 2. Actualizar índices e instalar el core oficial Zephyr para Arduino UNO Q
arduino-cli core update-index
arduino-cli core install arduino:zephyr

# 3. Instalar la librería DHT (instala también Adafruit Unified Sensor)
arduino-cli lib install "DHT sensor library"
```

**En Windows (PowerShell):**
```powershell
# Si tienes arduino-cli.exe en la carpeta del proyecto (o instalado vía winget install ArduinoSA.CLI):
.\arduino-cli.exe core update-index
.\arduino-cli.exe core install arduino:zephyr
.\arduino-cli.exe lib install "DHT sensor library"
```

### 4.2 ¿Cómo construimos el Firmware (`proyecto_autonomo/proyecto_autonomo.ino`)?

Explica a tus compañeros las **3 piezas clave de ingeniería** dentro del archivo `.ino`:

1. **Driver HD44780 I2C Multibus Propio (`detectarLcdI2C()` e `inicializarChipHd44780()`):**
   - No usa librerías externas propensas a bloqueos en Zephyr. Manipula directamente el expansor `PCF8574` en modo 4 bits (`LCD_BACKLIGHT = 0x08`, `LCD_EN = 0x04`, `LCD_RS = 0x01`).
   - En el arranque escanea sucesivamente `Wire2` (`A4/A5`), `Wire` (`SDA/SCL`) y `Wire1` probando primero `{0x27, 0x3F, 0x20, 0x38, 0x26, 0x3E}` y luego el rango `0x20–0x3F`. Si no detecta pantalla física, marca `lcdConectado = false` y continúa sin congelar la placa.
2. **Comunicación Dual Tolerante a Fallos (`setup()`):**
   - `Bridge.begin()` expone dos endpoints RPC internos en memoria compartida (`rpmsg`):
     - `Bridge.provide_safe("comando", ejecutarComandoBridge)` — recibe cualquier orden de texto.
     - `Bridge.provide_safe("obtener_temp", obtenerTempBridge)` — devuelve el `float` de temperatura al instante.
   - `Serial.begin(9600)` escucha en paralelo tramas terminadas en `\n` por `/dev/ttyACM0` o `COMx`.
3. **Máquinas de Estado No Bloqueantes con `millis()` (`loop()`):**
   - **Jamás usa `delay()` en `loop()`**, logrando respuestas `< 1 ms`:
     - Cada `1000 ms`: avanza el reloj interno `HH:MM:SS` y refresca la Línea 1 del LCD.
     - Cada `300 ms`: si el texto de la Línea 2 excede 16 caracteres, desplaza una ventana circular tipo carrusel (`obtenerVentanaLinea2()`).
     - Cada `2500 ms`: lee `DHT11` (`D2`); si devuelve `NaN`, hace fallback automático al ADC `LM35` (`A0`, fórmula `lecturaAdc * (3.3 / 1023.0) * 100.0`).
     - Cada `70 ms` (Modo `1` — Patrulla): alterna destellos rápidos entre `D10` (Rojo) y `D11` (Azul).
     - Cada `400 ms` (Modo `2` — Parpadeo): conmuta `D10`, `D11`, `D13` y `LED_BUILTIN`.

**Protocolo de Comandos que acepta el Firmware:**
`TIME:HH:MM:SS` • `MSG:texto` • `SCAN_LCD` • `TEMP` • `LCD_ON` / `LCD_OFF` • `ON` / `OFF` • `ROJO_ON` / `ROJO_OFF` • `AZUL_ON` / `AZUL_OFF` • `POLICIA` • `BLINK` • `PIN_<2..13>_ON` / `PIN_<2..13>_OFF`.

### 4.3 Compilar y Subir el Firmware al Arduino UNO Q

**En Arduino UNO Q / Linux:**
```bash
# Verificar el puerto detectado
arduino-cli board list

# Compilar pasando la CARPETA proyecto_autonomo (no el archivo .ino suelto)
arduino-cli compile --fqbn arduino:zephyr:unoq proyecto_autonomo

# Subir al coprocesador Zephyr (ajusta /dev/ttyACM0 si board list muestra otro puerto)
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:zephyr:unoq proyecto_autonomo
```

**En Windows (PowerShell):**
```powershell
.\arduino-cli.exe board list
.\arduino-cli.exe compile --fqbn arduino:zephyr:unoq proyecto_autonomo
.\arduino-cli.exe upload -p COM4 --fqbn arduino:zephyr:unoq proyecto_autonomo
```
*(Reemplaza `COM4` por el puerto que aparezca en `board list`.)*

> **🎓 Nota para el Guía (Auto-reparación con IA):** Recuérdales a tus compañeros que `agente_androbot.py` también incluye `compilar_y_subir()`: si durante la evaluación le piden por voz *"escribe el código en C++ para..."*, el bot genera el sketch, invoca `arduino-cli compile` y, si ocurre un error de compilación, le envía el error a Groq para corregir el código automáticamente y reintentar la subida.

> **✅ Checkpoint Paso 4:** `arduino-cli compile` y `arduino-cli upload` terminan sin errores. Si tienen LCD conectado, mostrará `12:30:00  24.5C` en la línea 1 y `Androbot UNO Q` en la línea 2.

---

## PASO 5 • Orquestador Central, Puente IPC/Serial y Arranque Inicial (`agente_androbot.py`)

### 5.1 Anatomía del Orquestador y Orden de Ejecución en `main()`

`agente_androbot.py` concentra toda la lógica cognitiva en un solo orquestador modular (facilitando portabilidad entre UNO Q y PC). Al arrancar `main()` ejecuta exactamente esta secuencia:

1. **Exclusión mutua de instancia única (Linux):** Abre `/tmp/androbot_unoq_single.lock` y aplica `fcntl.flock(LOCK_EX | LOCK_NB)` (stdlib) para impedir que dos procesos compitan por el puerto `:5001` y el micrófono.
2. **Carga de configuración y entorno:**
   - `_cargar_env_local()` lee `.env` y arma la lista `API_KEYS_GROQ` con rotación/failover.
   - `cargar_config_suite()` carga `config_suite_unoq.json` (estado Centinela, Telegram, presencia, Smart Home).
   - `configurar_dispositivos_audio_usb()` busca automáticamente micrófonos y bocinas USB en `sounddevice.query_devices()` y los fija como predeterminados en Linux.
3. **Arranque del Dashboard HDMI y 5 hilos de fondo (`iniciar_pantalla_grande_hdmi()`):**
   - `_loop_telemetria_edge` (cada `2.2 s`): temperatura SoC, CPU, RAM, ROM y salud predictiva.
   - `_loop_trafico_ancho_banda` (cada `1.8 s`): RX/TX, picos, paquetes/s y conexiones activas.
   - `_loop_ping_y_radar_lan` (cada `8.0 s` ping + IDS; cada `28.0 s` radar LAN + descubrimiento Smart Home).
   - `_loop_actualizar_clima` (cada `300 s`): consulta `wttr.in`.
   - `_loop_vigilancia_camara_y_suite` (cada `20.0 s`): libera la cámara tras `8.0 s` sin uso y detecta reconexión en caliente de cámara USB/Pixel.
   - Servidor HTTP multihilo `_ServidorHTTPReutilizable` en `0.0.0.0:5001` (con fallback `5002` y `8085`).
4. **Enlace MPU–MCU (`conectar_serial()` + `hilo_lectura_serial()`):**
   - Intenta primero `arduino.app_utils.Bridge` o `arduino.router_bridge.Bridge` (IPC interno del UNO Q).
   - Si no existe (por ejemplo en PC o sin Bridge), usa `pyserial` buscando puertos USB reales (`_filtrar_puertos_usb_reales()`, ignorando `/dev/ttyMSM*` y `COM1`), sincroniza el reloj cada `60 s`, lee temperatura y almacena el historial en `collections.deque(maxlen=20)` protegido por `threading.Lock()`.
5. **Prioridad de Ruteo de Órdenes (Cero Latencia en Comandos Locales):**
   Cuando llega una orden (por voz, teclado o botón del Dashboard `/api/cmd`), pasa por este filtro estricto antes de gastar tokens de IA:
   - **Nivel 1:** Comandos del sistema (`modo texto`, `modo voz`, `detectar`, `modo control`, `salir`).
   - **Nivel 2:** `ejecutar_accion_pc_y_musica()` — Speedtest, Centinela, Telegram, Visión IA, Smart Home, Radar LAN, Diagnóstico/Estrés Edge AI, Clima, Temporizadores, Spotify y Apps de PC.
   - **Nivel 3:** `traducir_comando_especial_led()` — LEDs (`D10`, `D11`, `D13`), modos Patrulla/Parpadeo, temperatura, hora y mensajes LCD.
   - **Nivel 4:** `determinar_modo()` distingue `CHARLA` (respuesta verbal breve) vs `CODIGO` (solo si el usuario pide explícitamente *"escribe el código en C++"*, *"genera un sketch"*, etc.) y consulta `llamar_ia()`.

### 5.2 Primera Prueba de Arranque en Terminal

Antes de automatizarlo con `systemd`, haz que todos tus compañeros ejecuten el bot manualmente para ver los logs en vivo:

**En Arduino UNO Q / Linux:**
```bash
# Modo normal (Voz autónoma manos libres + Dashboard HDMI)
python3 agente_androbot.py

# Si un compañero no tiene micrófono todavía, arrancar en modo teclado:
python3 agente_androbot.py --teclado
```

**En Windows (con `.venv` activo):**
```powershell
python agente_androbot.py

# O en modo teclado para pruebas silenciosas en salón:
python agente_androbot.py --teclado
```

> **🎓 Nota para el Guía (Parámetros útiles en clase):**
> - `--teclado` o `--texto`: arranca aceptando órdenes escritas en terminal (y desde la web `:5001`), evitando que 20 micrófonos del salón se disparen al mismo tiempo durante la explicación. Luego pueden escribir `modo voz` o `v` para probar el micrófono uno por uno.
> - `--sin-pantalla`: arranca el servidor `:5001` sin abrir automáticamente el navegador.

> **✅ Checkpoint Paso 5:** La terminal muestra el banner de Androbot, confirma `Interfaz visual activa en http://127.0.0.1:5001` y se abre el Dashboard sin errores de `ModuleNotFoundError` ni de API Key.

---

## PASO 6 • Pipeline de Voz Manos Libres Multilingüe (`VAD → STT → LLM → TTS`)

Este es el corazón conversacional del bot. Así fue implementado y así lo probarán tus compañeros:

### 6.1 Detección de Actividad de Voz (VAD) — `escuchar_microfono()`

- **Librerías:** `sounddevice>=0.4.6` (sobre `portaudio19-dev`), `numpy>=1.24.0`, `wave` e `io` (`io.BytesIO`, stdlib).
- **Cómo funciona exactamente:**
  1. Espera si `hablando_actualmente` (`threading.Event`) está activo + `180 ms` extra anti-eco para no auto-escucharse.
  2. Abre `sd.InputStream(samplerate=16000, channels=1, dtype="int16")` en bloques de `100 ms` (`1600` muestras).
  3. Descarta los 2 primeros bloques del driver y toma 4 bloques para calibrar dinámicamente el ruido de fondo:
     $$\text{RMS} = \sqrt{\frac{1}{N}\sum_{i=1}^{N} x_i^2}, \qquad \text{umbral\_voz} = \max(\text{ruido\_base} \times 2.5,\; 850.0)$$
  4. Mantiene un `pre_buffer = deque(maxlen=3)` (300 ms) para no cortar la primera sílaba. Inicia grabación tras **3 bloques consecutivos** por encima del umbral y corta automáticamente tras **1.1 segundos** de silencio continuo (`11` bloques).
  5. Empaqueta el audio como WAV 16-bit PCM en memoria RAM (`io.BytesIO`, cero escritura en disco) y lo envía a Groq.

### 6.2 Transcripción (Whisper STT) e Inferencia Conversacional (LLM)

- **Librería:** `groq>=0.11.0` consumiendo la API HTTPS de Groq Cloud.
- **STT:** Modelo `whisper-large-v3-turbo` (`language="es"`, `temperature=0.0`) con rotación de `API_KEYS_GROQ` y filtro de alucinaciones frecuentes de silencio (`"gracias."`, `"amara.org"`, `"suscríbete"`, textos ≤ 2 caracteres).
- **Prefijos tipo Alexa:** `limpiar_prefijo_asistente()` permite hablar directo o anteponer *"Oye Androbot"*, *"Alexa"*, *"Robot"*, *"Asistente"*.
- **LLM (`llamar_ia()`):** Poda el historial a los últimos **3 turnos** (`podar_historial`), elimina bloques `<think>...</think>` y rota automáticamente entre llaves y modelos:
  1. `qwen/qwen3.8-27b` (prioritario por velocidad y respuesta directa)
  2. `openai/gpt-oss-120b`
  3. `openai/gpt-oss-20b`

### 6.3 Síntesis de Voz Multilingüe en Cascada (TTS)

- **Segmentación automática (`_segmentar_texto_multilingue()`):** Detecta por rangos Unicode y expresiones regulares cuando una frase mezcla español con **japonés** (Hiragana/Katakana/Kanji), **coreano** (Hangul), **ruso** (Cirílico) o **inglés** (traducciones), pronunciando cada fragmento con su voz nativa (`VOCES_EDGE_TTS`: `es-MX-DaliaNeural`, `ja-JP-NanamiNeural`, `en-US-JennyNeural`, `fr-FR-DeniseNeural`, `de-DE-KatjaNeural`, `it-IT-ElsaNeural`, `pt-BR-FranciscaNeural`, `ru-RU-SvetlanaNeural`, `zh-CN-XiaoxiaoNeural`, `ko-KR-SunHiNeural`).
- **Cascada de 4 motores en `_sintetizar_segmento()`:**
  1. **Windows SAPI (`pywin32` / `win32com.client`):** Solo en Windows (`SAPI.SpVoice`, voces Sabina/Helena/Haruka/Zira).
  2. **`edge-tts` CLI (`edge-tts>=6.1.12`):** Voz neural de Microsoft en MP3 temporal (`tempfile`).
  3. **Google Translate TTS (`urllib.request`):** Respaldo HTTP dinámico (`translate.google.com/translate_tts`).
  4. **`espeak-ng` / `espeak` / `spd-say`:** Respaldo 100% offline en Linux si cae el Internet.
- **Reproducción (`_reproducir_archivo_audio()`):** En Linux intenta en orden `mpv → ffplay → mpg123 → paplay → aplay`; en Windows usa `mpv → ffplay → PowerShell MediaPlayer`.
- **Salvaguarda de seguridad:** `hablar_voz()` jamás lee código C++ en voz alta si detecta `#include` o `void setup`.

> **✅ Checkpoint Paso 6:** Prueba una orden de traducción multilingüe: *"¿Cómo se dice buenos días en japonés?"*. El bot debe responder en pantalla y pronunciar tanto la explicación en español como el japonés con voz nativa.

---

## PASO 7 • Visión Artificial Multimodal de Bajo Consumo (`V4L2 Nativo` + WebRTC + Groq Vision)

### 7.1 ¿Cómo funciona la Captura en 3 Capas de Respaldo?

En lugar de cargar OpenCV en el procesador ARM64 (que consume >68% CPU), construimos un motor jerárquico en `_capturar_un_frame_interno()`:

1. **Capa 1 (Prioritaria en Linux / UNO Q) — `_SesionV4L2Linux`:**
   - Usa únicamente la librería estándar de Python (`fcntl`, `mmap`, `ctypes`, `struct`, `select`, `os`) y las utilidades `v4l-utils`.
   - `detectar_camaras_uvc()` escanea `/sys/class/video4linux/video*`, verifica `VIDIOC_QUERYCAP` con la bandera `V4L2_CAP_VIDEO_CAPTURE (0x01)` (filtrando nodos internos de codec/metadatos) y prioriza webcams USB o teléfonos Android/Pixel.
   - Negocia compresión hardware `V4L2_PIX_FMT_MJPEG` (`0x47504A4D`) a `640×480` mediante `VIDIOC_S_FMT`, reserva un anillo de 2 buffers con `VIDIOC_REQBUFS`, los proyecta en RAM con `mmap` y extrae fotogramas JPEG directos (`\xff\xd8 ... \xff\xd9`) usando **< 2% de CPU**.
   - **Auto-liberación:** Tras `8.0 s` sin peticiones de cámara, `_cerrar_sesiones_camara_activas()` libera `/dev/video*` para llevar el consumo a `0%`.
2. **Capa 2 (Windows o respaldo Linux) — OpenCV (`cv2`) / `ffmpeg`:**
   - En Windows abre `cv2.VideoCapture(0, cv2.CAP_DSHOW)` si se instaló `opencv-python`. En Linux cae a `ffmpeg -f v4l2` si una cámara antigua solo entrega YUYV.
3. **Capa 3 (Universal sin drivers) — WebRTC desde el Navegador (`cam_browser_frame`):**
   - Si un compañero abre el Dashboard desde su celular o laptop y activa la cámara del navegador, el frontend envía frames Base64 a `POST /api/suite/action` (`action: "cam_browser_frame"`), alimentando exactamente el mismo motor de Visión IA.

### 7.2 Usar un Smartphone (ej. Google Pixel) como Cámara Web USB

1. Conecta el teléfono por USB al Hub del Arduino UNO Q (o a tu PC).
2. Desliza la barra de notificaciones de Android, toca **"Cargando este dispositivo por USB"** y selecciona **"Cámara web"** (*Webcam*).
3. En Linux verifica con `v4l2-ctl --list-devices` que aparezca `/dev/video0` (o similar). El bot lo autodetecta en caliente cada 20 s o al pulsar **Detectar Cámara** en el Dashboard.

### 7.3 Análisis Multimodal con Groq (`analizar_camara_con_ia()`)

Codifica el JPEG capturado en `base64` y consulta en cascada los modelos de `MODELOS_VISION_GROQ`:
1. `qwen/qwen3.8-27b`
2. `meta-llama/llama-4-scout-17b-16e-instruct`
3. `meta-llama/llama-4-maverick-17b-16e-instruct`

> **✅ Checkpoint Paso 7:** Coloca un objeto o texto frente a la cámara y di *"¿Qué tengo en la mano?"* o *"Lee este texto"* (o presiona **Analizar con Visión IA** en el panel de Cámara). Confirma que aparece el fotograma en `/api/cam/frame.jpg` y que Androbot describe lo que ve.

---

## PASO 8 • Telemetría Edge AI, Centinela IDS, Radar LAN, Speedtest y Telegram

Todos estos subsistemas se alimentan de forma pasiva y concurrente mediante los hilos de fondo que arrancan en `iniciar_pantalla_grande_hdmi()`.

### 8.1 Telemetría Predictiva Edge AI (`obtener_telemetria_edge_ai()`)

- **Fuentes de datos:** `/sys/class/thermal/thermal_zone0/temp` (temperatura SoC), `/proc/stat` y `/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq` (carga y frecuencia CPU), `/proc/meminfo` (RAM) y `shutil.disk_usage("/")` (almacenamiento). *(En Windows usa valores de respaldo seguros para pruebas visuales.)*
- **Modelo de salud operativa:** Evalúa el vector $[T_{\text{soc}},\; \Delta T/\text{min},\; \text{CPU}\%,\; \text{RAM}\%]$ para calcular `salud_pct` (10%–100%) y clasificar en **`OPTIMO`**, **`PRE-FALLA`** (≥ 62 °C o salud < 75%) o **`CRITICO`** (≥ 74 °C — dispara alerta térmica a Telegram).
- **Prueba de estrés controlada (`iniciar_prueba_estres_edge_ai(15)`):** Simula sobrecarga térmica durante máximo **15 segundos** para demostrar en vivo la transición `OPTIMO → PRE-FALLA → CRITICO` sin dañar la placa.

### 8.2 Radar LAN, Auditoría de Tráfico y Speedtest Real

- **Radar LAN (`escanear_red_lan_ahora()`):** Lee `/proc/net/arp`, `/proc/net/dev`, `/proc/net/tcp` (con respaldo multiplataforma de `psutil>=5.9.0`), mide latencia/jitter contra `1.1.1.1` / `8.8.8.8` y el Gateway, clasifica fabricantes por prefijo MAC (OUI) y permite marcar IPs bajo vigilancia (*Watchlist*).
- **Speedtest Real (`ejecutar_speedtest_real_mbps()`):** Sin dependencias de terceros; usa `urllib.request`, `ssl` y `threading`:
  1. **Ping y Jitter:** 3 sondas contra `https://speed.cloudflare.com/__down?bytes=0`.
  2. **Descarga:** 3 hilos concurrentes durante **4.2 s** desde `https://speed.cloudflare.com/__down?bytes=20000000` (respaldo `proof.ovh.net`), leyendo chunks de 64 KB.
  3. **Subida:** 2 hilos concurrentes durante **3.0 s** enviando bloques de 256 KB vía `POST` a `https://speed.cloudflare.com/__up`.

### 8.3 Modo Centinela (IDS Activo Anti-Falsos Positivos)

`auditar_amenazas_peligrosas_nodo()` inspecciona los sockets reales del kernel Linux (`/proc/net/tcp`, `/proc/net/tcp6`, `/proc/net/snmp` y `/var/log/auth.log` o `journalctl -u ssh`) y dispara `disparar_alerta_centinela()` ante firmas reales (con cooldown de 180 s anti-spam):

| Amenaza Detectada | Regla Exacta en `agente_androbot.py` |
| :--- | :--- |
| **Escaneo de Puertos Hostil** | Una misma IP remota contacta **≥ 5 puertos locales en escucha** en una ventana de **20 s**. |
| **Barrido Nmap a Puertos Cerrados** | Incremento súbito de **≥ 150 `TCP OutRsts`** en `/proc/net/snmp` (ignorado si corre Speedtest o Smart Home). |
| **Fuerza Bruta SSH / RDP** | **≥ 12 conexiones paralelas** a puertos `:22/:23/:3389` o **≥ 5 intentos fallidos** en `auth.log`/`journalctl` en **60 s**. |
| **Ataque DoS / SYN Flood** | **≥ 25 sockets** en estado `SYN_RECV` (`03`) o **≥ 60 conexiones entrantes** desde una misma IP. |
| **Intrusión de IP Vigilada** | Una IP marcada en *Watchlist* abre sesión hacia puertos críticos `:22`, `:23` o `:3389`. |

Cuando se dispara una amenaza (o un simulacro): suena la sirena bitonal generada con `numpy` + `sounddevice` (`sonar_sirena_centinela()`), el Dashboard se tiñe en **Alerta Roja**, Androbot anuncia verbalmente la IP atacante y despacha automáticamente la evidencia (texto + foto de cámara) a Telegram.

### 8.4 Vincular y Probar Alertas Forenses en Telegram

1. Abre el Dashboard (`http://127.0.0.1:5001`) y entra al módulo **🛡️ Centinela y Telegram**.
2. Pega el **Token** que te dio `@BotFather` en el Paso 2.
3. Asegúrate de haberle escrito `"Hola"` o `/start` a tu bot en Telegram y presiona **Autodetectar Chat ID** (llama a `https://api.telegram.org/bot<TOKEN>/getUpdates` y guarda todo automáticamente en `config_suite_unoq.json`).
4. Presiona **Enviar Reporte** y luego **Enviar Foto** (usa `sendMessage` JSON y `sendPhoto` `multipart/form-data` en `urllib.request` puro).

> **✅ Checkpoint Paso 8:**
> 1. Di *"Simular intruso"* (o pulsa el botón de simulacro): debe sonar la sirena, ponerse rojo el panel y llegar el mensaje (y foto si hay cámara) al celular en Telegram. Luego di *"Silenciar alarma"*.
> 2. Di *"Haz una prueba de velocidad"*: el velocímetro Canvas debe medir descarga, subida y ping en vivo.

---

## PASO 9 • Domótica Local Sin Nube (Smart Home LAN) y Control de Spotify

### 9.1 Domótica LAN con Sockets Puros (Cero SDKs Externos)

Todo el descubrimiento y control domótico vive dentro de `agente_androbot.py` usando únicamente `socket`, `ssl`, `select`, `struct` y `urllib.request` de la librería estándar:

| Protocolo / Dispositivo | Puerto y Transporte | Implementación Exacta en el Código |
| :--- | :---: | :--- |
| **Descubrimiento Multicast** | UDP `:5353` (mDNS) y `:1900` (SSDP) | `_descubrir_tvs_multicast()` + `_barrido_puertos_tv_subred()` paralelo sobre la subred `/24`. |
| **Google Cast v2 / Google TV** | TCP/TLS `:8009` | Serialización Protobuf manual (`_pb_varint`, `_pb_campo_str`, `_empaquetar_cast_msg`) en `urn:x-cast:com.google.cast.media`; lanza YouTube con App ID `233637DE`. |
| **Roku Smart TV (ECP)** | HTTP `:8060` | Peticiones `POST` a `/keypress/Power`, `/keypress/VolumeMute` y `/launch/837` (YouTube). |
| **Samsung / LG WebOS TV** | HTTP/S `:8001/:8002` y `:3000/:3001` | Consulta estado/lanza YouTube (`111299001912`) en Samsung y encendido Wake-on-LAN en Samsung/LG. |
| **TP-Link Kasa (Enchufes/Focos)** | TCP `:9999` | `_enviar_kasa_tplink()` cifra JSON con algoritmo **XOR Autokey** semilla `0xAB` (`171`). |
| **Wake-on-LAN (PCs/Laptops)** | UDP Broadcast `:9` | `_enviar_wol_magic_packet()` transmite paquete mágico de **102 bytes** (`6×0xFF + 16×MAC`) a `255.255.255.255`. |
| **Webhooks IoT Personalizados** | HTTP/HTTPS | Se agregan desde el Dashboard (`sh_add_webhook`) y se guardan en `config_suite_unoq.json` (`smarthome_custom`). |

### 9.2 Control Inteligente de Spotify Desktop y Web

1. **Resolución exacta de canción (`_resolver_track_spotify()`):** Cuando dices *"Reproduce Lamento Boliviano"*, el bot resuelve el ID exacto de 22 caracteres (`spotify:track:<ID>`) para reproducir la pista correcta en lugar de quedarse en la pantalla de búsqueda.
2. **Control en Linux (Arduino UNO Q):**
   - Prioriza **D-Bus MPRIS** usando `playerctl` (`_playerctl_spotify_primero()`, `_enviar_openuri_mpris_spotify()`).
   - **Respaldo Colorimétrico X11 (`_SCRIPT_X11_SPOTIFY`):** Si Spotify corre como PWA/navegador sin MPRIS, un subproceso carga dinámicamente `libX11.so.6` y `libXtst.so.6` vía `ctypes.CDLL`, escanea la ventana buscando el botón verde neón de Play (`#1ED760`) y ejecuta el clic simulado.
3. **Control en Windows:**
   - Usa teclas multimedia (`VK_MEDIA_PLAY_PAUSE`, `VK_MEDIA_NEXT_TRACK`, `VK_MEDIA_PREV_TRACK`, `VK_VOLUME_UP/DOWN/MUTE`) y, si abre una búsqueda, usa `user32` + `PIL.ImageGrab` (`Pillow`) para ubicar el botón verde y hacer clic.

> **✅ Checkpoint Paso 9:** Abre el modal **🏠 Smart Home LAN** y pulsa **Escanear Red** para listar los equipos descubiertos. Luego prueba *"Reproduce [canción]"*, *"Pausa la música"* y *"Sube el volumen"*.

---

## PASO 10 • Dashboard Web HDMI (`:5001`) y Despliegue Autónomo `systemd`

### 10.1 Servidor Web y API REST Embebida (`HTML_PANTALLA_GRANDE`)

El Dashboard está embebido íntegramente dentro de `agente_androbot.py` en **HTML5 + CSS3 Grid + Vanilla JavaScript + HTML5 Canvas (velocímetro 60 FPS) + SVG (gráficas de tráfico)**, consumiendo `< 25 MB` de RAM sin React ni Node.js. Se accede localmente en **`http://127.0.0.1:5001`** o desde cualquier celular/laptop en la misma red en **`http://<IP_DE_LA_PLACA>:5001`**.

**Mapa de Endpoints REST que expone el bot:**
| Método | Ruta | Propósito |
| :---: | :--- | :--- |
| `GET` | `/` | Sirve el Dashboard *Pantalla Grande* completo. |
| `GET` | `/api/status` | Devuelve `ESTADO_PANTALLA` en JSON en tiempo real + `boot_id` (auto-recarga del navegador al reiniciar el servicio). |
| `GET` | `/api/cam/frame.jpg` | Devuelve el último fotograma JPEG de la cámara (`204 No Content` si no hay cámara). |
| `POST` | `/api/cmd` | Inyecta una orden de texto (`{"cmd": "..."}`) directo a la cola `cola_comandos_ui` como si se hubiera dicho por voz. |
| `POST` | `/api/suite/action` | Acciones de la suite: `run_speedtest`, `toggle_sentinel`, `drill_sentinel`, `dismiss_sentinel`, `tg_autodetect`, `tg_save`, `tg_test_msg`, `tg_test_photo`, `cam_detect`, `cam_analyze`, `cam_toggle_presence`, `cam_browser_frame`, `cam_wake_greet`, `sh_scan`, `sh_exec`, `sh_add_webhook`. |
| `POST` | `/api/net/action` | Acciones de red: `scan`, `speedtest`, `ping_host`, `toggle_watch`, `clear_alerts`, `voice_report`. |

También incluye módulo de **Clima en tiempo real** (`wttr.in` consultado cada 5 min) y **Temporizadores por voz** (*"Pon un temporizador de 2 minutos"* / *"Cancelar temporizador"*).

### 10.2 Activar Modo 100% Autónomo con `systemd` (Solo Arduino UNO Q / Linux)

Una vez que el bot ya funcionó en la prueba manual del Paso 5 (`Ctrl + C` para detener la prueba manual), conviértelo en un servicio autónomo que arranque solo al encender la placa:

```bash
cd ~/Desktop/bot

# 1. Limpiar posibles saltos de línea Windows (CRLF -> LF) y dar permisos de ejecución
sed -i 's/\r$//' instalar_autonomo_unoq.sh
chmod +x instalar_autonomo_unoq.sh

# 2. Ejecutar SIN sudo al inicio (el script pedirá tu contraseña sudo internamente)
./instalar_autonomo_unoq.sh

# 3. Iniciar inmediatamente y verificar estado + logs en tiempo real
sudo systemctl restart androbot.service
sudo systemctl status androbot.service
journalctl -u androbot.service -f -n 50
```

**¿Qué configura exactamente `/etc/systemd/system/androbot.service`?**
- `User=<tu_usuario>` (ej. `arduino`) y `WorkingDirectory=<ruta_del_proyecto>`.
- `EnvironmentFile=-<ruta>/.env` para inyectar las claves Groq sin exponerlas.
- Variables de sesión gráfica y audio: `DISPLAY=:0`, `XAUTHORITY=/home/<usuario>/.Xauthority`, `XDG_RUNTIME_DIR=/run/user/<UID>`, `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/<UID>/bus` y `PULSE_RUNTIME_PATH=/run/user/<UID>/pulse`.
- `Restart=always` y `RestartSec=4` (auto-recuperación ante cualquier fallo).
- Elimina auto-arranques duplicados (`~/.config/autostart/androbot.desktop`).

### 10.3 Flujo de Sincronización Remota desde PC Windows hacia el UNO Q (Opcional)

Si un compañero edita archivos en su PC Windows y los envía al Arduino UNO Q por red local (reemplazando `192.168.1.68` por la IP real de su placa):

```powershell
# Enviar código y scripts actualizados (sin sobrescribir .env secreto de la placa)
scp agente_androbot.py requirements.txt app.yaml config_suite_unoq.json instalar_autonomo_unoq.sh arduino@192.168.1.68:/home/arduino/Desktop/bot/
scp proyecto_autonomo\proyecto_autonomo.ino arduino@192.168.1.68:/home/arduino/Desktop/bot/proyecto_autonomo/

# Reiniciar el servicio de forma remota
ssh arduino@192.168.1.68 "sudo systemctl restart androbot.service"
```

> **✅ Checkpoint Paso 10:** Al ejecutar `sudo systemctl status androbot.service` aparece `active (running)`, Chromium/Firefox abre automáticamente `http://127.0.0.1:5001` en el monitor HDMI y el panel se actualiza cada segundo sin intervención manual.

---

## PASO 11 • Checklist de Validación Final, Catálogo de Comandos, Stack Técnico y Troubleshooting

### 11.1 Checklist Oficial de Evaluación (9 Pruebas de Replicación Completa)

Marca cada casilla con tus compañeros para certificar que su réplica es 100% funcional:

- [ ] **Prueba 1 — Arranque y Dashboard (`:5001`):** `http://127.0.0.1:5001` (y desde otro equipo vía IP LAN) carga en vivo, reloj corriendo y `GET /api/status` responde JSON `200 OK`.
- [ ] **Prueba 2 — Firmware y Hardware MCU (si hay placa):** `arduino-cli compile` y `upload` exitosos; decir *"Activa modo patrulla"* / *"Mensaje en pantalla Hola Clase"* actualiza LEDs/LCD y Dashboard.
- [ ] **Prueba 3 — Voz Manos Libres y LLM:** Decir *"Oye Androbot, ¿quién eres?"* transcribe con Whisper, razona con Groq y responde por bocina sin auto-escucharse.
- [ ] **Prueba 4 — Síntesis Multilingüe:** Decir *"¿Cómo se dice gracias en japonés?"* y escuchar pronunciación en español + japonés nativo.
- [ ] **Prueba 5 — Telemetría Edge AI y Estrés:** Decir *"Diagnóstico del sistema"* y luego *"Inicia prueba de estrés"*; observar cambio de estado y salud durante 15 s.
- [ ] **Prueba 6 — Radar LAN y Speedtest:** Decir *"¿Quién está en mi red?"* y luego *"Haz una prueba de velocidad"*; verificar velocímetro Canvas en Mbps.
- [ ] **Prueba 7 — Centinela IDS y Telegram:** Vincular bot en el panel, decir *"Simular intruso"*, verificar sirena + pantalla roja + mensaje en Telegram, y luego decir *"Silenciar alarma"*.
- [ ] **Prueba 8 — Visión Artificial:** Con cámara USB, Pixel UVC o cámara WebRTC del navegador, decir *"¿Qué tengo en la mano?"* y luego *"Manda foto a Telegram"*.
- [ ] **Prueba 9 — Domótica LAN, Clima y Spotify:** Escanear equipos Smart Home, consultar *"¿Cómo está el clima hoy?"*, probar *"Pon un temporizador de 10 segundos"* y *"Reproduce [canción]"*.

---

### 11.2 Tarjeta Rápida de Comandos de Voz para Demostración en Vivo

| Categoría | Frases Exactas que Entiende Androbot |
| :--- | :--- |
| **💡 Hardware / LCD** | *"Prende el led rojo"*, *"Prende el led azul"*, *"Modo patrulla"*, *"Modo parpadeo"*, *"Apagar todo"*, *"Mensaje en pantalla Bienvenidos"*, *"¿Qué temperatura hay?"*, *"Apaga el lcd"* / *"Prende el lcd"* |
| **🧠 Edge AI y Sistema** | *"Diagnóstico del sistema"*, *"Inicia prueba de estrés"*, *"Detener prueba"*, *"¿Qué hora es?"*, *"¿Cómo está el clima hoy?"*, *"Pon un temporizador de 1 minuto"* |
| **🛡️ Red y Centinela** | *"¿Quién está en mi red?"*, *"Haz una prueba de velocidad"*, *"Activar modo centinela"*, *"Simular intruso"*, *"Silenciar alarma"*, *"Volver a Androbot"* |
| **👁️ Visión y Telegram** | *"¿Qué ves?"*, *"¿Qué tengo en la mano?"*, *"Lee este texto"*, *"Manda foto a Telegram"*, *"Manda reporte a Telegram"* |
| **🏠 Domótica y Música** | *"Smart home"*, *"Prende la tele"*, *"Reproduce Lamento Boliviano"*, *"Pausa la música"*, *"Siguiente canción"*, *"Sube el volumen"*, *"¿Qué canción suena?"* |
| **🌐 Idiomas y Código** | *"¿Cómo se dice hola en japonés?"*, *"Traduce buenas tardes al inglés"*, *"Escribe el código en C++ para parpadear el pin 13"* |

---

### 11.3 Tabla Consolidada de Librerías, Paquetes y APIs del Proyecto

| Categoría | Componente / Paquete | Dónde se Instala / Ubicación | Uso Exacto en Androbot AI Suite |
| :--- | :--- | :--- | :--- |
| **Python Externas** (`requirements.txt`) | `groq>=0.11.0` | `pip` (`venv` / `site-packages`) | API Groq: `whisper-large-v3-turbo` (STT), `qwen3.8-27b` / `gpt-oss` (LLM) y `llama-4-scout/maverick` (Visión). |
| **Python Externas** | `pyserial>=3.5` | `pip` / apt `python3-serial` | Comunicación USB CDC (`9600 bps`) y autodetección de puertos (`serial.tools.list_ports`). |
| **Python Externas** | `numpy>=1.24.0` | `pip` / apt `python3-numpy` | Energía RMS del VAD, generación de beeps y sirena bitonal del Centinela. |
| **Python Externas** | `sounddevice>=0.4.6` | `pip` (requiere `portaudio19-dev`) | Captura PCM 16 kHz del micrófono USB y salida de tonos por bocina. |
| **Python Externas** | `edge-tts>=6.1.12` | `pip` (CLI `edge-tts` en `PATH`) | Síntesis neural multilingüe (español, japonés, inglés, coreano, ruso, etc.). |
| **Python Externas** | `psutil>=5.9.0` | `pip` / apt `python3-psutil` | Contadores de red y telemetría multiplataforma (respaldo de `/proc`). |
| **Python Windows / Opc.** | `pywin32>=306`, `Pillow>=10.0.0`, `opencv-python` | `pip` (condicional Windows / opcional) | TTS SAPI (`win32com.client`), captura colorimétrica Spotify (`ImageGrab`) y webcam `cv2`. |
| **Python Nativa UNO Q** | `arduino.app_utils` / `arduino.router_bridge` | Preinstalada en imagen Debian UNO Q | Puente IPC interno `Bridge.call("comando", ...)` con el MCU STM32/Zephyr. |
| **Python Stdlib** | `http.server`, `socket`, `ssl`, `select`, `struct`, `urllib.request`, `fcntl`, `mmap`, `ctypes`, `threading`, `subprocess`, `wave`, `io`, `json`, `base64`, `re`, `collections`, `tempfile`, `shutil`, `webbrowser` | Incluida de fábrica en Python 3 | Servidor HTTP `:5001`, V4L2 nativo (`ioctl`+`mmap`), protocolos domóticos LAN, API Telegram, Speedtest, bloqueo `flock`, carga `.env` y concurrencia. |
| **Firmware C++** (`.ino`) | `Arduino_RouterBridge.h`, `Wire.h`, `DHT.h` + `arduino-cli` | Core `arduino:zephyr` + lib `DHT sensor library` | RPC inter-núcleo, driver HD44780 I2C multibus (`Wire2`/`Wire`/`Wire1`) y lectura `DHT11`. |
| **Sistema Debian Linux** (`apt`) | `portaudio19-dev`, `alsa-utils`, `pulseaudio-utils`, `mpv`, `espeak-ng`, `v4l-utils`, `dbus`, `playerctl`, `libx11-6`, `libxtst6` | `instalar_autonomo_unoq.sh` (`/usr/bin`, `/usr/lib/aarch64-linux-gnu`) | Audio USB, reproducción MP3, TTS offline, cámaras V4L2, Spotify MPRIS y clic X11. |
| **Frontend y APIs Cloud** | HTML5/CSS3/Vanilla JS/Canvas/SVG • Groq Cloud • Cloudflare Edge • `wttr.in` • Telegram Bot API • Google Translate TTS | Embebido en `agente_androbot.py` / Consumo HTTPS | Dashboard 60 FPS sin frameworks, inferencia IA, Speedtest Mbps, clima, alertas forenses y TTS de respaldo. |

---

### 11.4 Matriz de Solución Rápida de Fallos en Clase (Troubleshooting del Instructor)

| Problema en Vivo | Causa Exacta | Solución Inmediata (Comando o Acción) |
| :--- | :--- | :--- |
| **`/usr/bin/env: 'bash\r': No such file or directory`** al correr el instalador | Saltos de línea Windows (`CRLF`) en `instalar_autonomo_unoq.sh`. | Ejecuta `sed -i 's/\r$//' instalar_autonomo_unoq.sh && chmod +x instalar_autonomo_unoq.sh` y vuelve a correr `./instalar_autonomo_unoq.sh`. |
| **El bot arranca con `systemd`, pero no habla ni abre Chromium en HDMI** | Se ejecutó el instalador con `sudo ./instalar_autonomo_unoq.sh` y tomó `User=root` (`UID=0`). | Vuelve a correr `./instalar_autonomo_unoq.sh` **SIN `sudo`** como tu usuario normal (`arduino`), luego `sudo systemctl restart androbot.service`. |
| **`DHT.h: No such file or directory`** al compilar `.ino` | Falta la librería externa de sensor DHT en `arduino-cli`. | Ejecuta `arduino-cli lib install "DHT sensor library"` y vuelve a compilar pasando la **carpeta** `proyecto_autonomo`. |
| **`Error al abrir puerto /dev/ttyACM0` o `Permission denied`** | El usuario Linux no pertenece al grupo `dialout` o el puerto está ocupado. | Ejecuta `sudo usermod -aG dialout $USER` (re-inicia sesión) y verifica que no haya Arduino IDE / monitor serial abierto. |
| **Error `401` o `429` de Groq / la IA no responde** | No se editó `.env` (quedó `gsk_tu_clave_de_groq_aqui`) o se agotó la cuota gratuita de esa clave. | Revisa `cat .env` (o `notepad .env`), verifica que empiece con `gsk_`, y agrega una `GROQ_API_KEY_2` para failover automático. |
| **El micrófono no escucha o captura ruido del salón** | Dispositivo USB conectado después de arrancar o volumen/ruido ambiente alto. | Usa `python3 agente_androbot.py --teclado` en salones ruidosos, o reinicia tras conectar el USB (`sudo systemctl restart androbot.service`). |
| **`Ya hay una instancia activa de Androbot`** | Ya existe el servicio `systemd` o un proceso previo reteniendo `/tmp/androbot_unoq_single.lock`. | Detén el servicio primero: `sudo systemctl stop androbot.service` o `pkill -f agente_androbot.py` antes de correrlo manualmente. |
| **Telegram dice *"Envía primero un mensaje Hola"*** | Se creó el bot en `@BotFather`, pero el usuario nunca inició chat con su bot. | Abre tu bot en Telegram, presiona **Iniciar** (escribe `Hola`) y vuelve a pulsar **Autodetectar Chat ID** en el Dashboard. |
| **La cámara USB/Pixel no aparece** | El teléfono está en modo "Solo carga" o en Windows falta `opencv-python`. | En Android cambia USB a **"Cámara web"**; en Windows instala `pip install opencv-python`; o usa la cámara WebRTC directo desde el navegador. |
| **El LCD 16x2 prende pero muestra cuadros negros o vacío** | Contraste desajustado en el módulo I2C `PCF8574`. | Gira suavemente el potenciómetro azul en la parte trasera del módulo I2C hasta que se lean las letras con nitidez. |
