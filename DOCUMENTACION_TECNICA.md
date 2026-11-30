# 🛠️ DOCUMENTACIÓN TÉCNICA DE INGENIERÍA — ANDROBOT AI SUITE
## Arquitectura Interna, Código Fuente, Protocolos LAN, Esquemas JSON y Despliegue Systemd

---

**Proyecto:** Androbot AI Autonomous Suite  
**Plataforma de Cómputo:** Arduino UNO Q (Debian GNU/Linux 12 ARM64) o PC Windows / Linux  
**Lenguaje Principal:** Python 3.11+ (Orquestador Cognitivo, Motor de Red y Servidor HTTP embebido)  
**Puertos de Red:** HTTP `:5001` (Dashboard HDMI), TLS `:8009` (CastV2), TCP `:9999` (Kasa), HTTP `:8060` (Roku), UDP `:9` (WoL), UDP `:5353` (mDNS), UDP `:1900` (SSDP)

---

## 📑 ÍNDICE TÉCNICO

1. [Arquitectura del Sistema](#1-arquitectura-del-sistema)
2. [Requisitos de Hardware y Alimentación](#2-requisitos-de-hardware-y-alimentación)
3. [Análisis del Código Fuente (`agente_androbot.py`)](#3-análisis-del-código-fuente-agente_androbotpy)
4. [Diseño de Datos, Esquemas JSON y Persistencia](#4-diseño-de-datos-esquemas-json-y-persistencia)
5. [Despliegue Autónomo con Systemd](#5-despliegue-autónomo-con-systemd)
6. [Análisis de Rendimiento y Complejidad Algorítmica (Big-O)](#6-análisis-de-rendimiento-y-complejidad-algorítmica-big-o)

---

## 1. ARQUITECTURA DEL SISTEMA

Androbot AI Suite consolida todos sus servicios en un orquestador multihilo portable (`agente_androbot.py`, 7,024 líneas) con 5 hilos de fondo dedicados y un servidor HTTP embebido:

```mermaid
graph TB
    subgraph PERIFERICOS["🔌 PERIFÉRICOS & RED"]
        MIC["🎙️ Micrófono USB / Integrado (16kHz PCM)"]
        SPK["🔊 Bocina USB / DAC"]
        HDMI["🖥️ Monitor HDMI / Navegador (:5001)"]
        LAN["📡 Red Local Wi-Fi / Ethernet (/24)"]
    end

    subgraph CORE["🧠 ORQUESTADOR COGNITIVO (agente_androbot.py)"]
        HTTP_SRV["Servidor HTTP Multihilo (:5001)"]
        VAD["Motor VAD + Anti-Eco"]
        GROQ_POOL["Pool de Inferencia Groq (Whisper + Qwen 3.8 / GPT-OSS)"]
        TTS_CORE["Motor TTS Multilingüe (SAPI / edge-tts / Google / espeak-ng)"]
        EDGE_CORE["Telemetría Edge AI + Estrés Térmico"]
        IDS_CORE["Centinela IDS (/proc/net/tcp, /proc/net/snmp, auth.log)"]
        SPEED_CORE["Speedtest Concurrente (Cloudflare Edge)"]
        DOMO_CORE["Domótica LAN (CastV2, Roku ECP, Samsung/LG, Kasa XOR, WoL)"]
        SPOTIFY_CORE["Spotify Controller (D-Bus MPRIS + X11 / Win32)"]
        STATE_MGR["Estado Global en Memoria (ESTADO_PANTALLA)"]
    end

    MIC --> VAD --> GROQ_POOL --> TTS_CORE --> SPK
    EDGE_CORE --> STATE_MGR
    LAN <--> IDS_CORE --> STATE_MGR
    LAN <--> SPEED_CORE --> STATE_MGR
    LAN <--> DOMO_CORE --> STATE_MGR
    SPOTIFY_CORE --> STATE_MGR
    STATE_MGR --> HTTP_SRV --> HDMI
```

---

## 2. REQUISITOS DE HARDWARE Y ALIMENTACIÓN

| Componente | Voltaje Nominal | Rol en el Sistema |
| :--- | :---: | :--- |
| Arduino UNO Q (Debian 12 ARM64) o PC Windows/Linux | 5.0 V DC (USB-C 3A en UNO Q) | Ejecución del agente Python, IA, red y Dashboard `:5001`. |
| Micrófono USB (o integrado en laptop) | 5.0 V | Captura acústica PCM 16 kHz para VAD + Whisper STT. |
| Bocina / DAC USB (o integrados en laptop) | 5.0 V | Síntesis de voz multilingüe, sirena Centinela y Spotify. |
| Monitor / TV HDMI | — | Visualización del Dashboard Pantalla Grande en `:5001`. |

> **Recomendación de alimentación (UNO Q):** Usar fuente **5.0 V @ 3.0 A (15 W)** en el Hub USB-C para evitar caídas de voltaje durante picos de audio, Wi-Fi y renderizado HDMI.

---

## 3. ANÁLISIS DEL CÓDIGO FUENTE (`agente_androbot.py`)

### 3.1 Carga Segura de Configuración y Pool de API Keys
`_cargar_env_local()` lee `.env` usando solo la biblioteca estándar (`os`, `re`) y arma `API_KEYS_GROQ` admitiendo `GROQ_API_KEY` (una o varias separadas por comas) más `GROQ_API_KEY_2`, `GROQ_API_KEY_3` y `GROQ_API_KEY_BACKUP` para failover automático ante errores `HTTP 429`.

### 3.2 Motor Acústico VAD y Pipeline Multilingüe
* **VAD (`escuchar_microfono()`):** Captura 16 kHz mono int16 en bloques de `100 ms`, calibra ruido base (`umbral = max(ruido_base * 2.5, 850.0)`), mantiene pre-buffer de 300 ms, corta tras `1.1 s` de silencio y envía el WAV en memoria (`io.BytesIO`) a `whisper-large-v3-turbo`.
* **TTS Multilingüe (`_segmentar_texto_multilingue()` + `_sintetizar_segmento()`):** Detecta rangos Unicode de japonés, coreano, ruso y traducciones al inglés para pronunciar cada segmento en su idioma nativo usando en cascada Windows SAPI, `edge-tts`, Google Translate TTS y `espeak-ng` offline.

### 3.3 Telemetría Predictiva Edge AI (`obtener_telemetria_edge_ai()`)
Lee `/sys/class/thermal/thermal_zone0/temp`, `/proc/stat`, `/proc/meminfo` y `shutil.disk_usage("/")` (con respaldo `psutil`), calcula el gradiente térmico $\Delta T/\text{min}$ sobre una ventana móvil de 30 muestras y clasifica el nodo en `OPTIMO`, `PRE-FALLA` o `CRITICO`.

### 3.4 Modo Centinela (IDS de Red Local)
`auditar_amenazas_peligrosas_nodo()` inspecciona pasivamente `/proc/net/tcp`, `/proc/net/tcp6`, `/proc/net/snmp` y `/var/log/auth.log` (`journalctl -u ssh`):
* Escaneo hostil: $\ge 5$ puertos locales en escucha desde una misma IP en 20 s.
* Barrido Nmap a puertos cerrados: incremento $\ge 150$ `TCP OutRsts`.
* Fuerza bruta SSH/RDP: $\ge 12$ sockets paralelos o $\ge 5$ intentos fallidos en 60 s.
* SYN Flood / DoS: $\ge 25$ sockets `SYN_RECV` o $\ge 60$ conexiones entrantes desde una IP.
* IP en Watchlist accediendo a puertos críticos `:22`, `:23` o `:3389`.

### 3.5 Speedtest Concurrente contra Cloudflare Edge
`ejecutar_speedtest_real_mbps()` usa `urllib.request`, `ssl.create_default_context()` y `threading`:
1. Ping y jitter (3 sondas a `/__down?bytes=0`).
2. Descarga con 3 hilos paralelos durante `4.2 s` leyendo chunks de 64 KB.
3. Subida con 2 hilos paralelos durante `3.0 s` enviando bloques de 256 KB.

### 3.6 Domótica Local sin Nube (`stdlib`)
* **mDNS / SSDP:** Descubrimiento multicast (`:5353` / `:1900`) + barrido paralelo `/24`.
* **Google Cast v2 (`:8009` TLS):** Empaquetado Protobuf manual (`_pb_varint`, `_empaquetar_cast_msg`); App ID YouTube `233637DE`.
* **Roku ECP (`:8060` HTTP):** Comandos `Power`, `Home`, `VolumeUp/Down`, `Play`, `/launch/837`.
* **Samsung / LG TV:** API de estado/YouTube y encendido Wake-on-LAN.
* **TP-Link Kasa (`:9999` TCP):** Cifrado JSON XOR Autokey con semilla `0xAB`.
* **Wake-on-LAN (`:9` UDP):** Magic Packet broadcast de 102 bytes (`6×0xFF + 16×MAC`).

### 3.7 Control de Spotify Desktop / Web
* `_resolver_track_spotify()` resuelve el ID determinista de 22 caracteres (`spotify:track:<ID>`).
* En Linux prioriza D-Bus MPRIS (`playerctl`) con respaldo colorimétrico X11 (`libX11.so.6` + `libXtst.so.6` buscando el botón `#1ED760`). En Windows usa teclas multimedia Win32 + `PIL.ImageGrab`.

---

## 4. DISEÑO DE DATOS, ESQUEMAS JSON Y PERSISTENCIA

### 4.1 Configuración Persistente (`config_suite_unoq.json`)
```json
{
  "centinela_activo": true,
  "smarthome_custom": []
}
```

### 4.2 Estado en Tiempo Real (`GET /api/status`)
```json
{
  "estado_voz": "ESCUCHANDO",
  "ultimo_usuario": "Orden del usuario",
  "ultima_respuesta": "Respuesta verbal generada",
  "mensaje_banner": "✅ ÓPTIMO: Gateway Edge saludable",
  "cancion": "",
  "clima": { "activo": true, "ciudad": "Villa Guerrero", "temp": "22", "desc": "Despejado", "hum": "45", "icono": "☀️" },
  "temporizador": { "activo": false, "segundos_restantes": 0, "total": 0, "etiqueta": "" },
  "edge_ai": { "temp_cpu": 48.5, "delta_temp": 0.1, "cpu_pct": 15.0, "freq_mhz": 1200, "ram_pct": 23, "rom_pct": 28, "salud_pct": 97, "estado": "OPTIMO" },
  "centinela": { "activo": true, "alerta_roja": false, "total_intrusos": 0 },
  "smarthome": { "escaneando": false, "equipos": [] },
  "speedtest": { "corriendo": false, "descarga_mbps": 0.0, "subida_mbps": 0.0, "ping_ms": 0 }
}
```

---

## 5. DESPLIEGUE AUTÓNOMO CON SYSTEMD

El script `instalar_autonomo_unoq.sh` instala dependencias (`apt` + `pip`) y provisiona `/etc/systemd/system/androbot.service` con `User=$USUARIO_ACTUAL`, `EnvironmentFile=-$DIR_PROYECTO/.env`, variables `DISPLAY=:0`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `PULSE_RUNTIME_PATH` y `Restart=always` (`RestartSec=4`).

```bash
sed -i 's/\r$//' instalar_autonomo_unoq.sh
chmod +x instalar_autonomo_unoq.sh
./instalar_autonomo_unoq.sh

sudo systemctl restart androbot.service
sudo systemctl status androbot.service
journalctl -u androbot.service -f -n 50
```

---

## 6. ANÁLISIS DE RENDIMIENTO Y COMPLEJIDAD ALGORÍTMICA (BIG-O)

| Módulo / Función | Algoritmo / Mecanismo | Complejidad Temporal | Complejidad Espacial | Latencia Promedio |
| :--- | :--- | :---: | :---: | :---: |
| **VAD de Voz** | Ventana móvil de energía RMS | $\mathcal{O}(N)$ por bloque | $\mathcal{O}(1)$ | $< 8\text{ ms}$ |
| **Whisper STT** | Transformer Audio Encoder (LPU) | $\mathcal{O}(L \cdot D)$ | $\mathcal{O}(L)$ | $180\text{ ms} – 260\text{ ms}$ |
| **Razonamiento LLM** | Inferencia Autoregresiva LPU | $\mathcal{O}(T)$ | $\mathcal{O}(T)$ | $95\text{ ms} – 180\text{ ms}$ |
| **Segmentación X11 Spotify** | Escaneo colorimétrico en ventana | $\mathcal{O}(W \cdot H / 9)$ | $\mathcal{O}(K)$ | $35\text{ ms} – 50\text{ ms}$ |
| **Radar LAN** | Lectura de tabla ARP del kernel | $\mathcal{O}(M)$ hosts activos | $\mathcal{O}(M)$ | $< 12\text{ ms}$ |
| **Speedtest Concurrente** | Sockets HTTP multihilo | $\mathcal{O}(\text{Bytes})$ | $\mathcal{O}(1)$ buffers fijos | $4.2\text{ s}$ descarga / $3.0\text{ s}$ subida |
