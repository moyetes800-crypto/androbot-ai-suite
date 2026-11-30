# 🤖 MANUAL MAESTRO DE REPLICACIÓN PASO A PASO — ANDROBOT AI SUITE

> **Guía Definitiva de Construcción, Configuración y Despliegue (Versión Evaluación & Taller Guiado)**  
> **Plataforma Principal:** Arduino UNO Q (Debian 12 ARM64)  
> **Plataforma Alternativa:** PC o Laptop con Windows 10/11 o Linux  
> **Repositorio Base:** `https://github.com/moyetes800-crypto/androbot-ai-suite.git`  
> **Guía Web Interactiva:** `https://moyetes800-crypto.github.io/androbot-ai-suite/`  
> **Puerto del Dashboard Web ("Pantalla Grande"):** `http://127.0.0.1:5001`

---

## 🎯 Propósito de este Manual y Cómo Usarlo en tu Evaluación

Este manual está diseñado con **doble propósito**:

1. **Para tus compañeros (Replicadores):** Contiene cada comando exacto, archivo, librería, credencial y prueba necesaria para recrear **exactamente el mismo bot**, sin pasos faltantes ni archivos innecesarios, ya sea en un **Arduino UNO Q autónomo** o directamente en una **laptop Windows o Linux**.
2. **Para ti (Instructor / Guía):** Al final de cada paso encontrarás bloques de **✅ Checkpoint de Verificación** y **🎓 Nota para el Guía**, para llevar al grupo sincronizado paso a paso y resolver cualquier contratiempo en vivo.

---

## 0. Visión Arquitectónica, Estructura del Proyecto y Agenda de Sesión

### 0.1 ¿Cómo funciona Androbot AI Suite?

Androbot AI Suite es un **Asistente Autónomo Edge AI y Estación de Seguridad/Domótica Local** empaquetado en un orquestador Python limpio y portable (`agente_androbot.py`, 7,024 líneas):

| Capa | Entorno | Archivo Principal | Responsabilidades Exactas |
| :--- | :--- | :--- | :--- |
| **🧠 Orquestador Cognitivo y Red** | Debian 12 ARM64 en Arduino UNO Q o PC Windows/Linux (Python 3.11+) | `agente_androbot.py` | Voz manos libres (`VAD → Whisper STT → LLM Groq → TTS multilingüe`), Telemetría Predictiva Edge AI + Estrés, Centinela IDS, Radar LAN, Speedtest Cloudflare, Domótica LAN sin nube (`CastV2`, `Roku`, `Samsung/LG`, `Kasa`, `WoL`, Webhooks), control de Spotify (`MPRIS`/`X11`/`Windows`), Clima, Temporizadores y Dashboard web HDMI (`:5001`). |
| **⚙️ Configuración y Despliegue** | Linux `systemd` / `.env` | `instalar_autonomo_unoq.sh`, `.env`, `config_suite_unoq.json`, `app.yaml` | Instalación de paquetes del sistema, persistencia de Centinela/Smart Home, variables seguras de Groq y servicio autónomo `androbot.service`. |

```text
[ Micrófono USB ] ──► VAD (16kHz PCM) ──► Groq Whisper STT ──► Router Local Instantáneo
                                                                         │
[ Red LAN /24 ]   ◄──► Centinela IDS + Radar + Speedtest + Domótica ─────┼──► Groq LLM (Qwen 3.8 / GPT-OSS)
                                                                         │          │
[ Monitor HDMI :5001 ] ◄── Servidor HTTP Multihilo (Vanilla JS) ◄────────┘          ▼
                                                                           TTS Multilingüe ──► [ Bocina USB ]
```

### 0.2 Estructura Exacta de Carpetas y Archivos

