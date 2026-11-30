# 🤖 ANDROBOT AI SUITE — ARDUINO UNO Q
### Autonomous Multilingual Voice Assistant, Arduino Hardware Telemetry, LAN Radar & Speedtest, Zero-Cloud Domotics & HDMI Dashboard

<div align="center">

[![Platform](https://img.shields.io/badge/Platform-Arduino%20UNO%20Q%20%7C%20Windows%20%7C%20Linux-00979D?style=for-the-badge&logo=arduino&logoColor=white)](https://www.arduino.cc/)
[![OS](https://img.shields.io/badge/OS-Debian%2012%20ARM64%20%7C%20Windows-A81D33?style=for-the-badge&logo=debian&logoColor=white)](https://www.debian.org/)
[![AI Engine](https://img.shields.io/badge/AI%20Inference-Groq%20LPU%20Cloud-F55036?style=for-the-badge)](https://groq.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE.txt)

[Interactive Web Guide](https://moyetes800-crypto.github.io/androbot-ai-suite/) • [Replication Manual](MANUAL_REPLICACION_ANDROBOT_AI_SUITE.md) • [Architecture](#-system-architecture) • [Key Features](#-core-capabilities) • [Quick Start](#-quick-start-guide)

</div>

---

## 📚 SUITE MAESTRA DE DOCUMENTACIÓN

| Tipo de Documento | Archivo | Audiencia | Contenido Principal |
| :--- | :--- | :--- | :--- |
| **🌐 Guía Web Interactiva** | [**`docs/index.html`**](docs/index.html) | Estudiantes & Taller | Guía ejecutable con descargas directas, generador `.env`, filtro OS y checklist de 6 pruebas. |
| **🧭 Manual de Replicación** | [**`MANUAL_REPLICACION_ANDROBOT_AI_SUITE.md`**](MANUAL_REPLICACION_ANDROBOT_AI_SUITE.md) | Replicadores & Guías | Paso a paso completo para clonar, configurar y validar el sistema en Arduino UNO Q o PC. |
| **🛠️ Documentación Técnica** | [**`DOCUMENTACION_TECNICA.md`**](DOCUMENTACION_TECNICA.md) | Desarrolladores & Arquitectos | Arquitectura interna, código fuente, sockets LAN, esquemas JSON, `systemd` y análisis Big-O. |
| **📋 Documentación Funcional** | [**`DOCUMENTACION_FUNCIONAL.md`**](DOCUMENTACION_FUNCIONAL.md) | Evaluadores & Clientes | Requisitos (RF/RNF), reglas de negocio, matriz de trazabilidad y Casos de Uso. |
| **📖 Manual de Usuario** | [**`MANUAL_DE_USUARIO.md`**](MANUAL_DE_USUARIO.md) | Usuarios Finales & Operadores | Puesta en marcha rápida, recorrido por el Dashboard HDMI, catálogo de comandos de voz y FAQ. |
| **🎓 Dossier Académico Integral** | [**`DOCUMENTACION.md`**](DOCUMENTACION.md) | Jurado Evaluador & Tesis | Dossier consolidado de arquitectura, benchmarking, buenas prácticas y guion de defensa. |

---

## 🌟 OVERVIEW

**Androbot AI Suite** is an **Autonomous Multilingual Voice Assistant, LAN Monitor & Local Domotics Station** engineered for the **Arduino UNO Q (Debian 12 ARM64)** as well as **Windows 10/11 and Linux PCs**:

* **🎙️ Hands-Free Multilingual Voice Engine:** Hardware-efficient 16 kHz linear PCM Voice Activity Detection (VAD), ultra-fast Groq Whisper Large v3 Turbo speech-to-text, Groq LLM reasoning (`qwen/qwen3.8-27b` / `gpt-oss` with API key failover), and cascading multi-language TTS (`edge-tts` / Google TTS / offline `System.Speech` & `espeak-ng`).
* **📊 Real-Time Arduino UNO Q Hardware Telemetry:** Continuous CPU temperature, thermal gradient ($\Delta T/\text{min}$), CPU load, clock MHz, RAM, storage (ROM/eMMC), operational health index (`OPTIMO` / `PRE-FALLA` / `CRITICO`), and a safe 15-second stress test.
* **📡 Real-Time LAN Radar, Traffic Monitor & Speedtest:** Live RX/TX throughput graphs (`/proc/net/dev` + `psutil`), local ARP device discovery with IEEE OUI vendor identification, on-demand host ping, and multi-threaded Cloudflare Edge Speedtest with animated SVG gauge.
* **🏠 Zero-Cloud Local Domotics & Spotify Control:** Direct LAN control over Smart TVs (Google Cast v2, Roku ECP, Samsung/LG), TP-Link Kasa plugs, Wake-on-LAN PCs, custom HTTP IoT webhooks, and Spotify desktop/web playback (D-Bus MPRIS + X11 / Windows multimedia).
* **🖥️ Interactive HDMI Dashboard (`:5001`):** Zero-framework Vanilla JS + HTML5 Canvas 60 FPS dark interface with real-time network charts, weather (`wttr.in`), current time, digital timers, and voice/text input.

---

## 🏛️ SYSTEM ARCHITECTURE

```mermaid
graph TB
    subgraph PERIPHERALS["🔌 Peripherals & Network"]
        MIC["🎙️ USB Microphone"]
        SPK["🔊 USB Speaker / DAC"]
        HDMI["🖥️ HDMI Display / Browser :5001"]
        LAN["📡 Local Network /24"]
    end

    subgraph CORE_APP["🧠 Cognitive Layer (agente_androbot.py — Debian ARM64 / Windows)"]
        HTTP["Multithreaded HTTP Server (:5001) + Vanilla JS UI"]
        VOICE["VAD (16kHz PCM) + Whisper STT + Groq LLM + Multilingual TTS"]
        TELEM["Arduino UNO Q Telemetry (CPU Temp, Load, MHz, RAM, ROM & 15s Stress Test)"]
        NET_RADAR["Traffic Monitor + LAN /24 Radar + Cloudflare Speedtest"]
        SMART["Zero-Cloud LAN Domotics (Google Cast v2 / Roku / Samsung / LG / Kasa / WoL)"]
        MEDIA["Spotify Controller (D-Bus MPRIS + X11 / Windows) + Weather + Timers"]
    end

    MIC --> VOICE --> SPK
    VOICE <--> HTTP
    TELEM --> HTTP
    LAN <--> NET_RADAR --> HTTP
    LAN <--> SMART --> HTTP
    MEDIA --> HTTP
    HTTP --> HDMI
```

---

## 🚀 CORE CAPABILITIES

| Subsystem | Core Technology | Engineering Advantage |
| :--- | :--- | :--- |
| **🎙️ Hands-Free Voice** | Linear PCM VAD + Whisper Large v3 Turbo + Multilingual TTS | Automatic silence detection with cascading neural/offline synthesis |
| **📊 Arduino Telemetry** | `/sys/class/thermal`, `/proc/stat`, `/proc/meminfo`, `shutil` (`psutil` fallback) | Live SoC temp, CPU %, MHz, RAM, ROM/eMMC, health index & 15 s stress test |
| **📊 Traffic Monitor** | `/proc/net/dev` + `psutil` + HTML5 Canvas | Live RX/TX Mbps, peak rates, packet rate, and active TCP connections |
| **📡 LAN Radar** | `/proc/net/arp` + IEEE OUI vendor lookup | Instant local device mapping and on-demand latency ping |
| **🚀 Multi-Thread Speedtest** | Direct Cloudflare Edge CDN sockets (`stdlib`) | Live download/upload Mbps & jitter gauge without external CLI tools |
| **🏠 Zero-Cloud Domotics** | Google Cast v2, Roku ECP, Samsung/LG, Kasa XOR, WoL, Webhooks | Direct local network control without external cloud dependencies |
| **🎵 Spotify Desktop** | D-Bus MPRIS + X11 color fallback / Windows Win32 | Deterministic `spotify:track:<ID>` playback without Spotify Web API tokens |
| **🖥️ HDMI Dashboard** | Vanilla JS + HTML5 Canvas (60 FPS) + CSS Grid | Ultra-lightweight touch dashboard with zero frontend framework overhead |

---

## 📂 REPOSITORY STRUCTURE

```text
androbot-ai-suite/
├── agente_androbot.py                     # Master Python orchestrator + embedded HDMI Dashboard (:5001)
├── app.yaml                               # Local application descriptor and port manifest (:5001)
├── config_suite_unoq.json                 # Persistent configuration (custom Smart Home webhooks)
├── instalar_autonomo_unoq.sh              # Automated Linux ARM64 dependency & systemd daemon installer
├── requirements.txt                       # Tailored Python dependencies for ARM64 Linux and Windows
├── .env.example                           # Clean template for Groq API keys and HTTP port
├── .gitignore                             # Strict exclusion rules for credentials, virtualenvs, and logs
├── LICENSE.txt                            # MIT Open Source License
├── README.md                              # Project overview and quick start
├── MANUAL_REPLICACION_ANDROBOT_AI_SUITE.md# Step-by-step replication guide (Markdown)
├── DOCUMENTACION_TECNICA.md               # Technical architecture & engineering reference
├── DOCUMENTACION_FUNCIONAL.md             # Functional requirements & use cases
├── MANUAL_DE_USUARIO.md                   # End-user operations guide & voice command catalog
├── DOCUMENTACION.md                       # Consolidated academic dossier
└── docs/
    └── index.html                         # Interactive step-by-step web guide (GitHub Pages)
```

---

## ⚡ QUICK START GUIDE

### 1. Clone & Setup Environment

```bash
git clone https://github.com/moyetes800-crypto/androbot-ai-suite.git
cd androbot-ai-suite

cp .env.example .env
nano .env  # Add your GROQ_API_KEY from https://console.groq.com/keys
```

### 2. Install Python Dependencies

```bash
# Linux / Arduino UNO Q
sudo apt-get update -y
sudo apt-get install -y python3-pip python3-numpy \
  portaudio19-dev alsa-utils pulseaudio-utils dbus libx11-6 libxtst6 mpv espeak-ng playerctl

pip3 install --disable-pip-version-check -r requirements.txt --break-system-packages || \
pip3 install --disable-pip-version-check -r requirements.txt
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --disable-pip-version-check -r requirements.txt
```

### 3. Launch the Autonomous Suite

Interactive mode:
```bash
python3 agente_androbot.py
# Or keyboard + web mode (great for noisy rooms):
python3 agente_androbot.py --teclado
```

Or deploy as a persistent **Systemd service** on Arduino UNO Q (run **without** `sudo` in front so audio/X11 user variables map correctly):
```bash
sed -i 's/\r$//' instalar_autonomo_unoq.sh
chmod +x instalar_autonomo_unoq.sh
./instalar_autonomo_unoq.sh
```

Access the Cyberpunk Touch Dashboard locally or on your HDMI display:
👉 **`http://127.0.0.1:5001`**

---

## 🔒 CREDENTIALS & REPOSITORY HYGIENE

* **No Hardcoded Credentials:** API keys (`gsk_...`) are loaded exclusively from `.env` or environment variables.
* **Clean `.gitignore`:** Secrets, logs, virtual environments, and local binaries remain excluded from source control.

---

## 📄 LICENSE

Distributed under the **MIT License**. See [LICENSE.txt](LICENSE.txt) for complete details.
