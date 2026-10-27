# 🤖 ANDROBOT AI SUITE — ARDUINO UNO Q
### Ecosistema Autónomo Edge AI, Ciberseguridad Activa (IDS), Visión Multimodal V4L2 y Control Ciberfísico en Tiempo Real

[![Platform](https://img.shields.io/badge/Platform-Arduino%20UNO%20Q-00979D?style=for-the-badge&logo=arduino&logoColor=white)](https://www.arduino.cc/)
[![OS](https://img.shields.io/badge/OS-Debian%2012%20ARM64%20%7C%20Zephyr%20RTOS-A81D33?style=for-the-badge&logo=debian&logoColor=white)](https://www.debian.org/)
[![AI Engine](https://img.shields.io/badge/AI%20Inference-Groq%20LPU%20Cloud-F55036?style=for-the-badge)](https://groq.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE.txt)

---

## 📖 DOCUMENTACIÓN TÉCNICA Y ACADÉMICA COMPLETA
> [!IMPORTANT]
> Este proyecto cuenta con un **Dossier Enciclopédico de Ingeniería de más de 680 líneas**, que detalla el modelado matemático, esquemáticos de circuitos, balance de potencia, comparativa con el estado del arte, matriz STRIDE, análisis de complejidad Big-O y el guion para jurado evaluador.
> 
> 👉 **[Consulta el Dossier Técnico Completo en DOCUMENTACION.md](DOCUMENTACION.md)**

---

## 🌟 DESCRIPCIÓN GENERAL

**Androbot AI Suite** es un **Sistema Ciberfísico Autónomo (CPS)** diseñado específicamente para la arquitectura híbrida asimétrica de la placa **Arduino UNO Q**:
* **Capa Cognitiva de Borde (MPU ARM64 Cortex-A53 / Debian 12):** Orquesta el reconocimiento de voz por hardware VAD, transcripción Whisper Large v3 Turbo, inferencia multimodal de visión, auditoría de red e interfaz gráfica HDMI a 1080p (`:5001`).
* **Capa de Control Determinista (MCU Zephyr RTOS):** Ejecuta máquinas de estado no bloqueantes (`millis`) para el gobierno de actuadores digitales, sensores de temperatura (DHT11/LM35) y pantalla LCD 16x2 I2C multibus con latencias de conmutación inferiores a **1 ms**.

A diferencia de los asistentes comerciales (Alexa, Google Home), Androbot opera con **Cero Dependencia de la Nube para Control Ciberfísico y Red Local**, incorporando además un **Sistema de Detección de Intrusos (IDS Centinela)** en el perímetro LAN.

---

## 🏛️ ARQUITECTURA DEL SISTEMA

```mermaid
graph TB
    subgraph PERIFERICOS["🔌 Periféricos y Hardware Ciberfísico"]
        MIC["🎙️ Micrófono USB"]
        SPK["🔊 Altavoz DAC"]
        CAM["📷 Cámara V4L2 MJPEG"]
        HDMI["🖥️ Monitor HDMI :5001"]
        LAN["📡 Red Local /24"]
        ACT["💡 Actuadores Pines D10, D11, D13"]
        SENS["🌡️ Sensores DHT11 / LM35"]
        LCD["📟 LCD 16x2 I2C (PCF8574)"]
    end

    subgraph MPU["🧠 Capa Cognitiva MPU (Debian ARM64 Linux)"]
        CORE["agente_androbot.py (Servidor HTTP :5001 + VAD Engine)"]
        AI_PIPE["Groq LPU (Whisper STT + Qwen 3.8 / Llama 4)"]
        IDS["Modo Centinela IDS (Heurística Anti-ARP/DoS/PortScan)"]
        NET_RADAR["Radar LAN /24 + Speedtest Cloudflare Edge"]
        SMART["Domótica LAN (Google Cast V2 / Roku ECP / Kasa / WoL)"]
        MEDIA["Spotify Desktop Controller (D-Bus MPRIS + X11 Colorimétrico)"]
    end

    subgraph MCU["⚡ Capa Determinista MCU (Zephyr RTOS)"]
        FSM["Máquinas de Estado Finito no bloqueantes"]
        DRV_I2C["Driver LCD HD44780 Multibus (Wire/Wire1/Wire2)"]
        BRIDGE["Arduino_RouterBridge RPC / Serial TTY (:9600)"]
    end

    MIC --> CORE --> AI_PIPE
    CAM --> AI_PIPE
    CORE --> SPK
    CORE --> HDMI
    LAN <--> IDS
    LAN <--> NET_RADAR
    LAN <--> SMART
    CORE <==>|"IPC /dev/ttyACM0"| BRIDGE
    BRIDGE --> FSM --> ACT
    FSM --> DRV_I2C --> LCD
    SENS --> FSM
```

---

## 🚀 CAPACIDADES PRINCIPALES

| Subsistema | Tecnología Clave | Ventaja de Ingeniería |
| :--- | :--- | :--- |
| **Voz Manos Libres** | VAD lineal PCM + Whisper Turbo | Detección de silencio acústico (850 ms) con respuesta fluida en < 1.2 s |
| **Visión Artificial** | `video4linux2` nativo (`ioctl` + `mmap`) | Captura MJPEG directa por hardware consumiendo **< 2% CPU** vs 68% en OpenCV |
| **Ciberseguridad IDS** | Centinela Heurístico en Kernel Netlink | Mitiga ARP Spoofing (MITM), escaneos Nmap, fuerza bruta SSH y DoS/SYN Flood |
| **Auditoría LAN** | Lectura `/proc/net/arp` + IEEE OUI | Mapeo instantáneo de dispositivos conectados y fabricantes por MAC |
| **Speedtest Real** | Multi-thread sobre Cloudflare Edge | Medición exacta de bajada/subida en Mbps y jitter sin dependencias de terceros |
| **Domótica Local** | Google Cast V2, Roku ECP, Kasa XOR, WoL | Control instantáneo de Smart TVs y enchufes en LAN **sin salir a Internet** |
| **Spotify Desktop** | Protocolo MPRIS + Segmentación X11 | Control de reproducción nativa y resolución de tracks sin depender de Web APIs |
| **Dashboard HDMI** | Vanilla JS + Canvas 60 FPS + CSS Grid | Monitor Cyberpunk táctil de bajo consumo sin sobrecargar la memoria RAM |

---

## 📂 ESTRUCTURA DEL REPOSITORIO

```text
bot/
├── agente_androbot.py            # Orquestador maestro en Python (Voz, IA, Red, Web, Hardware)
├── app.yaml                      # Descriptor de puertos y servicio local (:5001)
├── config_suite_unoq.json        # Configuración persistente (Centinela, Telegram, presets)
├── DOCUMENTACION.md              # Dossier enciclopédico de ingeniería (680+ líneas)
├── instalar_autonomo_unoq.sh     # Script automatizado de despliegue y servicio Systemd
├── requirements.txt              # Dependencias pip optimizadas para ARM64 y PC
├── .env.example                  # Plantilla limpia de variables de entorno y API Keys
├── .gitignore                    # Exclusión estricta de binarios, logs y secretos
├── LICENSE.txt                   # Licencia del proyecto
└── proyecto_autonomo/
    └── proyecto_autonomo.ino     # Firmware determinista en C++ (Zephyr RTOS)
```

---

## ⚡ GUÍA RÁPIDA DE PUESTA EN MARCHA (3 PASOS)

### 1. Clonar y Configurar Entorno
```bash
git clone https://github.com/TU_USUARIO/androbot-unoq.git
cd androbot-unoq

# Configurar credenciales en el archivo .env (protegido por .gitignore)
cp .env.example .env
nano .env  # Añadir tu GROQ_API_KEY
```

### 2. Flashear el Firmware en el Coprocesador Zephyr
```bash
arduino-cli compile --fqbn arduino:zephyr:unoq proyecto_autonomo
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:zephyr:unoq proyecto_autonomo
```

### 3. Ejecutar Instalador Autónomo y Systemd
```bash
chmod +x instalar_autonomo_unoq.sh
./instalar_autonomo_unoq.sh
```

El servicio `androbot.service` quedará activo y persistente tras reinicios.  
Abre en tu navegador o monitor HDMI: **`http://127.0.0.1:5001`**.

---

## 🛡️ CIBERSEGURIDAD Y PROTECCIÓN DE SECRETOS

Este repositorio está configurado bajo estrictas directivas de seguridad:
* Ninguna clave de API (`gsk_...`), token de Telegram ni credencial privada se almacena en el código fuente.
* Las variables de entorno son cargadas dinámicamente desde el archivo local `.env` o el entorno del sistema operativo.
* El archivo `.env` y los binarios pesados están protegidos permanentemente a través de `.gitignore`.

---

## 📄 LICENCIA Y CRÉDITOS

Desarrollado bajo licencia **MIT** / Académica para proyectos de investigación en Sistemas Ciberfísicos, Edge AI e Industria 4.0.  
Consulte [LICENSE.txt](LICENSE.txt) y [DOCUMENTACION.md](DOCUMENTACION.md) para detalles completos de ingeniería y autoría.