```text
androbot-ai-suite/
├── agente_androbot.py                      # Orquestador Python completo + Dashboard HDMI embebido (:5001)
├── requirements.txt                        # Dependencias Python (Linux ARM64 y condicionales para Windows)
├── app.yaml                                # Manifiesto de aplicación del Arduino UNO Q (puerto 5001)
├── .env.example                            # Plantilla limpia de variables de entorno
├── .env                                    # Credenciales reales (NO se sube a Git; protegido por .gitignore)
├── config_suite_unoq.json                  # Persistencia local (Centinela IDS y webhooks Smart Home)
├── instalar_autonomo_unoq.sh               # Instalador Debian ARM64 (apt + pip + servicio systemd)
├── .gitignore                              # Reglas de exclusión (.env, .venv, cachés, logs)
├── README.md                               # Resumen del repositorio
├── MANUAL_REPLICACION_ANDROBOT_AI_SUITE.md # Este manual paso a paso
├── DOCUMENTACION_TECNICA.md                # Especificación técnica de ingeniería
├── DOCUMENTACION_FUNCIONAL.md              # Requisitos y casos de uso
├── MANUAL_DE_USUARIO.md                    # Manual de operación
├── DOCUMENTACION.md                        # Dossier académico integral
└── docs/
    └── index.html                          # Guía web interactiva (GitHub Pages)
```

### 0.3 Plan Sugerido de Sesión y Reparto para el Equipo de 3 Expositores (60 a 75 minutos)

| Expositor | Pasos a Cargo | Tiempo Estimado | Meta / Entregable de los Compañeros |
| :--- | :--- | :---: | :--- |
| **👤 Guía 1 (Setup y Entorno)** | **Sección 0 y Pasos 1–3** | 20–25 min | Descargas listas, audio/HDMI conectado (UNO Q o Laptop), API Key de Groq, repo clonado, `.env` y librerías instaladas. |
| **👤 Guía 2 (IA, Voz y Seguridad)** | **Pasos 4–6** | 20–25 min | Arranque de `agente_androbot.py`, pruebas de Voz Multilingüe, Telemetría Edge AI + Estrés, Radar LAN, Speedtest y Centinela IDS. |
| **👤 Guía 3 (Domótica, Web y Cierre)** | **Pasos 7–9** | 20–25 min | Smart Home LAN + Spotify, Dashboard HDMI (`:5001`), servicio `systemd` (UNO Q), aprobación del Checklist de 7 pruebas y soporte en vivo. |

### 0.4 Centro de Descargas Directas (`https://...`) y Prerrequisitos Previos a Clase

| Recurso / Programa | Obligatorio | Enlace Directo (`https://...`) | Notas de Instalación |
| :--- | :---: | :--- | :--- |
| **Código Androbot (ZIP directo)** | **Sí** | `https://github.com/moyetes800-crypto/androbot-ai-suite/archive/refs/heads/main.zip` | Descarga directa sin usar Git. |
| **Repositorio GitHub** | **Sí** | `https://github.com/moyetes800-crypto/androbot-ai-suite` | Para clonar con `git clone`. |
| **Groq Cloud Console (API Keys)** | **Sí** | `https://console.groq.com/keys` | Crear cuenta gratis y generar 1 o 2 claves `gsk_...` (failover). |
| **Python 3.11+ (Oficial)** | **Sí** | `https://www.python.org/downloads/` | En Windows marcar obligatoriamente **"Add Python to PATH"**. |
| **Git (Oficial)** | Recomendado | `https://git-scm.com/downloads` | Necesario solo si clonan con `git clone`. |
| **Spotify (Desktop / Web)** | Opcional | `https://www.spotify.com/download/` | Para probar reproducción por voz (`open.spotify.com` también sirve). |
| **Visual Studio Code** | Opcional | `https://code.visualstudio.com/download` | Editor cómodo para abrir `.env` y revisar código en clase. |

> **🎓 Nota para el Guía (Kit de Respaldo del Equipo):** Lleven en una **memoria USB** la carpeta limpia del proyecto (sin tu `.env` personal) y compartan el enlace de la guía web interactiva (`https://moyetes800-crypto.github.io/androbot-ai-suite/`) para que el grupo copie comandos con 1 clic.

---

## PASO 1 • Preparación de Hardware y Audio USB

El sistema opera en **dos configuraciones válidas** sin modificar una sola línea de código:

### 1.1 Escenario A — Arduino UNO Q en Modo 100% Autónomo (Hub USB-C)

