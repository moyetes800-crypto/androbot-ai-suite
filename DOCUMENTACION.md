# 🤖 ANDROBOT AI SUITE — DOSSIER DE INGENIERÍA Y ARQUITECTURA
## Ecosistema Autónomo Edge AI, Voz Multilingüe, Ciberseguridad Activa (IDS), Domótica LAN sin Nube y Dashboard HDMI

---

**Proyecto:** Androbot AI Autonomous Suite  
**Plataforma Principal:** Arduino UNO Q (Debian GNU/Linux 12 ARM64) / PC Windows y Linux  
**Clasificación Tecnológica:** Sistema Autónomo Edge AI / Industria 4.0  
**Puertos de Red:** HTTP `:5001` (Dashboard HDMI), TLS `:8009` (CastV2), TCP `:9999` (Kasa), HTTP `:8060` (Roku), UDP `:9` (WoL), UDP `:5353` (mDNS), UDP `:1900` (SSDP)

---

## 📑 TABLA DE CONTENIDO

1. [RESUMEN EJECUTIVO Y JUSTIFICACIÓN](#1-resumen-ejecutivo-y-justificación)
2. [ARQUITECTURA DEL SISTEMA](#2-arquitectura-del-sistema)
3. [COMPARATIVA CON EL ESTADO DEL ARTE](#3-comparativa-con-el-estado-del-arte)
4. [SUBSISTEMAS Y MODELADO DE INGENIERÍA](#4-subsistemas-y-modelado-de-ingeniería)
   - 4.1 Telemetría Predictiva Edge AI y Salud Térmica
   - 4.2 Radar LAN, Auditoría de Sockets y Speedtest Real en Mbps
   - 4.3 Modo Centinela (IDS) y Matriz STRIDE
   - 4.4 Domótica Universal en Red Local (Smart Home sin Nube)
   - 4.5 Subsistema Multimedia: Spotify Desktop Inteligente
   - 4.6 Pipeline de Voz Manos Libres Multilingüe
5. [ARQUITECTURA DEL DASHBOARD "PANTALLA GRANDE" (`:5001`)](#5-arquitectura-del-dashboard-pantalla-grande-5001)
6. [ANÁLISIS DE RENDIMIENTO Y COMPLEJIDAD (BIG-O)](#6-análisis-de-rendimiento-y-complejidad-big-o)
7. [CATÁLOGO DE COMANDOS DE VOZ](#7-catálogo-de-comandos-de-voz)
8. [GUÍA DE DESPLIEGUE Y SERVICIO SYSTEMD](#8-guía-de-despliegue-y-servicio-systemd)
9. [MATRIZ DE TROUBLESHOOTING](#9-matriz-de-troubleshooting)
10. [GUION DE DEMOSTRACIÓN EN VIVO (5 MINUTOS)](#10-guion-de-demostración-en-vivo-5-minutos)
11. [PREGUNTAS FRECUENTES DEL JURADO Y GLOSARIO](#11-preguntas-frecuentes-del-jurado-y-glosario)

---

## 1. RESUMEN EJECUTIVO Y JUSTIFICACIÓN

Los asistentes virtuales comerciales (Amazon Alexa, Google Home) dependen completamente de servicios en la nube y carecen de monitoreo de seguridad sobre la red local en la que operan.

**Androbot AI Suite** resuelve estas carencias integrando en un orquestador Python autónomo (`agente_androbot.py`) sobre **Arduino UNO Q (Debian ARM64)** o **PC Windows/Linux**:
* **Asistente de Voz Manos Libres Multilingüe:** VAD PCM 16 kHz, Groq Whisper Large v3 Turbo, Groq LLM (`qwen/qwen3.8-27b` / `gpt-oss`) y síntesis multilingüe en cascada (`SAPI` / `edge-tts` / Google TTS / `espeak-ng`).
* **Mantenimiento Predictivo Edge AI:** Monitoreo térmico y de recursos del nodo con cálculo de gradiente $\Delta T/\text{min}$, índice de salud operativa y prueba de estrés segura de 15 s.
* **Ciberseguridad Activa (Modo Centinela IDS) + Radar LAN + Speedtest:** Auditoría pasiva de sockets TCP/SNMP/SSH del kernel Linux, identificación de fabricantes (OUI) y medición real en Mbps contra Cloudflare Edge.
* **Domótica LAN sin Nube + Spotify + Dashboard HDMI (`:5001`):** Control directo de Smart TVs, enchufes Kasa, Wake-on-LAN, Webhooks IoT, Spotify, clima y temporizadores en una interfaz web ligera sin frameworks.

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
        NET_AUDITOR["Auditor de Tráfico & Radar LAN /24"]
        CENTINELA_IDS["Centinela IDS (Anti-PortScan / BruteForce / DoS)"]
        SPEEDTEST_MOD["Speedtest Real Mbps (Cloudflare Edge)"]
        EDGE_PREDICT["Telemetría Predictiva & Estrés 15s"]
        SMART_HOME["Smart Home LAN (CastV2 / Roku / Samsung / LG / Kasa / WoL)"]
        SPOTIFY_CTRL["Controlador Spotify (MPRIS + X11 / Win32)"]
        GROQ_CLIENT["Pool API Keys Groq (Whisper STT + Qwen 3.8 / GPT-OSS)"]
    end

    MIC_USB --> VAD_ENGINE --> GROQ_CLIENT --> AUDIO_TTS --> SPK_USB
    LAN_NET <--> NET_AUDITOR --> STATE_MGR
    LAN_NET <--> CENTINELA_IDS --> STATE_MGR
    LAN_NET <--> SMART_HOME --> STATE_MGR
    SPEEDTEST_MOD <--> LAN_NET
    EDGE_PREDICT --> STATE_MGR
    SPOTIFY_CTRL --> STATE_MGR
    STATE_MGR --> SRV_HTTP --> HDMI_SCR
```

---

## 3. COMPARATIVA CON EL ESTADO DEL ARTE

| Criterio | Amazon Echo / Google Nest | Home Assistant (RPi 4) | Androbot AI Suite (UNO Q / PC) |
| :--- | :---: | :---: | :---: |
| **Dependencia de Nube para LAN** | Total | Media (plugins) | **Cero (IDS, Radar, Domótica y Dashboard 100% locales)** |
| **Ciberseguridad Activa (IDS)** | Ninguna | Requiere add-ons externos | **Integrado en el kernel (`/proc/net/tcp`, `snmp`, `auth.log`)** |
| **Domótica Multi-Protocolo** | Nube del fabricante | Integraciones pesadas | **Sockets puros stdlib (CastV2, Roku, Kasa, WoL)** |
| **Despliegue y Portabilidad** | Hardware cerrado | Imagen OS completa | **Orquestador Python único + servicio `systemd`** |
| **Voz Multilingüe Dinámica** | Idioma fijo | Configuración manual | **Segmentación automática español + japonés/inglés/coreano/ruso** |

---

## 4. SUBSISTEMAS Y MODELADO DE INGENIERÍA

### 4.1 Telemetría Predictiva Edge AI y Salud Térmica

El índice de salud operativa $S \in [10, 100]$ se calcula a partir de la temperatura interna del procesador $T$, su gradiente térmico $\Delta T/\text{min}$, la carga de CPU $U$ y la presión de memoria RAM $M$:

$$S = \text{clamp}_{[10, 100]}\!\left(100 - (R_T + R_\Delta + R_C + R_M)\right)$$

* Clasifica en **`OPTIMO`**, **`PRE-FALLA`** ($T \ge 62\,^\circ\text{C}$ o $S < 75\%$) y **`CRITICO`** ($T \ge 74\,^\circ\text{C}$).
* Incluye `iniciar_prueba_estres_edge_ai(15)` para simular carga sostenida durante máximo 15 segundos y validar la transición preventiva en vivo.

### 4.2 Radar LAN, Auditoría de Sockets y Speedtest Real en Mbps

* **Radar LAN:** Lee `/proc/net/arp`, `/proc/net/dev` y `/proc/net/tcp` (respaldo `psutil`), traduce direcciones IP/puerto y clasifica fabricantes mediante tabla OUI.
* **Speedtest Cloudflare Edge:** Mide ping/jitter contra `speed.cloudflare.com/__down?bytes=0`, ejecuta 3 hilos de descarga (`4.2 s`) y 2 hilos de subida (`3.0 s`) en memoria constante:
  $$\text{Mbps} = \frac{\Delta \text{Bytes} \times 8}{\Delta t \times 10^6}$$

### 4.3 Modo Centinela (IDS) y Matriz STRIDE

```mermaid
flowchart TD
    EVT["Actividad / Sockets Kernel"] --> CHK{"¿Centinela Activo?"}
    CHK -- No --> IGN["Solo registrar en Radar"]
    CHK -- Sí --> W{"¿IP en Watchlist -> :22/:23/:3389?"}
    W -- Sí --> AL["🚨 Sirena Bitonal + Barra Roja + Voz"]
    W -- No --> PS{"¿Escaneo >=5 puertos / >=150 OutRsts?"}
    PS -- Sí --> AL
    PS -- No --> BF{"¿Fuerza Bruta SSH o SYN Flood?"}
    BF -- Sí --> AL
    BF -- No --> IGN
```

| Categoría STRIDE | Amenaza | Mitigación Implementada |
| :--- | :--- | :--- |
| **Spoofing** | Acceso no autorizado desde IPs vigiladas | Watchlist persistente y auditoría continua de puertos críticos. |
| **Tampering** | Instancias duplicadas del servicio | Bloqueo exclusivo `fcntl.flock` en `/tmp/androbot_unoq_single.lock`. |
| **Repudiation** | Pérdida de rastro de incidentes | Bitácora de red en Dashboard y registro cronológico en `journalctl`. |
| **Information Disclosure** | Fuga de claves de API | Credenciales cargadas únicamente desde `.env` excluido en `.gitignore`. |
| **Denial of Service** | SYN Flood o sobrecarga térmica | Detección `SYN_RECV`, timeouts de socket y límite de 15 s en prueba de estrés. |
| **Elevation of Privilege** | Ejecución innecesaria como `root` | Servicio `systemd` ejecutado bajo usuario estándar no privilegiado. |

### 4.4 Domótica Universal en Red Local (Smart Home sin Nube)

* **Google Cast v2 (TLS `:8009`):** Serialización Protobuf manual; lanzamiento directo de YouTube (`233637DE`).
* **Roku ECP (HTTP `:8060`):** `POST /keypress/Power`, `VolumeMute`, `/launch/837`.
* **Samsung / LG TV:** Control local de estado/YouTube y encendido Wake-on-LAN.
* **TP-Link Kasa (TCP `:9999`):** Cifrado JSON XOR Autokey con semilla `0xAB`.
* **Wake-on-LAN (UDP `:9`):** Datagrama Magic Packet de 102 bytes (`6×0xFF + 16×MAC`).

### 4.5 Subsistema Multimedia: Spotify Desktop Inteligente

* Resuelve consultas por voz a pistas exactas (`spotify:track:<ID>`) mediante iTunes + Odesli API.
* En Linux utiliza D-Bus MPRIS (`playerctl`) con respaldo colorimétrico X11 (`libX11`/`libXtst`) que detecta el botón verde neón `#1ED760`; en Windows emplea teclas multimedia y `PIL.ImageGrab`.

### 4.6 Pipeline de Voz Manos Libres Multilingüe

* Captura PCM 16 kHz (`sounddevice` + `numpy`), calibración adaptativa de ruido, anti-eco (`hablando_actualmente`), transcripción con `whisper-large-v3-turbo`, inferencia con `qwen/qwen3.8-27b` (failover a `gpt-oss-120b`/`20b`) y síntesis multilingüe en cascada (`SAPI` → `edge-tts` → Google TTS → `espeak-ng`).

---

## 5. ARQUITECTURA DEL DASHBOARD "PANTALLA GRANDE" (`:5001`)

* Servido por `_ServidorHTTPReutilizable` (`ThreadingHTTPServer`) sin frameworks JS externos.
* Polling asíncrono de `GET /api/status` cada segundo con recarga automática por `boot_id`.
* Incluye panel Edge AI, modal de Tráfico/Radar/Speedtest (Canvas + SVG) y modal unificado de **Centinela & Smart Home LAN**.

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

* **Edge AI y Utilidades:** *"Diagnóstico del sistema"*, *"Inicia prueba de estrés"*, *"Detener prueba"*, *"¿Qué hora es?"*, *"¿Cómo está el clima hoy?"*, *"Pon un temporizador de 1 minuto"*.
* **Red y Centinela:** *"¿Quién está en mi red?"*, *"Haz una prueba de velocidad"*, *"Activar modo centinela"*, *"Simular intruso"*, *"Silenciar alarma"*.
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

1. **0:00 – 1:00 • Autonomía y Voz Multilingüe:** Mostrar el Dashboard `:5001` y pedir *"Oye Androbot, ¿cómo se dice bienvenidos en japonés?"*.
2. **1:00 – 2:15 • Mantenimiento Predictivo Edge AI:** Decir *"Diagnóstico del sistema"* y *"Inicia prueba de estrés"* para mostrar el gradiente térmico y la clasificación en tiempo real.
3. **2:15 – 3:45 • Radar LAN, Speedtest y Centinela IDS:** Ejecutar *"Haz una prueba de velocidad"*, revisar equipos descubiertos y probar *"Simular intruso"* → *"Silenciar alarma"*.
4. **3:45 – 5:00 • Domótica Local y Spotify:** Abrir **Centinela & Smart Home**, lanzar YouTube en una Smart TV o escanear equipos LAN, y cerrar con *"Reproduce Lamento Boliviano en Spotify"*.

---

## 11. PREGUNTAS FRECUENTES DEL JURADO Y GLOSARIO

* **¿Qué pasa si se cae el Internet?** El Dashboard `:5001`, la telemetría Edge AI, el Radar LAN, el Centinela IDS, la domótica LAN (CastV2, Roku, Kasa, WoL), temporizadores y la voz offline (`espeak-ng`) siguen operando de forma local; solo el LLM y Whisper esperan reconexión.
* **¿Cómo evita falsos positivos el Modo Centinela?** Inspecciona pasivamente sockets y contadores del kernel aplicando umbrales estadísticos reales y cooldown de 180 s, ignorando conexiones Wi-Fi cotidianas.
* **Glosario clave:** *Edge Computing*, *VAD* (Voice Activity Detection), *MPRIS* (D-Bus Media Player), *OUI* (prefijo MAC de fabricante), *Magic Packet* (Wake-on-LAN UDP `:9`), *IDS* (Intrusion Detection System).
