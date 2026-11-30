# 🤖 ANDROBOT AI SUITE — DOSSIER DE INGENIERÍA Y ARQUITECTURA
## Asistente Autónomo Multilingüe, Telemetría Arduino UNO Q, Monitor de Red LAN, Speedtest, Domótica Local y Dashboard HDMI

---

**Proyecto:** Androbot AI Autonomous Suite  
**Plataforma Principal:** Arduino UNO Q (Debian GNU/Linux 12 ARM64) / PC Windows y Linux  
**Clasificación Tecnológica:** Sistema Autónomo Local / Industria 4.0  
**Puertos de Red:** HTTP `:5001` (Dashboard HDMI), TLS `:8009` (CastV2), TCP `:9999` (Kasa), HTTP `:8060` (Roku), UDP `:9` (WoL), UDP `:5353` (mDNS), UDP `:1900` (SSDP)

---

## 📑 TABLA DE CONTENIDO

1. [RESUMEN EJECUTIVO Y JUSTIFICACIÓN](#1-resumen-ejecutivo-y-justificación)
2. [ARQUITECTURA DEL SISTEMA](#2-arquitectura-del-sistema)
3. [COMPARATIVA CON EL ESTADO DEL ARTE](#3-comparativa-con-el-estado-del-arte)
4. [SUBSISTEMAS Y MODELADO DE INGENIERÍA](#4-subsistemas-y-modelado-de-ingeniería)
   - 4.1 Monitor de Tráfico, Radar LAN y Speedtest Real en Mbps
   - 4.2 Domótica Universal en Red Local (Smart Home sin Nube)
   - 4.3 Subsistema Multimedia: Spotify Desktop Inteligente
   - 4.4 Pipeline de Voz Manos Libres Multilingüe
   - 4.5 Buenas Prácticas de Operación y Protección de Credenciales
5. [ARQUITECTURA DEL DASHBOARD "PANTALLA GRANDE" (`:5001`)](#5-arquitectura-del-dashboard-pantalla-grande-5001)
6. [ANÁLISIS DE RENDIMIENTO Y COMPLEJIDAD (BIG-O)](#6-análisis-de-rendimiento-y-complejidad-big-o)
7. [CATÁLOGO DE COMANDOS DE VOZ](#7-catálogo-de-comandos-de-voz)
8. [GUÍA DE DESPLIEGUE Y SERVICIO SYSTEMD](#8-guía-de-despliegue-y-servicio-systemd)
9. [MATRIZ DE TROUBLESHOOTING](#9-matriz-de-troubleshooting)
10. [GUION DE DEMOSTRACIÓN EN VIVO (5 MINUTOS)](#10-guion-de-demostración-en-vivo-5-minutos)
11. [PREGUNTAS FRECUENTES DEL JURADO Y GLOSARIO](#11-preguntas-frecuentes-del-jurado-y-glosario)

---

## 1. RESUMEN EJECUTIVO Y JUSTIFICACIÓN

Los asistentes virtuales comerciales (Amazon Alexa, Google Home) dependen completamente de servicios cerrados en la nube y carecen de control directo sobre dispositivos LAN heterogéneos o monitoreo de tráfico local.

**Androbot AI Suite** resuelve estas carencias integrando en un orquestador Python autónomo (`agente_androbot.py`) sobre **Arduino UNO Q (Debian ARM64)** o **PC Windows/Linux**:
* **Asistente de Voz Manos Libres Multilingüe:** VAD PCM 16 kHz, Groq Whisper Large v3 Turbo, Groq LLM (`qwen/qwen3.8-27b` / `gpt-oss`) y síntesis multilingüe en cascada (`edge-tts` / Google TTS / offline `System.Speech` & `espeak-ng`).
* **Telemetría de Hardware del Arduino UNO Q:** Lectura en tiempo real de temperatura del SoC/CPU, gradiente térmico $\Delta T/\text{min}$, carga CPU, frecuencia MHz, memoria RAM, almacenamiento ROM/eMMC, estado de salud operativa y prueba de estrés segura de 15 s.
* **Monitor de Tráfico, Radar LAN y Speedtest Real:** Lectura continua de contadores RX/TX (`/proc/net/dev` + `psutil`), identificación de fabricantes en red local (IEEE OUI), ping bajo demanda y medición real en Mbps contra Cloudflare Edge.
* **Domótica LAN sin Nube + Spotify + Dashboard HDMI (`:5001`):** Control directo de Smart TVs, enchufes Kasa, Wake-on-LAN, Webhooks IoT, Spotify, clima, hora y temporizadores en una interfaz web ligera sin frameworks.

---

## 2. ARQUITECTURA DEL SISTEMA

```mermaid
graph TB
    subgraph CAPA_PERIFERICOS["🔌 PERIFÉRICOS Y RED"]
        MIC_USB["🎙️ Micrófono USB / Integrado"]
        SPK_USB["🔊 Bocina USB / DAC"]
        HDMI_SCR["🖥️ Monitor HDMI (:5001)"]
        LAN_NET["📡 Red Local Wi-Fi / Ethernet (/24)"]
    end

    subgraph CORE_LAYER["🧠 CAPA COGNITIVA Y DE RED (agente_androbot.py)"]
        SRV_HTTP["Servidor HTTP Multihilo (:5001)"]
        VAD_ENGINE["Motor VAD (16kHz PCM)"]
        AUDIO_TTS["Síntesis Multilingüe (SAPI/Edge-TTS/Google/espeak-ng)"]
        STATE_MGR["Gestor Global de Estado (ESTADO_PANTALLA)"]
        NET_AUDITOR["Monitor de Tráfico & Radar LAN /24"]
        SPEEDTEST_MOD["Speedtest Real Mbps (Cloudflare Edge)"]
        SMART_HOME["Smart Home LAN (CastV2 / Roku / Samsung / LG / Kasa / WoL)"]
        SPOTIFY_CTRL["Controlador Spotify (MPRIS + X11 / Win32)"]
        GROQ_CLIENT["Pool API Keys Groq (Whisper STT + Qwen 3.8 / GPT-OSS)"]
    end

    MIC_USB --> VAD_ENGINE --> GROQ_CLIENT --> AUDIO_TTS --> SPK_USB
    LAN_NET <--> NET_AUDITOR --> STATE_MGR
    LAN_NET <--> SMART_HOME --> STATE_MGR
    SPEEDTEST_MOD <--> LAN_NET
    SPOTIFY_CTRL --> STATE_MGR
    STATE_MGR --> SRV_HTTP --> HDMI_SCR
```

---

## 3. COMPARATIVA CON EL ESTADO DEL ARTE

| Criterio | Amazon Echo / Google Nest | Home Assistant (RPi 4) | Androbot AI Suite (UNO Q / PC) |
| :--- | :---: | :---: | :---: |
| **Dependencia de Nube para LAN** | Total | Media (plugins) | **Cero (Radar LAN, Domótica y Dashboard 100% locales)** |
| **Monitor de Red y Speedtest** | Ninguno | Requiere add-ons externos | **Integrado en vivo (Tráfico RX/TX, OUI y Cloudflare Mbps)** |
| **Domótica Multi-Protocolo** | Nube del fabricante | Integraciones pesadas | **Sockets puros stdlib (CastV2, Roku, Kasa, WoL)** |
| **Despliegue y Portabilidad** | Hardware cerrado | Imagen OS completa | **Orquestador Python único + servicio `systemd`** |
| **Voz Multilingüe Dinámica** | Idioma fijo | Configuración manual | **Segmentación automática español + japonés/inglés/coreano/ruso** |

---

## 4. SUBSISTEMAS Y MODELADO DE INGENIERÍA

### 4.1 Monitor de Tráfico, Radar LAN y Speedtest Real en Mbps

* **Monitor de Tráfico y Radar LAN:** Lee `/proc/net/dev`, `/proc/net/arp` y `/proc/net/tcp` (con respaldo `psutil`), grafica tráfico RX/TX en Canvas, clasifica fabricantes mediante tabla OUI y ejecuta ping individual por host.
* **Speedtest Cloudflare Edge:** Mide ping/jitter contra `speed.cloudflare.com/__down?bytes=0`, ejecuta 3 hilos de descarga (`4.2 s`) y 2 hilos de subida (`3.0 s`) en memoria constante:
  $$\text{Mbps} = \frac{\Delta \text{Bytes} \times 8}{\Delta t \times 10^6}$$

### 4.2 Domótica Universal en Red Local (Smart Home sin Nube)

* **Google Cast v2 (TLS `:8009`):** Serialización Protobuf manual; lanzamiento directo de YouTube (`233637DE`).
* **Roku ECP (HTTP `:8060`):** `POST /keypress/Power`, `VolumeMute`, `/launch/837`.
* **Samsung / LG TV:** Control local de estado/YouTube y encendido Wake-on-LAN.
* **TP-Link Kasa (TCP `:9999`):** Cifrado JSON XOR Autokey con semilla `0xAB`.
* **Wake-on-LAN (UDP `:9`):** Datagrama Magic Packet de 102 bytes (`6×0xFF + 16×MAC`).

### 4.3 Subsistema Multimedia: Spotify Desktop Inteligente

* Resuelve consultas por voz a pistas exactas (`spotify:track:<ID>`) mediante iTunes + Odesli API.
* En Linux utiliza D-Bus MPRIS (`playerctl`) con respaldo colorimétrico X11 (`libX11`/`libXtst`) que detecta el botón verde neón `#1ED760`; en Windows emplea teclas multimedia Win32.

### 4.4 Pipeline de Voz Manos Libres Multilingüe

* Captura PCM 16 kHz (`sounddevice` + `numpy`), calibración adaptativa de ruido, anti-eco (`hablando_actualmente`), transcripción con `whisper-large-v3-turbo`, inferencia con `qwen/qwen3.8-27b` (failover a `gpt-oss-120b`/`20b`) y síntesis multilingüe en cascada (`SAPI` → `edge-tts` → Google TTS → `espeak-ng`).

### 4.5 Buenas Prácticas de Operación y Protección de Credenciales

* **Secretos aislados:** Todas las claves `GROQ_API_KEY` se cargan desde `.env`, excluido permanentemente en `.gitignore`.
* **Instancia única:** Bloqueo exclusivo `fcntl.flock` en `/tmp/androbot_unoq_single.lock` para evitar conflictos de puerto o micrófono.
* **Menor privilegio:** El servicio `systemd` corre bajo usuario estándar no privilegiado (nunca como `root`), preservando sesiones PulseAudio y X11.

---

## 5. ARQUITECTURA DEL DASHBOARD "PANTALLA GRANDE" (`:5001`)

* Servido por `_ServidorHTTPReutilizable` (`ThreadingHTTPServer`) sin frameworks JS externos.
* Polling asíncrono de `GET /api/status` cada segundo con recarga automática por `boot_id`.
* Incluye vista principal de voz/clima/hora/temporizador/Spotify, modal de **Monitor de Red, Radar LAN y Speedtest (Canvas + SVG)** y modal de **Centro de Control Smart Home LAN**.

---

## 6. ANÁLISIS DE RENDIMIENTO Y COMPLEJIDAD (BIG-O)

| Módulo | Mecanismo | Temporal | Espacial | Latencia Típica |
| :--- | :--- | :---: | :---: | :---: |
| **VAD de Voz** | Energía RMS por bloque | $\mathcal{O}(N)$ | $\mathcal{O}(1)$ | $< 8\text{ ms}$ |
| **Whisper STT** | Groq LPU | $\mathcal{O}(L \cdot D)$ | $\mathcal{O}(L)$ | $180–260\text{ ms}$ |
| **LLM Groq** | Qwen 3.8 / GPT-OSS | $\mathcal{O}(T)$ | $\mathcal{O}(T)$ | $95–180\text{ ms}$ |
| **Radar LAN** | Lectura `/proc/net/arp` | $\mathcal{O}(M)$ | $\mathcal{O}(M)$ | $< 12\text{ ms}$ |
| **Speedtest** | Sockets multihilo | $\mathcal{O}(\text{Bytes})$ | $\mathcal{O}(1)$ | $4.2\text{ s}$ / $3.0\text{ s}$ |

---

## 7. CATÁLOGO DE COMANDOS DE VOZ

* **Telemetría y Utilidades:** *"Diagnóstico del sistema"*, *"Parámetros del Arduino"*, *"Inicia prueba de estrés"*, *"Detener prueba"*, *"¿Qué hora es?"*, *"¿Cómo está el clima hoy?"*, *"Pon un temporizador de 1 minuto"*.
* **Red LAN y Speedtest:** *"¿Quién está en mi red?"*, *"Estado de la red"*, *"Haz una prueba de velocidad"*, *"Volver a Androbot"*.
* **Domótica y Spotify:** *"Smart home"*, *"Prende la tele"*, *"Abre YouTube en la tele"*, *"Reproduce Lamento Boliviano"*, *"Pausa la música"*, *"Siguiente canción"*, *"Sube el volumen"*.
* **IA e Idiomas:** *"¿Cómo se dice buenos días en japonés?"*, *"Traduce al inglés..."*, cualquier pregunta general.

---

## 8. GUÍA DE DESPLIEGUE Y SERVICIO SYSTEMD

```bash
git clone https://github.com/moyetes800-crypto/androbot-ai-suite.git bot
cd bot
cp .env.example .env
nano .env   # Configurar GROQ_API_KEY

# En Arduino UNO Q / Linux (ejecutar SIN sudo al inicio):
sed -i 's/\r$//' instalar_autonomo_unoq.sh
chmod +x instalar_autonomo_unoq.sh
./instalar_autonomo_unoq.sh
sudo systemctl restart androbot.service
```

---

## 9. MATRIZ DE TROUBLESHOOTING

| Síntoma | Causa Raíz | Solución |
| :--- | :--- | :--- |
| **Sin micrófono USB en Linux** | Dispositivo ALSA default incorrecto | `configurar_dispositivos_audio_usb()` lo reasigna; reiniciar servicio tras conectar USB. |
| **Voz muda en `systemd`** | Script instalado con `sudo` (`User=root`) | Re-ejecutar `./instalar_autonomo_unoq.sh` como usuario normal. |
| **Error `401`/`429` de Groq** | Clave ausente o cuota alcanzada | Validar `.env` y añadir `GROQ_API_KEY_2` para failover. |
| **Instancia duplicada** | Lock `/tmp/androbot_unoq_single.lock` activo | Detener servicio con `sudo systemctl stop androbot.service` antes de pruebas manuales. |

---

## 10. GUION DE DEMOSTRACIÓN EN VIVO (5 MINUTOS)

1. **0:00 – 1:15 • Autonomía y Voz Multilingüe:** Mostrar el Dashboard `:5001` y pedir *"Oye Androbot, ¿cómo se dice bienvenidos en japonés?"*.
2. **1:15 – 2:30 • Monitor de Tráfico, Radar LAN y Speedtest:** Decir *"¿Quién está en mi red?"* para listar dispositivos OUI y luego *"Haz una prueba de velocidad"* para mostrar el velocímetro en Mbps.
3. **2:30 – 3:45 • Domótica Local sin Nube:** Abrir **Smart Home LAN**, escanear equipos de la red y controlar una Smart TV o lanzar YouTube en pantalla.
4. **3:45 – 5:00 • Spotify, Clima y Temporizador:** Pedir *"¿Cómo está el clima hoy?"*, iniciar un temporizador corto y cerrar con *"Reproduce Lamento Boliviano en Spotify"*.

---

## 11. PREGUNTAS FRECUENTES DEL JURADO Y GLOSARIO

* **¿Qué pasa si se cae el Internet?** El Dashboard `:5001`, el Monitor de Tráfico, el Radar LAN, la domótica LAN (CastV2, Roku, Kasa, WoL), la hora, los temporizadores y la voz offline (`espeak-ng`) siguen operando de forma local; solo el LLM, Whisper, clima y Speedtest esperan reconexión.
* **¿Por qué no usa librerías externas para la domótica?** Implementar mDNS/SSDP, Google Cast v2 Protobuf, Roku ECP, Kasa XOR y Wake-on-LAN con la biblioteca estándar (`socket`, `ssl`, `struct`) reduce dependencias, acelera el arranque y evita conflictos de versiones en Debian ARM64 y Windows.
* **Glosario clave:** *VAD* (Voice Activity Detection), *MPRIS* (D-Bus Media Player), *OUI* (prefijo MAC de fabricante), *Magic Packet* (Wake-on-LAN UDP `:9`), *ECP* (External Control Protocol de Roku).