1. **Alimentación estable:** Conecta una fuente USB-C de **5.0 V @ 3.0 A (15 W)** con cable corto de buena calidad al Hub PD / puerto de energía.
2. **Periféricos en el Hub USB-C (lado Linux ARM64):**
   - **🎙️ Micrófono USB:** Para captura PCM continua a 16 kHz.
   - **🔊 Bocina USB o DAC con salida 3.5 mm:** Para las respuestas de voz TTS, sirena del Centinela y música.
   - **🖥️ Monitor o TV por HDMI:** Proyectará automáticamente el Dashboard *Pantalla Grande* (`http://127.0.0.1:5001`).
   - **📡 Red:** Conecta el Arduino UNO Q al mismo Wi-Fi/Ethernet que tu laptop y dispositivos Smart TV.

```text
               [ Monitor / TV HDMI ]
                         ▲
                         │ HDMI
             ┌───────────┴───────────┐
[ 5V 3A ] ──►│      HUB USB-C        │──► [ 🎙️ Micrófono USB ]
             │  (conectado al UNO Q) │──► [ 🔊 Bocina / DAC USB ]
             └───────────┬───────────┘
                         │
             ┌───────────▼───────────┐
             │    ARDUINO UNO Q      │
             └───────────────────────┘
```

### 1.2 Escenario B — Replicación en Laptop Windows 10/11 o Linux

Tus compañeros pueden replicar y correr el bot directamente en su laptop sin hardware externo:
- Usa automáticamente el **micrófono y bocinas integradas** de la laptop.
- Expone el Dashboard completo en `http://127.0.0.1:5001` con telemetría Edge AI, Radar LAN, Speedtest, Centinela IDS, Smart Home LAN, Clima, Temporizadores y Spotify.

> **✅ Checkpoint Paso 1:** Todos los equipos tienen energía estable, conexión a Internet/LAN y micrófono + bocina conectados (o integrados en laptop).

---

## PASO 2 • Creación de Credenciales (Groq Cloud API)

Antes de arrancar el agente, cada compañero necesita su propia API Key gratuita (jamás se sube a GitHub):

1. Abre en el navegador **`https://console.groq.com/keys`** e inicia sesión (con cuenta de Google o GitHub).
2. Haz clic en **Create API Key**, ponle un nombre (ejemplo: `androbot-clase`) y copia la clave generada (empieza con `gsk_...`).
3. **Opcional pero recomendado (Failover automático):** Crea una segunda clave de respaldo (`GROQ_API_KEY_2`). El agente soporta rotación automática si una clave alcanza límite de peticiones (`HTTP 429`).

> **✅ Checkpoint Paso 2:** Cada compañero tiene copiada su clave `gsk_...` de Groq.

---

## PASO 3 • Obtención del Proyecto, Archivo `.env` e Instalación de Dependencias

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
cd $HOME\Desktop
git clone https://github.com/moyetes800-crypto/androbot-ai-suite.git bot
cd bot
dir
```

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

# Puerto HTTP del Dashboard "Pantalla Grande"
PORT=5001
```

Guarda el archivo (en `nano`: `Ctrl + O`, `Enter`, `Ctrl + X`).

### 3.3 Instalar Paquetes del Sistema y Librerías Python

#### Opción A — En Arduino UNO Q (Debian 12 ARM64) o Linux

> **⚠️ ADVERTENCIA CRÍTICA DEL INSTRUCTOR (2 errores típicos en clase):**
> 1. Si el proyecto se transfirió desde Windows, `instalar_autonomo_unoq.sh` puede tener saltos de línea Windows (`\r\n`). **Límpialo siempre con `sed`** antes de ejecutarlo.
> 2. **NO ejecutes `sudo ./instalar_autonomo_unoq.sh`.** Ejecútalo como usuario normal (`./instalar_autonomo_unoq.sh`), ya que el script usa `whoami` e `id -u` para configurar PulseAudio y X11 (`DISPLAY=:0`, `/run/user/1000/pulse`) y pide `sudo` internamente solo para `apt` y `systemctl`.

Para instalar dependencias y probar primero en terminal (dejando `systemd` para el Paso 8):
```bash
# 1. Paquetes base del sistema Linux (audio USB, TTS, MPRIS Spotify y X11)
sudo apt-get update -y
sudo apt-get install -y \
    python3-pip python3-numpy python3-psutil \
    portaudio19-dev alsa-utils pulseaudio-utils \
    dbus libx11-6 libxtst6 mpv espeak-ng playerctl

# 2. Librerías Python de requirements.txt
pip3 install --upgrade -r requirements.txt --break-system-packages || \
pip3 install --upgrade -r requirements.txt
```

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
```

**¿Qué instala automáticamente en Windows?**
Además de `groq`, `numpy`, `sounddevice`, `edge-tts` y `psutil`, las líneas condicionales (`sys_platform == "win32"`) de `requirements.txt` instalan:
- `pywin32>=306`: Habilita `pythoncom` y `win32com.client` (`SAPI.SpVoice`) para voz nativa en Windows.
- `Pillow>=10.0.0`: Habilita `PIL.ImageGrab` para localizar el botón verde Play de Spotify en Windows.

> **✅ Checkpoint Paso 3:** Ejecuta `python3 -c "import groq, numpy, sounddevice, psutil; print('OK')"` (en Linux) o `python -c "import groq, numpy, sounddevice, psutil, win32com.client; print('OK')"` (en Windows). Si imprime `OK`, el entorno Python está perfecto.

---

## PASO 4 • Orquestador Central y Arranque Inicial (`agente_androbot.py`)

### 4.1 Anatomía del Orquestador y Orden de Ejecución en `main()`

Al arrancar `main()` se ejecuta exactamente esta secuencia:

1. **Exclusión mutua de instancia única (Linux):** Abre `/tmp/androbot_unoq_single.lock` y aplica `fcntl.flock(LOCK_EX | LOCK_NB)` para impedir procesos duplicados sobre el puerto `:5001` y el micrófono.
2. **Carga de configuración y entorno:**
   - `_cargar_env_local()` lee `.env` y arma la lista `API_KEYS_GROQ` con rotación/failover.
   - `cargar_config_suite()` carga `config_suite_unoq.json` (estado Centinela y webhooks Smart Home).
   - `configurar_dispositivos_audio_usb()` busca automáticamente micrófonos y bocinas USB en `sounddevice.query_devices()` y los fija como predeterminados en Linux.
3. **Arranque del Dashboard HDMI y 5 hilos de fondo (`iniciar_pantalla_grande_hdmi()`):**
   - `_loop_telemetria_edge` (cada `2.2 s`): temperatura CPU/SoC, carga CPU, RAM, ROM y salud predictiva.
   - `_loop_trafico_ancho_banda` (cada `1.8 s`): RX/TX, picos, paquetes/s y conexiones activas.
   - `_loop_ping_y_radar_lan` (cada `8.0 s` ping + IDS; cada `28.0 s` radar LAN + descubrimiento Smart Home).
   - `_loop_actualizar_clima` (cada `300 s`): consulta `wttr.in`.
   - `_loop_musica_spotify` (cada `2.5 s`): sincroniza la canción activa en Spotify para el Dashboard.
   - Servidor HTTP multihilo `_ServidorHTTPReutilizable` en `0.0.0.0:5001` (con fallback `5002` y `8085`).
4. **Prioridad de Ruteo de Órdenes (Cero Latencia en Comandos Locales):**
   - **Nivel 1:** Comandos de sesión (`modo texto`, `modo voz`, `menu`, `salir`).
   - **Nivel 2:** `ejecutar_accion_pc_y_musica()` — Speedtest, Centinela, Smart Home, Radar LAN, Diagnóstico/Estrés Edge AI, Hora, Clima, Temporizadores, Spotify y Apps del sistema.
   - **Nivel 3:** Conversación general y traducciones vía `llamar_ia()`.

### 4.2 Primera Prueba de Arranque en Terminal

**En Arduino UNO Q / Linux:**
```bash
# Modo normal (Voz autónoma manos libres + Dashboard HDMI)
python3 agente_androbot.py

# Recomendado en salón ruidoso (modo teclado + Dashboard web):
python3 agente_androbot.py --teclado
```

**En Windows (con `.venv` activo):**
```powershell
python agente_androbot.py

# O en modo teclado para pruebas silenciosas en salón:
python agente_androbot.py --teclado
```

> **🎓 Nota para el Guía:** `--teclado` (o `--texto`) evita que múltiples micrófonos del salón se disparen al mismo tiempo durante la explicación; luego pueden escribir `modo voz` o `v` para probar el micrófono uno por uno. Con `--sin-pantalla` arranca el servidor sin abrir el navegador automáticamente.

> **✅ Checkpoint Paso 4:** La terminal muestra el banner de Androbot, confirma `Interfaz visual activa en http://127.0.0.1:5001` y se abre el Dashboard sin errores.

---

## PASO 5 • Pipeline de Voz Manos Libres Multilingüe (`VAD → STT → LLM → TTS`)

### 5.1 Detección de Actividad de Voz (VAD) — `escuchar_microfono()`

- **Librerías:** `sounddevice>=0.4.6`, `numpy>=1.24.0`, `wave` e `io` (`io.BytesIO`).
- **Flujo exacto:**
  1. Espera si `hablando_actualmente` está activo + `180 ms` anti-eco.
  2. Abre `sd.InputStream(samplerate=16000, channels=1, dtype="int16")` en bloques de `100 ms`.
  3. Calibra dinámicamente el ruido de fondo:
     $$\text{RMS} = \sqrt{\frac{1}{N}\sum_{i=1}^{N} x_i^2}, \qquad \text{umbral\_voz} = \max(\text{ruido\_base} \times 2.5,\; 850.0)$$
  4. Mantiene `pre_buffer = deque(maxlen=3)` (300 ms) para no cortar la primera sílaba y corta tras **1.1 s** de silencio continuo.
  5. Empaqueta el audio como WAV 16-bit PCM en RAM (`io.BytesIO`) y lo envía a Groq.

### 5.2 Transcripción (Whisper STT), LLM y Síntesis Multilingüe (TTS)

- **STT:** `whisper-large-v3-turbo` (`language="es"`, `temperature=0.0`) con filtro de alucinaciones de silencio y prefijos tipo Alexa (`limpiar_prefijo_asistente()`).
- **LLM (`llamar_ia()`):** Poda historial a 3 turnos, limpia `<think>...</think>` y rota entre `qwen/qwen3.8-27b`, `openai/gpt-oss-120b` y `openai/gpt-oss-20b`.
- **TTS Multilingüe (`_segmentar_texto_multilingue()` + `_sintetizar_segmento()`):** Segmenta español + japonés, coreano, ruso o inglés y sintetiza en cascada: **1)** Windows SAPI (`pywin32`), **2)** `edge-tts` neural, **3)** Google Translate TTS, **4)** `espeak-ng` offline.

> **✅ Checkpoint Paso 5:** Prueba *"¿Cómo se dice buenos días en japonés?"*. El bot responde en español y pronuncia la frase japonesa con voz nativa.

---

## PASO 6 • Telemetría Edge AI, Centinela IDS, Radar LAN y Speedtest Real

### 6.1 Telemetría Predictiva Edge AI (`obtener_telemetria_edge_ai()`)

- **Fuentes de datos:** `/sys/class/thermal/thermal_zone0/temp`, `/proc/stat`, `/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq`, `/proc/meminfo` y `shutil.disk_usage("/")` (con respaldo `psutil` en Windows).
- **Clasificación:** Evalúa $[T_{\text{soc}},\; \Delta T/\text{min},\; \text{CPU}\%,\; \text{RAM}\%]$ para calcular `salud_pct` (10%–100%) en estados **`OPTIMO`**, **`PRE-FALLA`** o **`CRITICO`**.
- **Prueba de estrés controlada (`iniciar_prueba_estres_edge_ai(15)`):** Carga controlada de **15 segundos** para demostrar en vivo la predicción térmica sin dañar el equipo.

### 6.2 Radar LAN y Speedtest Real (`ejecutar_speedtest_real_mbps()`)

- **Radar LAN (`escanear_red_lan_ahora()`):** Lee `/proc/net/arp`, `/proc/net/dev` y `/proc/net/tcp` (o `psutil`), clasifica fabricantes por MAC (OUI), mide ping/jitter y permite activar vigilancia (*Watchlist*) sobre cualquier IP.
- **Speedtest Real Cloudflare:** Ping/jitter + 3 hilos concurrentes de descarga (`4.2 s`) + 2 hilos de subida (`3.0 s`) contra `speed.cloudflare.com`, renderizados en un velocímetro animado.

### 6.3 Modo Centinela (IDS Activo Anti-Falsos Positivos)

`auditar_amenazas_peligrosas_nodo()` inspecciona sockets reales del kernel Linux (`/proc/net/tcp`, `/proc/net/tcp6`, `/proc/net/snmp`, `/var/log/auth.log` o `journalctl -u ssh`) con cooldown de 180 s:

| Amenaza Detectada | Regla Exacta en `agente_androbot.py` |
| :--- | :--- |
| **Escaneo de Puertos Hostil** | Una misma IP remota contacta **≥ 5 puertos locales en escucha** en **20 s**. |
| **Barrido Nmap a Puertos Cerrados** | Incremento súbito de **≥ 150 `TCP OutRsts`** en `/proc/net/snmp` (ignorado si corre Speedtest o Smart Home). |
| **Fuerza Bruta SSH / RDP** | **≥ 12 conexiones paralelas** a `:22/:23/:3389` o **≥ 5 intentos fallidos** en `auth.log`/`journalctl` en **60 s**. |
| **Ataque DoS / SYN Flood** | **≥ 25 sockets** en estado `SYN_RECV` (`03`) o **≥ 60 conexiones entrantes** desde una misma IP. |
| **Intrusión de IP Vigilada** | Una IP marcada en *Watchlist* abre sesión hacia puertos críticos `:22`, `:23` o `:3389`. |

Ante amenaza o simulacro: suena la sirena bitonal (`sonar_sirena_centinela()`), aparece la barra roja de emergencia en el Dashboard y Androbot anuncia verbalmente la IP atacante.

> **✅ Checkpoint Paso 6:** Prueba *"Simular intruso"* → silencia con *"Silenciar alarma"* → ejecuta *"Haz una prueba de velocidad"*.

---

## PASO 7 • Domótica Local Sin Nube (Smart Home LAN) y Control de Spotify

### 7.1 Domótica LAN con Sockets Puros (Cero SDKs Externos)

| Protocolo / Dispositivo | Puerto y Transporte | Implementación Exacta en el Código |
| :--- | :---: | :--- |
| **Descubrimiento Multicast** | UDP `:5353` (mDNS) y `:1900` (SSDP) | `_descubrir_tvs_multicast()` + `_barrido_puertos_tv_subred()` paralelo sobre `/24`. |
| **Google Cast v2 / Google TV** | TCP/TLS `:8009` | Protobuf manual (`_pb_varint`, `_empaquetar_cast_msg`); YouTube App ID `233637DE`. |
| **Roku Smart TV (ECP)** | HTTP `:8060` | `POST` a `/keypress/Power`, `/keypress/VolumeMute` y `/launch/837` (YouTube). |
| **Samsung / LG WebOS TV** | `:8001/:8002` y `:3000/:3001` | API de estado/YouTube Samsung y encendido Wake-on-LAN. |
| **TP-Link Kasa** | TCP `:9999` | `_enviar_kasa_tplink()` cifra JSON con **XOR Autokey** semilla `0xAB`. |
| **Wake-on-LAN (PCs)** | UDP Broadcast `:9` | `_enviar_wol_magic_packet()` transmite paquete mágico de **102 bytes** (`6×0xFF + 16×MAC`). |
| **Webhooks IoT Personalizados** | HTTP/HTTPS | Se agregan en el Dashboard (`sh_add_webhook`) y se guardan en `config_suite_unoq.json`. |

### 7.2 Control Inteligente de Spotify Desktop y Web

1. `_resolver_track_spotify()` resuelve el URI exacto `spotify:track:<ID>`.
2. En Linux usa D-Bus MPRIS (`playerctl`) con respaldo colorimétrico X11 (`libX11.so.6` / `libXtst.so.6` buscando el botón verde `#1ED760`).
3. En Windows usa teclas multimedia + `Pillow.ImageGrab`.

> **✅ Checkpoint Paso 7:** Abre el modal **🛡️ Centinela & Smart Home**, pulsa **Buscar TVs / IoT / PCs** y prueba *"Reproduce [canción]"*, *"Pausa la música"* y *"Sube el volumen"*.

---

## PASO 8 • Dashboard Web HDMI (`:5001`) y Despliegue Autónomo `systemd`

### 8.1 Servidor Web y API REST Embebida

El Dashboard en **HTML5 + CSS3 Grid + Vanilla JS + Canvas/SVG** se accede en **`http://127.0.0.1:5001`** o desde cualquier dispositivo en la misma red en **`http://<IP_LOCAL>:5001`**.

| Método | Ruta | Propósito |
| :---: | :--- | :--- |
| `GET` | `/` | Sirve el Dashboard *Pantalla Grande* completo. |
| `GET` | `/api/status` | Devuelve `ESTADO_PANTALLA` en JSON en tiempo real + `boot_id`. |
| `POST` | `/api/cmd` | Inyecta una orden de texto (`{"cmd": "..."}`) directo a la cola `cola_comandos_ui`. |
| `POST` | `/api/suite/action` | Acciones de suite: `run_speedtest`, `toggle_sentinel`, `drill_sentinel`, `dismiss_sentinel`, `sh_scan`, `sh_exec`, `sh_add_webhook`. |
| `POST` | `/api/net/action` | Acciones de red: `scan`, `speedtest`, `ping_host`, `toggle_watch`, `clear_alerts`, `voice_report`. |

### 8.2 Activar Modo 100% Autónomo con `systemd` (Solo Arduino UNO Q / Linux)

```bash
cd ~/Desktop/bot
sed -i 's/\r$//' instalar_autonomo_unoq.sh
chmod +x instalar_autonomo_unoq.sh
./instalar_autonomo_unoq.sh

sudo systemctl restart androbot.service
sudo systemctl status androbot.service
journalctl -u androbot.service -f -n 50
```

### 8.3 Sincronización Remota desde Windows hacia el UNO Q (Opcional)

```powershell
scp agente_androbot.py requirements.txt app.yaml config_suite_unoq.json instalar_autonomo_unoq.sh arduino@192.168.1.68:/home/arduino/Desktop/bot/
ssh arduino@192.168.1.68 "sudo systemctl restart androbot.service"
```

> **✅ Checkpoint Paso 8:** En UNO Q, `sudo systemctl status androbot.service` muestra `active (running)` y abre `http://127.0.0.1:5001`.

---

## PASO 9 • Checklist de Validación Final (7 Pruebas), Comandos y Troubleshooting

### 9.1 Checklist Oficial de Evaluación (7 Pruebas)

- [ ] **Prueba 1 — Arranque y Dashboard (`:5001`):** `http://127.0.0.1:5001` carga en vivo, reloj corriendo y `GET /api/status` responde `200 OK`.
- [ ] **Prueba 2 — Voz Manos Libres y LLM:** Decir *"Oye Androbot, ¿quién eres?"* transcribe con Whisper, razona con Groq y responde por bocina sin eco.
- [ ] **Prueba 3 — Síntesis Multilingüe:** Decir *"¿Cómo se dice gracias en japonés?"* y escuchar pronunciación en español + japonés nativo.
- [ ] **Prueba 4 — Telemetría Edge AI y Estrés:** Decir *"Diagnóstico del sistema"* y luego *"Inicia prueba de estrés"* (15 s).
- [ ] **Prueba 5 — Radar LAN y Speedtest:** Decir *"¿Quién está en mi red?"* y luego *"Haz una prueba de velocidad"*.
- [ ] **Prueba 6 — Centinela IDS:** Decir *"Simular intruso"*, verificar sirena + barra roja en pantalla y luego decir *"Silenciar alarma"*.
- [ ] **Prueba 7 — Domótica LAN, Clima, Temporizador y Spotify:** Escanear Smart Home, consultar *"¿Cómo está el clima hoy?"*, probar *"Pon un temporizador de 10 segundos"* y *"Reproduce [canción]"*.

### 9.2 Tarjeta Rápida de Comandos de Voz

| Categoría | Frases Exactas que Entiende Androbot |
| :--- | :--- |
| **🧠 Edge AI y Sistema** | *"Diagnóstico del sistema"*, *"Inicia prueba de estrés"*, *"Detener prueba"*, *"¿Qué hora es?"*, *"¿Cómo está el clima hoy?"*, *"Pon un temporizador de 1 minuto"*, *"Cancela el temporizador"* |
| **🛡️ Red y Centinela** | *"¿Quién está en mi red?"*, *"Haz una prueba de velocidad"*, *"Activar modo centinela"*, *"Pausar centinela"*, *"Simular intruso"*, *"Silenciar alarma"*, *"Volver a Androbot"* |
| **🏠 Domótica y Música** | *"Smart home"*, *"Prende la tele"*, *"Abre YouTube en la tele"*, *"Reproduce Lamento Boliviano"*, *"Pausa la música"*, *"Siguiente canción"*, *"Sube el volumen"*, *"¿Qué canción suena?"* |
| **🌐 Idiomas y Apps** | *"¿Cómo se dice hola en japonés?"*, *"Traduce buenas tardes al inglés"*, *"Abre YouTube"*, *"Busca en Google Arduino UNO Q"*, *"Abre la calculadora"* |

### 9.3 Tabla Consolidada de Librerías y Paquetes

| Categoría | Paquetes / Librerías | Instalación | Uso Exacto |
| :--- | :--- | :--- | :--- |
| **Python Externas** | `groq>=0.11.0`, `numpy>=1.24.0`, `sounddevice>=0.4.6`, `edge-tts>=6.1.12`, `psutil>=5.9.0` | `pip install -r requirements.txt` | Whisper STT, LLM Groq, VAD acústico, sirena, TTS neural y telemetría. |
| **Python Windows** | `pywin32>=306`, `Pillow>=10.0.0` | Auto en Windows vía `requirements.txt` | Voz nativa SAPI (`win32com.client`) y clic verde Spotify (`ImageGrab`). |
| **Python Stdlib** | `http.server`, `socket`, `ssl`, `select`, `struct`, `urllib.request`, `fcntl`, `ctypes`, `threading`, `subprocess`, `wave`, `io`, `json` | Incluida en Python 3 | Servidor HTTP `:5001`, protocolos domóticos LAN, Speedtest, bloqueo `flock` y carga `.env`. |
| **Sistema Debian Linux** | `portaudio19-dev`, `alsa-utils`, `pulseaudio-utils`, `mpv`, `espeak-ng`, `dbus`, `playerctl`, `libx11-6`, `libxtst6` | `./instalar_autonomo_unoq.sh` (`apt`) | Audio USB, reproducción MP3, TTS offline, Spotify MPRIS y X11. |

### 9.4 Matriz de Solución Rápida de Fallos en Clase (Troubleshooting)

| Problema en Vivo | Causa Exacta | Solución Inmediata |
| :--- | :--- | :--- |
| **`/usr/bin/env: 'bash\r': No such file or directory`** | Saltos de línea Windows (`CRLF`). | `sed -i 's/\r$//' instalar_autonomo_unoq.sh && chmod +x instalar_autonomo_unoq.sh` |
| **Arranca con `systemd`, pero no habla ni abre Chromium** | Se corrió con `sudo ./instalar_autonomo_unoq.sh` (`User=root`). | Ejecuta `./instalar_autonomo_unoq.sh` **SIN `sudo`** como usuario normal y reinicia el servicio. |
| **Error `401` o `429` de Groq** | Clave faltante o límite alcanzado en `.env`. | Verifica que `GROQ_API_KEY` empiece con `gsk_` y añade `GROQ_API_KEY_2` para failover. |
| **Micrófono captura ruido del salón** | Ruido ambiente alto o USB conectado tarde. | Usa `python3 agente_androbot.py --teclado` o reinicia el servicio tras conectar el USB. |
| **`Ya hay una instancia activa de Androbot`** | `systemd` ya tiene el lock `/tmp/androbot_unoq_single.lock`. | Detén primero con `sudo systemctl stop androbot.service` o `pkill -f agente_androbot.py`. |
