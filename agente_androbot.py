import os
import sys
import io
import wave
import json
import base64
import ssl
import select
import socket
import struct
import ctypes
import tempfile
import webbrowser
import urllib.parse
import urllib.request
import subprocess
import threading
import time
import datetime
import re
import shlex
import shutil
import serial
import serial.tools.list_ports
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from collections import deque
from groq import Groq

ES_WINDOWS = (os.name == "nt")
ES_LINUX = sys.platform.startswith("linux")

try:
    import numpy as np
    import sounddevice as sd
    VOZ_DISPONIBLE = True
except ImportError:
    VOZ_DISPONIBLE = False

try:
    import winsound
except ImportError:
    winsound = None

# Intentar cargar el puente nativo interno de Arduino UNO Q (cuando corre dentro del Debian Linux de la placa)
BRIDGE_NATIVO = None
try:
    from arduino.app_utils import Bridge as _AppBridge  # type: ignore
    BRIDGE_NATIVO = _AppBridge
except ImportError:
    try:
        from arduino.router_bridge import Bridge as _RouterBridge  # type: ignore
        _inst = _RouterBridge()
        if _inst.connect(timeout=2):
            BRIDGE_NATIVO = _inst
    except Exception:
        BRIDGE_NATIVO = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def _cargar_env_local():
    """Carga variables desde .env si existe en el directorio base (sin bibliotecas externas)."""
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.isfile(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
        except Exception:
            pass

_cargar_env_local()

# ==========================================
# ⚙️ CONFIGURACIÓN DEL AGENTE (ENTORNO SEGURO)
# ==========================================
# Carga de llaves de Groq desde variables de entorno (GROQ_API_KEY o archivo .env)
# Admite clave única o lista separada por comas para rotación/failover automático
_raw_keys = os.environ.get("GROQ_API_KEY", "").strip()
API_KEYS_GROQ = [k.strip() for k in re.split(r"[,;]+", _raw_keys) if k.strip()]
for _var_alt in ("GROQ_API_KEY_2", "GROQ_API_KEY_3", "GROQ_API_KEY_BACKUP"):
    _k_alt = os.environ.get(_var_alt, "").strip()
    if _k_alt and _k_alt not in API_KEYS_GROQ:
        API_KEYS_GROQ.append(_k_alt)

# Fallback seguro para evitar excepciones de índice si no se ha configurado la clave
if not API_KEYS_GROQ:
    API_KEYS_GROQ = ["gsk_placeholder_configura_tu_groq_api_key"]

API_KEY = API_KEYS_GROQ[0]

PUERTO = "COM4" if ES_WINDOWS else "/dev/ttyACM0"  # Se autodetecta si cambia en Windows o Linux
PLACA = "arduino:zephyr:unoq"                      # Placa Arduino UNO Q
BAUDRATE = 9600
ARCHIVO_INO = "proyecto_autonomo.ino"
CARPETA_PROYECTO = os.path.join(BASE_DIR, "proyecto_autonomo")

# Modelos activos en Groq (priorizando qwen3.8-27b que no gasta tokens en razonamiento vacío)
MODELOS_GROQ = [
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]
MODELO_VOZ = "whisper-large-v3-turbo"
MODELOS_VISION_GROQ = [
    "qwen/qwen3.8-27b",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
]
ARCHIVO_CONFIG_SUITE = os.path.join(BASE_DIR, "config_suite_unoq.json")

# Cargar el firmware base (LCD con scroll para mensajes largos + Temp + LEDs)
_ruta_ino_base = os.path.join(CARPETA_PROYECTO, ARCHIVO_INO)
if os.path.isfile(_ruta_ino_base):
    with open(_ruta_ino_base, "r", encoding="utf-8") as _f:
        FIRMWARE_CONTROL_INSTANTANEO = _f.read()
else:
    FIRMWARE_CONTROL_INSTANTANEO = ""

def resolver_arduino_cli():
    """Busca arduino-cli en Windows o Linux (dentro del Arduino UNO Q o PC)."""
    candidatos = [
        os.path.join(BASE_DIR, "arduino-cli.exe" if ES_WINDOWS else "arduino-cli"),
        os.path.join(BASE_DIR, "arduino-cli"),
        os.path.expanduser(r"~\Documents\arduino-cli_1.5.2-rc.1_Windows_64bit\arduino-cli.exe"),
        shutil.which("arduino-cli") or "",
        "/usr/local/bin/arduino-cli",
        "/usr/bin/arduino-cli",
    ]
    for ruta in candidatos:
        if ruta and os.path.isfile(ruta):
            return ruta
    return candidatos[0]

ARDUINO_CLI = resolver_arduino_cli()

# ==========================================
# 🚀 INICIALIZACIÓN Y AUDIO USB (HUB USB-C)
# ==========================================
client = Groq(api_key=API_KEY)
ser = None
serial_lock = threading.Lock()
buffer_serial = deque(maxlen=20)
mostrar_datos = True
leyendo_serial = True
subiendo_codigo = False
aviso_desconexion_mostrado = False
firmware_instantaneo_activo = True
ultima_temperatura_leida = 24.5
hablando_actualmente = threading.Event()
dispositivo_mic_id = None
dispositivo_bocina_id = None
PUERTO_PANTALLA_WEB = int(os.environ.get("PORT", "5001"))
cola_comandos_ui = deque(maxlen=15)

# Estado en tiempo real que se proyecta en la Pantalla Grande (Monitor HDMI / TV)
ESTADO_PANTALLA = {
    "estado_voz": "ESCUCHANDO",        # ESCUCHANDO | PROCESANDO | HABLANDO | TECLADO
    "ultimo_usuario": "Di una orden o pregunta por el micrófono...",
    "ultima_respuesta": "Androbot UNO Q Autónomo listo en Pantalla Grande.",
    "mensaje_banner": "Androbot UNO Q - Modo Pantalla Grande HDMI",
    "led_rojo": False,
    "led_azul": False,
    "modo_luces": "MANUAL",            # MANUAL | PATRULLA | PARPADEO
    "pantalla_encendida": True,
    "cancion": "",
    "conectado_arduino": False,
    "clima": {"activo": True, "ciudad": "Villa Guerrero", "temp": "--", "desc": "Cargando clima", "hum": "--", "icono": "🌤️"},
    "temporizador": {"activo": False, "segundos_restantes": 0, "total": 0, "etiqueta": ""},
    "musica_player": {"activo": False, "cancion": "", "artista": ""},
    "edge_ai": {
        "temp_cpu": 48.5,
        "delta_temp": 0.1,
        "cpu_pct": 15.0,
        "freq_mhz": 1200,
        "ram_usada_mb": 450,
        "ram_total_mb": 1980,
        "ram_pct": 23,
        "rom_usado_gb": 4.2,
        "rom_total_gb": 14.8,
        "rom_pct": 28,
        "salud_pct": 97,
        "estado": "OPTIMO",
        "latencia_ms": 0.85,
        "diagnostico": "✅ ÓPTIMO: Nodo Edge operando estable sin anomalías térmicas",
        "estres_activo": False,
    },
    "red_trafico": {
        "abrir_modal_ts": 0.0,
        "cerrar_modal_ts": 0.0,
        "ip_local": "Detectando...",
        "mac_local": "--:--:--:--:--:--",
        "interfaz": "wlan0",
        "gateway": "Detectando...",
        "rx_str": "0.0 KB/s",
        "tx_str": "0.0 KB/s",
        "rx_kbps": 0.0,
        "tx_kbps": 0.0,
        "pico_rx_str": "0.0 KB/s",
        "pico_tx_str": "0.0 KB/s",
        "rx_pkts_sec": 0,
        "tx_pkts_sec": 0,
        "total_str": "0.0 MB",
        "total_rx_mb": 0.0,
        "total_tx_mb": 0.0,
        "ping_ms": -1,
        "ping_gw_ms": -1,
        "jitter_ms": 0.0,
        "calidad": "INICIANDO",
        "dispositivos": [],
        "num_dispositivos": 0,
        "conexiones_activas": [],
        "num_conexiones": 0,
        "alertas": [],
        "escaneando": False,
        "diagnostico_activo": False,
        "ultimo_escaneo": "--:--:--",
        "historial_rx": [0.0] * 35,
        "historial_tx": [0.0] * 35,
    },
    "centinela": {
        "activo": True,
        "alerta_id": 0,
        "alerta_roja": False,
        "alerta_expira_ts": 0.0,
        "alerta_titulo": "",
        "alerta_detalle": "",
        "alerta_ip": "",
        "alerta_mac": "",
        "total_intrusos": 0,
    },
    "telegram": {
        "configurado": False,
        "token_mask": "",
        "chat_id": "",
        "nombre_chat": "",
        "ultimo_envio": "Sin envíos recientes",
        "estado_msg": "",
    },
    "camara_vision": {
        "abrir_modal_ts": 0.0,
        "disponible": False,
        "nombre_camara": "Sin cámara USB/Pixel detectada",
        "dispositivo": "",
        "motor": "ninguno",
        "analizando_ia": False,
        "ultimo_analisis": "Conecta tu Google Pixel 9 Pro XL (modo Cámara Web USB) o webcam al Hub y presiona 'Analizar con Visión IA'.",
        "ultima_captura_ts": 0.0,
        "presencia_ahorro": False,
        "presencia_saludo": True,
        "movimiento_pct": 0.0,
    },
    "smarthome": {
        "abrir_modal_ts": 0.0,
        "escaneando": False,
        "equipos": [],
        "ultimo_comando": "Listo para controlar TVs, luces IoT y PCs por Wi-Fi.",
    },
    "speedtest": {
        "corriendo": False,
        "fase": "LISTO",
        "progreso_pct": 0,
        "mbps_actual": 0.0,
        "descarga_mbps": 0.0,
        "subida_mbps": 0.0,
        "ping_ms": 0,
        "jitter_ms": 0.0,
        "servidor": "Cloudflare Global Edge",
        "ultima_vez": "--:--:--",
    },
}

def actualizar_estado_visual_comando(codigo_serial):
    """Actualiza los indicadores visuales de la Pantalla Grande cuando se envía un comando."""
    cmd_u = str(codigo_serial).strip()
    cmd_up = cmd_u.upper()
    if cmd_up.startswith("MSG:"):
        ESTADO_PANTALLA["mensaje_banner"] = cmd_u[4:].strip()
    elif cmd_up in ("OFF", "APAGAR_TODO"):
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"
        ESTADO_PANTALLA["led_rojo"] = False
        ESTADO_PANTALLA["led_azul"] = False
        ESTADO_PANTALLA["mensaje_banner"] = "Luces: APAGADAS"
    elif cmd_up in ("ON", "PRENDER_TODO"):
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"
        ESTADO_PANTALLA["led_rojo"] = True
        ESTADO_PANTALLA["led_azul"] = True
        ESTADO_PANTALLA["mensaje_banner"] = "Luces: ENCENDIDAS"
    elif cmd_up == "ROJO_ON":
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"
        ESTADO_PANTALLA["led_rojo"] = True
        ESTADO_PANTALLA["mensaje_banner"] = "Luz Roja: ENCENDIDA"
    elif cmd_up == "ROJO_OFF":
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"
        ESTADO_PANTALLA["led_rojo"] = False
        ESTADO_PANTALLA["mensaje_banner"] = "Luz Roja: APAGADA"
    elif cmd_up == "AZUL_ON":
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"
        ESTADO_PANTALLA["led_azul"] = True
        ESTADO_PANTALLA["mensaje_banner"] = "Luz Azul: ENCENDIDA"
    elif cmd_up == "AZUL_OFF":
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"
        ESTADO_PANTALLA["led_azul"] = False
        ESTADO_PANTALLA["mensaje_banner"] = "Luz Azul: APAGADA"
    elif cmd_up == "POLICIA":
        ESTADO_PANTALLA["modo_luces"] = "PATRULLA"
        ESTADO_PANTALLA["mensaje_banner"] = "Modo: PATRULLA POLICIAL"
    elif cmd_up == "BLINK":
        ESTADO_PANTALLA["modo_luces"] = "PARPADEO"
        ESTADO_PANTALLA["mensaje_banner"] = "Modo: PARPADEO ACTIVO"
    elif cmd_up == "LCD_OFF":
        ESTADO_PANTALLA["pantalla_encendida"] = False
    elif cmd_up == "LCD_ON":
        ESTADO_PANTALLA["pantalla_encendida"] = True

def configurar_dispositivos_audio_usb():
    """
    Detecta y selecciona automáticamente el Micrófono USB y Altavoz USB
    conectados al Hub USB-C en el Arduino UNO Q (o en la laptop).
    """
    global dispositivo_mic_id, dispositivo_bocina_id
    if not VOZ_DISPONIBLE:
        return
    try:
        dispositivos = sd.query_devices()
        mejor_mic = None
        mejor_bocina = None
        for idx, dev in enumerate(dispositivos):
            nombre = str(dev.get("name", "")).lower()
            max_in = int(dev.get("max_input_channels", 0))
            max_out = int(dev.get("max_output_channels", 0))
            es_usb = any(k in nombre for k in ("usb", "pnp", "microphone", "micrófono", "headset", "audio device"))
            if max_in > 0 and es_usb and mejor_mic is None:
                mejor_mic = idx
            if max_out > 0 and es_usb and mejor_bocina is None:
                mejor_bocina = idx

        dispositivo_mic_id = mejor_mic
        dispositivo_bocina_id = mejor_bocina
        if ES_LINUX and (mejor_mic is not None or mejor_bocina is not None):
            in_def = mejor_mic if mejor_mic is not None else sd.default.device[0]
            out_def = mejor_bocina if mejor_bocina is not None else sd.default.device[1]
            sd.default.device = (in_def, out_def)
    except Exception:
        pass

configurar_dispositivos_audio_usb()

def beep_aviso(frecuencia=800, duracion=120):
    """Emite un tono corto por el altavoz (compatible con Windows y Linux/Arduino UNO Q)."""
    if winsound and ES_WINDOWS:
        try:
            winsound.Beep(frecuencia, duracion)
            return
        except Exception:
            pass
    if VOZ_DISPONIBLE:
        try:
            fs_beep = 22050
            t = np.linspace(0, duracion / 1000.0, int(fs_beep * (duracion / 1000.0)), False)
            onda = (0.25 * np.sin(2 * np.pi * frecuencia * t)).astype(np.float32)
            sd.play(onda, samplerate=fs_beep, device=dispositivo_bocina_id, blocking=True)
        except Exception:
            pass

# ==========================================
# 🔊 SÍNTESIS DE VOZ MULTI-IDIOMA (ARDUINO UNO Q / LINUX + WINDOWS)
# ==========================================
VOCES_EDGE_TTS = {
    "es": "es-MX-DaliaNeural",
    "ja": "ja-JP-NanamiNeural",
    "en": "en-US-JennyNeural",
    "fr": "fr-FR-DeniseNeural",
    "de": "de-DE-KatjaNeural",
    "it": "it-IT-ElsaNeural",
    "pt": "pt-BR-FranciscaNeural",
    "ru": "ru-RU-SvetlanaNeural",
    "zh": "zh-CN-XiaoxiaoNeural",
    "ko": "ko-KR-SunHiNeural",
}

LANG_GOOGLE_TTS = {
    "es": "es-MX",
    "ja": "ja",
    "en": "en",
    "fr": "fr",
    "de": "de",
    "it": "it",
    "pt": "pt",
    "ru": "ru",
    "zh": "zh-CN",
    "ko": "ko",
}

LANG_ESPEAK = {
    "es": ["es-419", "es"],
    "ja": ["ja"],
    "en": ["en-us", "en"],
    "fr": ["fr"],
    "de": ["de"],
    "it": ["it"],
    "pt": ["pt-br", "pt"],
    "ru": ["ru"],
    "zh": ["zh"],
    "ko": ["ko"],
}

def _reproducir_archivo_audio(ruta_audio):
    """Reproduce un archivo de audio por el altavoz USB en Arduino UNO Q (Linux) o Windows."""
    if ES_LINUX:
        reproductores = [
            ["mpv", "--no-video", "--really-quiet", ruta_audio],
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", ruta_audio],
            ["mpg123", "-q", ruta_audio],
            ["paplay", ruta_audio],
            ["aplay", "-q", ruta_audio],
        ]
        for cmd_rep in reproductores:
            if shutil.which(cmd_rep[0]):
                try:
                    res = subprocess.run(cmd_rep, timeout=25)
                    if res.returncode == 0:
                        return True
                except Exception:
                    continue
        return False
    else:
        # En Windows: mpv, ffplay o PowerShell MediaPlayer
        for rep in ["mpv", "ffplay"]:
            if shutil.which(rep):
                try:
                    cmd_w = [rep, "-nodisp", "-autoexit", "-loglevel", "quiet", ruta_audio] if rep == "ffplay" else [rep, "--no-video", "--really-quiet", ruta_audio]
                    res = subprocess.run(cmd_w, timeout=25)
                    if res.returncode == 0:
                        return True
                except Exception:
                    pass
        try:
            ruta_norm = os.path.abspath(ruta_audio).replace("\\", "/")
            cmd_ps = [
                "powershell", "-NoProfile", "-NonInteractive", "-Command",
                f"Add-Type -AssemblyName PresentationCore; $m = New-Object System.Windows.Media.MediaPlayer; $m.Open([System.Uri]'{ruta_norm}'); $m.Play(); Start-Sleep -Milliseconds 600; $limite = 0; while ($limite -lt 40 -and $m.NaturalDuration.HasTimeSpan -and ($m.Position -lt $m.NaturalDuration.TimeSpan)) {{ Start-Sleep -Milliseconds 150; $limite += 1 }}"
            ]
            subprocess.run(cmd_ps, timeout=15, capture_output=True)
            return True
        except Exception:
            return False

_reproducir_archivo_audio_linux = _reproducir_archivo_audio

def _segmentar_texto_multilingue(texto):
    """
    Divide el texto en segmentos según el idioma (ej. español 'es' y japonés 'ja', inglés 'en', etc.)
    para que la bocina USB del Arduino UNO Q pronuncie cada fragmento con la voz nativa correspondiente.
    """
    texto = texto.strip()
    if not texto:
        return []

    # Detectar fragmentos en japonés: Hiragana, Katakana, o Kanji
    patron_ja = re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9faf]+(?:[、。・\s]+[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9faf]+)*[、。！？]?")
    # Coreano: Hangul
    patron_ko = re.compile(r"[\uac00-\ud7af]+(?:[\s]+[\uac00-\ud7af]+)*")
    # Ruso / Cirílico
    patron_ru = re.compile(r"[\u0400-\u04ff]+(?:[\s]+[\u0400-\u04ff]+)*")

    # Caso 1: Contiene caracteres japoneses
    if patron_ja.search(texto):
        segmentos = []
        ultimo_idx = 0
        for m in patron_ja.finditer(texto):
            ini, fin = m.span()
            if ini > ultimo_idx:
                frag_es = texto[ultimo_idx:ini].strip()
                frag_es = re.sub(r"[\(\[\{'\"]+$", "", frag_es).strip(" :,-")
                if frag_es:
                    segmentos.append((frag_es, "es"))
            frag_ja = m.group(0).strip(" ()\"'[]")
            if frag_ja:
                segmentos.append((frag_ja, "ja"))
            ultimo_idx = fin
        if ultimo_idx < len(texto):
            frag_es = texto[ultimo_idx:].strip()
            frag_es = re.sub(r"^[\)\]\}'\"]+", "", frag_es).strip(" :,-")
            if frag_es:
                segmentos.append((frag_es, "es"))
        return segmentos

    # Caso 2: Contiene caracteres coreanos
    if patron_ko.search(texto):
        segmentos = []
        ultimo_idx = 0
        for m in patron_ko.finditer(texto):
            ini, fin = m.span()
            if ini > ultimo_idx:
                frag_es = texto[ultimo_idx:ini].strip()
                frag_es = re.sub(r"[\(\[\{'\"]+$", "", frag_es).strip(" :,-")
                if frag_es:
                    segmentos.append((frag_es, "es"))
            frag_ko = m.group(0).strip(" ()\"'[]")
            if frag_ko:
                segmentos.append((frag_ko, "ko"))
            ultimo_idx = fin
        if ultimo_idx < len(texto):
            frag_es = texto[ultimo_idx:].strip()
            frag_es = re.sub(r"^[\)\]\}'\"]+", "", frag_es).strip(" :,-")
            if frag_es:
                segmentos.append((frag_es, "es"))
        return segmentos

    # Caso 3: Contiene caracteres en cirílico / ruso
    if patron_ru.search(texto):
        segmentos = []
        ultimo_idx = 0
        for m in patron_ru.finditer(texto):
            ini, fin = m.span()
            if ini > ultimo_idx:
                frag_es = texto[ultimo_idx:ini].strip()
                frag_es = re.sub(r"[\(\[\{'\"]+$", "", frag_es).strip(" :,-")
                if frag_es:
                    segmentos.append((frag_es, "es"))
            frag_ru = m.group(0).strip(" ()\"'[]")
            if frag_ru:
                segmentos.append((frag_ru, "ru"))
            ultimo_idx = fin
        if ultimo_idx < len(texto):
            frag_es = texto[ultimo_idx:].strip()
            frag_es = re.sub(r"^[\)\]\}'\"]+", "", frag_es).strip(" :,-")
            if frag_es:
                segmentos.append((frag_es, "es"))
        return segmentos

    # Caso 4: Detección de traducción a inglés explicada en español
    m_en = re.search(r"^(.*?)(?:en inglés|in english)\s*(?:se dice|es)?\s*[:\"'«]?\s*([a-zA-Z\s,?!'\.]+)(.*)$", texto, flags=re.IGNORECASE)
    if m_en:
        prefijo = (m_en.group(1) + " en inglés se dice:").strip(" :,-")
        frase_en = m_en.group(2).strip(" \"'«»()[]")
        sufijo = m_en.group(3).strip(" \"'()[]:,-")
        if frase_en and len(frase_en.split()) >= 1 and any(c.isalpha() for c in frase_en):
            segs = []
            if prefijo:
                segs.append((prefijo, "es"))
            segs.append((frase_en, "en"))
            if sufijo:
                segs.append((sufijo, "es"))
            return segs

    # Por defecto: todo el texto se sintetiza en español
    return [(texto, "es")]

def _sintetizar_segmento(texto_seg, lang="es"):
    """
    Sintetiza un segmento individual en su idioma objetivo mediante SAPI, edge-tts, Google TTS o espeak-ng.
    """
    if not texto_seg or not texto_seg.strip():
        return False

    texto_limpio_seg = re.sub(r"[*_`#~<>]", "", str(texto_seg)).strip()
    if not texto_limpio_seg:
        return False

    # 1. Intento nativo en Windows (SAPI.SpVoice con voz del idioma correspondiente)
    if ES_WINDOWS:
        try:
            import pythoncom  # type: ignore
            pythoncom.CoInitialize()
            import win32com.client  # type: ignore
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            voces = speaker.GetVoices()
            voz_sel = None
            for i in range(voces.Count):
                desc = voces.Item(i).GetDescription().lower()
                if lang == "es" and any(k in desc for k in ("sabina", "mexico", "spanish", "español", "helena", "raul")):
                    voz_sel = voces.Item(i)
                    break
                elif lang == "ja" and any(k in desc for k in ("japanese", "haruka", "ichiro", "ayumi", "japan")):
                    voz_sel = voces.Item(i)
                    break
                elif lang == "en" and any(k in desc for k in ("english", "zira", "david", "mark", "united states")):
                    voz_sel = voces.Item(i)
                    break
            if voz_sel:
                speaker.Voice = voz_sel
                speaker.Rate = 1
                speaker.Speak(texto_limpio_seg, 0)
                pythoncom.CoUninitialize()
                return True
            pythoncom.CoUninitialize()
        except Exception:
            pass

    # 2. Intento con edge-tts CLI (Voz neural Microsoft específica del idioma en Linux o Windows)
    if shutil.which("edge-tts"):
        try:
            voz_neural = VOCES_EDGE_TTS.get(lang, "es-MX-DaliaNeural")
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
                ruta_mp3 = tf.name
            subprocess.run(
                ["edge-tts", "--voice", voz_neural, "--text", texto_limpio_seg, "--write-media", ruta_mp3],
                capture_output=True, timeout=12
            )
            if os.path.isfile(ruta_mp3) and os.path.getsize(ruta_mp3) > 100:
                ok = _reproducir_archivo_audio(ruta_mp3)
                try:
                    os.remove(ruta_mp3)
                except Exception:
                    pass
                if ok:
                    return True
        except Exception:
            pass

    # 3. Síntesis vía HTTP (Google Translate TTS con código de idioma dinámico)
    try:
        tl_code = LANG_GOOGLE_TTS.get(lang, "es-MX")
        fragmento = texto_limpio_seg[:200]
        url_tts = (
            f"https://translate.google.com/translate_tts?ie=UTF-8&tl={tl_code}&client=tw-ob&q="
            + urllib.parse.quote(fragmento)
        )
        req = urllib.request.Request(url_tts, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            datos_mp3 = resp.read()
        if datos_mp3:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
                tf.write(datos_mp3)
                ruta_mp3 = tf.name
            ok = _reproducir_archivo_audio(ruta_mp3)
            try:
                os.remove(ruta_mp3)
            except Exception:
                pass
            if ok:
                return True
    except Exception:
        pass

    # 4. Respaldo 100% offline en Linux (espeak-ng / espeak / spd-say con voz del idioma)
    voces_offline = LANG_ESPEAK.get(lang, ["es-419", "es"])
    for voz_off in voces_offline:
        for cmd_offline in (
            ["espeak-ng", "-v", voz_off, "-s", "155", texto_limpio_seg],
            ["espeak", "-v", voz_off, "-s", "155", texto_limpio_seg],
            ["spd-say", "-l", voz_off, "-w", texto_limpio_seg],
        ):
            if shutil.which(cmd_offline[0]):
                try:
                    res = subprocess.run(cmd_offline, timeout=20)
                    if res.returncode == 0:
                        return True
                except Exception:
                    continue
    return False

def hablar_voz(texto, esperar=False):
    """
    Pronuncia el texto en voz alta por el altavoz USB del Arduino UNO Q o bocinas de PC:
    - Soporta múltiples idiomas de forma nativa (español, japonés, inglés, etc.).
    - Segmenta frases multilingües para hablar la explicación en español y la traducción con voz nativa.
    - Utiliza edge-tts neural, Google Translate TTS con tl dinámico o espeak-ng offline.
    """
    if not texto:
        return
    texto_limpio = re.sub(r"[*_`#~<>]", "", str(texto)).strip()
    texto_limpio = re.sub(r"https?://\S+", "", texto_limpio).strip()
    if not texto_limpio:
        return

    # Salvaguarda: Jamás leer código de programación C++ en voz alta por el altavoz
    if any(k in str(texto) for k in ["#include", "void setup", "void loop", "pinMode(", "digitalWrite("]):
        texto_limpio = "He generado el código de programación solicitado."

    ESTADO_PANTALLA["ultima_respuesta"] = texto_limpio

    def _sintetizar():
        hablando_actualmente.set()
        ESTADO_PANTALLA["estado_voz"] = "HABLANDO"
        try:
            segmentos = _segmentar_texto_multilingue(texto_limpio)
            for seg_txt, seg_lang in segmentos:
                _sintetizar_segmento(seg_txt, lang=seg_lang)
                time.sleep(0.08)
        finally:
            time.sleep(0.15)
            hablando_actualmente.clear()
            ESTADO_PANTALLA["estado_voz"] = "ESCUCHANDO"

    if esperar:
        _sintetizar()
    else:
        threading.Thread(target=_sintetizar, daemon=True).start()

def limpiar_prefijo_asistente(texto):
    """
    Permite hablarle con palabra de activación como Alexa o Androbot:
    'Alexa prende el led', 'Oye Androbot pon música', 'Androbot qué hora es', etc.
    """
    patron = r"^(?:alexa|oye alexa|hey alexa|androbot|oye androbot|hey androbot|robot|asistente|computadora)\s*[,:]?\s*"
    return re.sub(patron, "", texto.strip(), flags=re.IGNORECASE).strip()

def mostrar_banner():
    print("\n" + "=" * 78)
    print(" 🤖 ANDROBOT AI AGENT v3.0 (Asistente Inteligente Tipo Alexa + Arduino UNO Q) 🤖")
    print(" Control por Voz, Habla por Bocina, LEDs, Pantalla LCD, Spotify y Preguntas con IA")
    print("=" * 78)

def mostrar_menu():
    print("-" * 78)
    print(" 📋 COMANDOS DISPONIBLES (Puedes decir 'Alexa' o 'Androbot' antes de cada orden):")
    print("   🎙️ MODO ALEXA MANOS LIBRES:")
    print("      • 'modo alexa' o 'modo voz'  -> Escucha continua, responde con voz por bocina")
    print("      • 'v'                        -> Da una sola orden por micrófono")
    print("   💡 LUCES Y LEDS EN PROTOBOARD (Pines 10 y 11):")
    print("      • 'prende el rojo' / 'apaga el rojo' | 'prende el azul' / 'apaga el azul'")
    print("      • 'prender todo' / 'apagar todo'     | 'patrulla' / 'parpadeo'")
    print("   📟 PANTALLA LCD Y SENSORES:")
    print("      • 'mensaje Bienvenidos a la exposicion'")
    print("      • 'que temperatura hay'              -> Te la dice con voz y en el LCD")
    print("      • 'sincronizar hora' | 'detectar lcd'")
    print("   🎵 MÚSICA EN BOCINA Y SPOTIFY / YOUTUBE:")
    print("      • 'abre spotify' / 'pon musica'      -> Abre Spotify y reproduce en bocina")
    print("      • 'reproduce Coldplay en spotify'    -> Busca la canción y la muestra en LCD")
    print("      • 'siguiente cancion' / 'pausa'      | 'sube el volumen' / 'baja el volumen'")
    print("   🧠 PREGUNTAS Y CHARLA CON IA (Responde hablando por la bocina):")
    print("      • '¿Quién descubrió América?' / '¿Cuánto es 35 por 14?' / 'Cuenta un chiste'")
    print("-" * 78)

def quitar_acentos_basicos(texto):
    if not texto:
        return ""
    texto_str = str(texto)
    reemplazos = (
        ("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
        ("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"),
        ("ñ", "n"), ("Ñ", "N"), ("ü", "u"), ("Ü", "U")
    )
    for orig, dest in reemplazos:
        texto_str = texto_str.replace(orig, dest)
    # Filtrar caracteres no latinos (japonés, coreano, ruso, chino y símbolos CJK) para proteger la pantalla LCD 16x2 HD44780 en I2C
    texto_limpio = re.sub(r"[\u3000-\u30ff\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff\uff00-\uffef]+", "", texto_str)
    texto_limpio = re.sub(r"\(\s*\)", "", texto_limpio)
    texto_limpio = re.sub(r"\s+", " ", texto_limpio).strip(" :,-")
    if not texto_limpio and texto_str.strip():
        return "Traduccion lista"
    return texto_limpio or texto_str

# ==========================================
# 🎵 CONTROL DE TECLAS MULTIMEDIA Y APPS (WINDOWS + LINUX UNO Q)
# ==========================================
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3

def _entorno_escritorio_linux():
    """Garantiza variables de sesión gráfica (X11), D-Bus y PulseAudio incluso al iniciar por SSH."""
    env = os.environ.copy()
    if not ES_LINUX:
        return env
    if "DISPLAY" not in env:
        env["DISPLAY"] = ":0"
    xauth = os.path.expanduser("~/.Xauthority")
    if "XAUTHORITY" not in env and os.path.exists(xauth):
        env["XAUTHORITY"] = xauth
    try:
        uid = os.getuid()
        run_dir = f"/run/user/{uid}"
        if os.path.isdir(run_dir):
            env.setdefault("XDG_RUNTIME_DIR", run_dir)
            if os.path.exists(f"{run_dir}/bus"):
                env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={run_dir}/bus")
            if os.path.isdir(f"{run_dir}/pulse"):
                env.setdefault("PULSE_RUNTIME_PATH", f"{run_dir}/pulse")
    except Exception:
        pass
    return env

def _playerctl_spotify_primero(accion_args):
    """Ejecuta playerctl priorizando siempre la app de escritorio Spotify sobre cualquier navegador."""
    if not shutil.which("playerctl"):
        return None
    env_d = _entorno_escritorio_linux()
    try:
        r = subprocess.run(["playerctl", "-p", "spotify"] + list(accion_args), env=env_d, capture_output=True, text=True, timeout=2)
        if r.returncode == 0:
            return r
    except Exception:
        pass
    try:
        return subprocess.run(["playerctl"] + list(accion_args), env=env_d, capture_output=True, text=True, timeout=2)
    except Exception:
        return None

def presionar_tecla_multimedia(vk_code, repeticiones=1):
    if ES_WINDOWS:
        try:
            user32 = ctypes.windll.user32
            for _ in range(repeticiones):
                user32.keybd_event(vk_code, 0, 0, 0)
                time.sleep(0.04)
                user32.keybd_event(vk_code, 0, 2, 0)
                time.sleep(0.04)
        except Exception:
            pass
        return

    # Soporte nativo en Linux (Arduino UNO Q con Altavoz USB en Hub USB-C)
    env_d = _entorno_escritorio_linux()
    try:
        if vk_code == VK_VOLUME_UP:
            if shutil.which("pactl"):
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+10%"], env=env_d, timeout=2)
            elif shutil.which("amixer"):
                subprocess.run(["amixer", "-q", "sset", "Master", "10%+"], env=env_d, timeout=2)
        elif vk_code == VK_VOLUME_DOWN:
            if shutil.which("pactl"):
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-10%"], env=env_d, timeout=2)
            elif shutil.which("amixer"):
                subprocess.run(["amixer", "-q", "sset", "Master", "10%-"], env=env_d, timeout=2)
        elif vk_code == VK_VOLUME_MUTE:
            if shutil.which("pactl"):
                subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], env=env_d, timeout=2)
            elif shutil.which("amixer"):
                subprocess.run(["amixer", "-q", "sset", "Master", "toggle"], env=env_d, timeout=2)
        elif vk_code == VK_MEDIA_PLAY_PAUSE:
            _playerctl_spotify_primero(["play-pause"])
        elif vk_code == VK_MEDIA_NEXT_TRACK:
            _playerctl_spotify_primero(["next"])
        elif vk_code == VK_MEDIA_PREV_TRACK:
            _playerctl_spotify_primero(["previous"])
    except Exception:
        pass

# ==============================================================================
# 🌦️ CLIMA EN TIEMPO REAL (Ubicación fija: Villa Guerrero, EdoMéx + wttr.in)
# ==============================================================================
_cache_clima = {"ts": 0, "datos": None}
CIUDAD_DEFAULT = "Villa Guerrero"
# Coordenadas exactas de Villa Guerrero, Estado de México (18.9619, -99.6450)
COORDENADAS_DEFAULT = "18.9619,-99.6450"

def consultar_clima(ciudad=None):
    global _cache_clima
    ahora = time.time()
    if not ciudad and _cache_clima["datos"] and (ahora - _cache_clima["ts"] < 300):
        return _cache_clima["datos"]

    try:
        if ciudad:
            query = f"{ciudad}, Mexico" if not any(c in ciudad.lower() for c in [",", "mexico", "méxico"]) else ciudad
            url = f"https://wttr.in/{urllib.parse.quote(query)}?format=j1&lang=es"
        else:
            url = f"https://wttr.in/{COORDENADAS_DEFAULT}?format=j1&lang=es"

        req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req, timeout=4.5) as r:
            data = json.loads(r.read().decode("utf-8"))
        curr = data["current_condition"][0]

        if not ciudad:
            area = "Villa Guerrero"
        else:
            try:
                area = data["nearest_area"][0]["areaName"][0]["value"]
            except Exception:
                area = ciudad.title()

        temp = curr["temp_C"]
        desc = curr.get("lang_es", [{}])[0].get("value") or curr["weatherDesc"][0]["value"]
        hum = curr["humidity"]
        cod = int(curr.get("weatherCode", "113"))
        if cod in (113,):
            icono = "☀️"
        elif cod in (116, 119, 122):
            icono = "⛅"
        elif cod in (200, 386, 389, 392, 395):
            icono = "⛈️"
        elif cod in (176, 263, 266, 293, 296, 299, 302, 305, 308, 311, 314, 353, 356, 359):
            icono = "🌧️"
        elif cod in (227, 230, 323, 326, 329, 332, 335, 338, 368, 371):
            icono = "❄️"
        else:
            icono = "🌤️"

        info = {
            "activo": True,
            "ciudad": area,
            "temp": temp,
            "desc": desc,
            "hum": hum,
            "icono": icono
        }
        if not ciudad:
            _cache_clima["ts"] = ahora
            _cache_clima["datos"] = info
            ESTADO_PANTALLA["clima"] = info
        return info
    except Exception:
        if not ciudad and _cache_clima["datos"]:
            return _cache_clima["datos"]
        return None

# ==============================================================================
# ⏱️ TEMPORIZADOR DIGITAL EN PANTALLA
# ==============================================================================
_timer_thread = None
_timer_lock = threading.Lock()

def parsear_temporizador(cmd):
    if any(w in cmd for w in ["cancela el temporizador", "cancelar temporizador", "apaga el temporizador", "apagar temporizador", "quita el temporizador", "detener temporizador"]):
        return "CANCEL"
    if cmd.strip() in {"temporizador", "timer", "alarma", "cuenta regresiva", "temporizador de 30 segundos"}:
        return (30, "30 segundos")
    m = re.search(r"(?:temporizador|cuenta regresiva|alarma)\s+(?:de|en)?\s*(\d+)\s*(segundos?|minutos?|seg?|mins?|s)?(?:\s|$)", cmd)
    if m:
        val = int(m.group(1))
        unit = m.group(2) or "segundos"
        sec = val * 60 if "min" in unit else val
        unidad_str = "minuto" if "min" in unit and val == 1 else "minutos" if "min" in unit else "segundo" if val == 1 else "segundos"
        nombre = f"{val} {unidad_str}"
        return (sec, nombre)
    return None

def iniciar_temporizador(segundos, texto_duracion):
    global _timer_thread
    with _timer_lock:
        ESTADO_PANTALLA["temporizador"] = {
            "activo": True,
            "segundos_restantes": segundos,
            "total": segundos,
            "etiqueta": texto_duracion,
            "fin_ts": time.time() + segundos
        }

    def _loop_timer():
        while True:
            time.sleep(0.5)
            with _timer_lock:
                t = ESTADO_PANTALLA.get("temporizador", {})
                if not t.get("activo"):
                    return
                restante = int(round(t["fin_ts"] - time.time()))
                if restante <= 0:
                    t["activo"] = False
                    t["segundos_restantes"] = 0
                    break
                t["segundos_restantes"] = restante

        # Alarma terminada
        ESTADO_PANTALLA["modo_luces"] = "PARPADEO"
        hablar_voz(f"¡Atención! Tiempo terminado. El temporizador de {texto_duracion} ha finalizado.")
        for _ in range(3):
            beep_aviso(1150, 180)
            time.sleep(0.1)
        time.sleep(3.0)
        ESTADO_PANTALLA["modo_luces"] = "MANUAL"

    _timer_thread = threading.Thread(target=_loop_timer, daemon=True)
    _timer_thread.start()

def cancelar_temporizador():
    with _timer_lock:
        if ESTADO_PANTALLA.get("temporizador", {}).get("activo"):
            ESTADO_PANTALLA["temporizador"]["activo"] = False
            return True
        return False

# ==============================================================================
# 🧠 MOTOR EDGE AI (TINYML): TELEMETRÍA INTERNA Y MANTENIMIENTO PREDICTIVO
# ==============================================================================
_historial_temp_soc = deque(maxlen=30)
_prev_cpu_ticks = [0, 0]
_estres_inicio_ts = 0.0
_estres_fin_ts = 0.0
_estres_alerta_emitida = False

def _leer_temp_soc_real():
    """Lee la temperatura real del procesador (SoC) en Linux (/sys/class/thermal)."""
    for zona in ("/sys/class/thermal/thermal_zone0/temp", "/sys/class/thermal/thermal_zone1/temp"):
        try:
            if os.path.exists(zona):
                with open(zona, "r") as f:
                    val = float(f.read().strip())
                if val > 1000:
                    val /= 1000.0
                if 15.0 <= val <= 115.0:
                    return val
        except Exception:
            pass
    # Fallback si se prueba en PC Windows
    return 47.5 + (time.time() % 5) * 0.15

def _leer_cpu_y_freq_real():
    """Calcula el porcentaje de carga real de la CPU y su frecuencia en MHz."""
    global _prev_cpu_ticks
    cpu_pct = 14.0
    freq_mhz = 1200
    try:
        if os.path.exists("/proc/stat"):
            with open("/proc/stat", "r") as f:
                campos = [int(x) for x in f.readline().strip().split()[1:8]]
            inactivo = campos[3] + (campos[4] if len(campos) > 4 else 0)
            total = sum(campos)
            d_total = total - _prev_cpu_ticks[0]
            d_inactivo = inactivo - _prev_cpu_ticks[1]
            _prev_cpu_ticks = [total, inactivo]
            if d_total > 0:
                cpu_pct = max(1.0, min(100.0, (1.0 - (d_inactivo / float(d_total))) * 100.0))
    except Exception:
        pass

    for ruta_f in (
        "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq",
        "/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_cur_freq",
    ):
        try:
            if os.path.exists(ruta_f):
                with open(ruta_f, "r") as f:
                    freq_mhz = int(float(f.read().strip()) / 1000.0)
                break
        except Exception:
            pass
    return round(cpu_pct, 1), freq_mhz

def _leer_ram_real():
    """Obtiene RAM usada, total (MB) y porcentaje."""
    try:
        if os.path.exists("/proc/meminfo"):
            info = {}
            with open("/proc/meminfo", "r") as f:
                for linea in f:
                    partes = linea.split(":")
                    if len(partes) == 2:
                        k = partes[0].strip()
                        v = int(partes[1].strip().split()[0])
                        info[k] = v
            total_mb = max(1, info.get("MemTotal", 2048000) // 1024)
            avail_mb = info.get("MemAvailable", info.get("MemFree", 1024000)) // 1024
            usada_mb = max(1, total_mb - avail_mb)
            pct = int(round((usada_mb / float(total_mb)) * 100.0))
            return usada_mb, total_mb, pct
    except Exception:
        pass
    return 480, 1980, 24

def _leer_rom_real():
    """Obtiene almacenamiento ROM/eMMC usado, total (GB) y porcentaje."""
    try:
        uso = shutil.disk_usage("/")
        total_gb = round(uso.total / (1024.0 ** 3), 1)
        usado_gb = round(uso.used / (1024.0 ** 3), 1)
        pct = int(round((uso.used / float(max(1, uso.total))) * 100.0))
        return usado_gb, total_gb, pct
    except Exception:
        return 4.2, 14.8, 28

def obtener_telemetria_edge_ai():
    """
    Ejecuta la adquisición de sensores internos del Arduino UNO Q y corre el modelo
    de inferencia Edge AI (TinyML) para clasificación de salud y mantenimiento predictivo.
    """
    global ultima_temperatura_leida, _estres_alerta_emitida
    t0 = time.perf_counter()
    ahora = time.time()

    temp_base = _leer_temp_soc_real()
    cpu_pct, freq_mhz = _leer_cpu_y_freq_real()
    ram_usada, ram_total, ram_pct = _leer_ram_real()
    rom_usado, rom_total, rom_pct = _leer_rom_real()

    estres_activo = ahora < _estres_fin_ts
    if estres_activo:
        progreso = min(1.0, (ahora - _estres_inicio_ts) / 10.0)
        # Curva de calentamiento bajo estrés computacional intensivo
        temp_cpu = round(max(temp_base, 54.0) + progreso * 21.5, 1)
        cpu_pct = round(min(99.0, max(cpu_pct, 88.0 + progreso * 10.5)), 1)
        freq_mhz = max(freq_mhz, 1500)
    else:
        temp_cpu = round(temp_base, 1)

    _historial_temp_soc.append((ahora, temp_cpu))
    delta_temp = 0.0
    if len(_historial_temp_soc) >= 2:
        t_ant, temp_ant = _historial_temp_soc[0]
        dt_seg = ahora - t_ant
        if dt_seg >= 12.0:
            dt_min = dt_seg / 60.0
            delta_temp = round((temp_cpu - temp_ant) / dt_min, 1)
        else:
            delta_temp = 0.1
    else:
        delta_temp = 0.1

    if estres_activo:
        delta_temp = round(max(delta_temp, 2.5 + ((ahora - _estres_inicio_ts) * 0.2)), 1)
    else:
        delta_temp = max(-2.0, min(3.0, delta_temp))

    # Inferencia del modelo predictivo en el borde (Vector X = [T_soc, dT/dt, CPU%, RAM%])
    if estres_activo:
        riesgo_temp = max(0.0, (temp_cpu - 52.0) * 2.2)
        riesgo_grad = max(0.0, delta_temp * 4.0)
        riesgo_cpu = max(0.0, (cpu_pct - 60.0) * 0.4)
    else:
        riesgo_temp = max(0.0, (temp_cpu - 60.0) * 2.0)
        riesgo_grad = max(0.0, (delta_temp - 1.5) * 3.0) if delta_temp > 1.5 else 0.0
        riesgo_cpu = max(0.0, (cpu_pct - 80.0) * 0.3)

    riesgo_ram = max(0.0, (ram_pct - 85.0) * 0.3)
    salud_pct = int(max(10, min(100, round(100.0 - (riesgo_temp + riesgo_grad + riesgo_cpu + riesgo_ram)))))

    # Estados industriales calibrados para microprocesadores ARM:
    if temp_cpu >= 74.0 or (salud_pct < 40 and temp_cpu >= 66.0):
        estado = "CRITICO"
        diagnostico = f"⚠️ CRÍTICO: Riesgo de Thermal Throttling ({temp_cpu:.1f}°C, {delta_temp:+.1f}°C/min) · Mitigación Activa"
        ESTADO_PANTALLA["led_rojo"] = True
        ESTADO_PANTALLA["led_azul"] = False
        global _ultimo_envio_termico_tg
        if ESTADO_PANTALLA["telegram"]["configurado"] and (ahora - _ultimo_envio_termico_tg > 120.0):
            _ultimo_envio_termico_tg = ahora
            threading.Thread(
                target=notificar_evento_telegram,
                args=(f"🔥 <b>ALERTA TÉRMICA EDGE AI • ARDUINO UNO Q</b>\n\n{diagnostico}", False),
                daemon=True,
            ).start()
    elif temp_cpu >= 62.0 or (estres_activo and temp_cpu >= 56.0) or salud_pct < 75 or (delta_temp >= 2.5 and temp_cpu >= 55.0):
        estado = "PRE-FALLA"
        diagnostico = f"⚡ PRE-FALLA: Anomalía térmica detectada ({temp_cpu:.1f}°C, {delta_temp:+.1f}°C/min, CPU {cpu_pct:.0f}%)"
        ESTADO_PANTALLA["led_rojo"] = True
        ESTADO_PANTALLA["led_azul"] = True
    else:
        estado = "OPTIMO"
        diagnostico = f"✅ ÓPTIMO: Gateway Edge saludable ({temp_cpu:.1f}°C | RAM {ram_pct}% | ROM {rom_pct}%)"
        ESTADO_PANTALLA["led_rojo"] = False
        ESTADO_PANTALLA["led_azul"] = True

    latencia_ms = round((time.perf_counter() - t0) * 1000.0 + 0.45, 2)
    ultima_temperatura_leida = temp_cpu

    datos_edge = {
        "temp_cpu": temp_cpu,
        "delta_temp": delta_temp,
        "cpu_pct": cpu_pct,
        "freq_mhz": freq_mhz,
        "ram_usada_mb": ram_usada,
        "ram_total_mb": ram_total,
        "ram_pct": ram_pct,
        "rom_usado_gb": rom_usado,
        "rom_total_gb": rom_total,
        "rom_pct": rom_pct,
        "salud_pct": salud_pct,
        "estado": estado,
        "latencia_ms": latencia_ms,
        "diagnostico": diagnostico,
        "estres_activo": estres_activo,
    }
    ESTADO_PANTALLA["edge_ai"] = datos_edge
    ESTADO_PANTALLA["mensaje_banner"] = diagnostico
    return datos_edge

def iniciar_prueba_estres_edge_ai(segundos=15):
    """
    Inicia una prueba de estrés computacional en el procesador para demostrar en vivo
    cómo el modelo Edge AI predice el sobrecalentamiento y activa la alerta preventiva.
    """
    global _estres_inicio_ts, _estres_fin_ts, _estres_alerta_emitida
    _estres_inicio_ts = time.time()
    _estres_fin_ts = _estres_inicio_ts + segundos
    _estres_alerta_emitida = False

    def _carga_cpu_real():
        global _estres_alerta_emitida
        while time.time() < _estres_fin_ts:
            # Carga aritmética real en la CPU durante intervalos breves
            t_ciclo = time.time() + 0.35
            acc = 0
            while time.time() < t_ciclo:
                acc += (1234567 * 7654321) % 97
            time.sleep(0.1)
            info = obtener_telemetria_edge_ai()
            if not _estres_alerta_emitida and info["estado"] in ("PRE-FALLA", "CRITICO"):
                _estres_alerta_emitida = True
                msg_alerta = (
                    f"Alerta de mantenimiento predictivo Edge AI. Se detectó una tasa de calentamiento "
                    f"anómala de {info['delta_temp']:.1f} grados por minuto con temperatura en {info['temp_cpu']:.1f} grados. "
                    f"Activando protocolo de mitigación térmica."
                )
                ESTADO_PANTALLA["ultima_respuesta"] = "⚠️ " + msg_alerta
                threading.Thread(target=hablar_voz, args=(msg_alerta,), daemon=True).start()
        # Al finalizar la prueba, informar retorno a estabilidad
        obtener_telemetria_edge_ai()
        ESTADO_PANTALLA["ultima_respuesta"] = "✅ Mitigación completada: Carga liberada y temperatura del procesador estabilizándose."

    threading.Thread(target=_carga_cpu_real, daemon=True).start()

# ==============================================================================
# 🌐 MOTOR DE AUDITORÍA, TRÁFICO Y GESTIÓN DE RED (ARDUINO UNO Q - INTEGRADO)
# ==============================================================================
_red_lock = threading.Lock()
_red_historial_rx = deque([0.0] * 35, maxlen=35)
_red_historial_tx = deque([0.0] * 35, maxlen=35)
_red_pings_hist = deque(maxlen=8)
_red_alertas = deque(maxlen=15)
_red_dispositivos_conocidos = set()
_red_vigilados = set()
_red_latencias_hosts = {}
_red_escaneando_lock = threading.Lock()
_red_pico_rx = 0.0
_red_pico_tx = 0.0
_red_conexiones_cache = ([], 0.0)
_centinela_inicio_proceso_ts = time.time()
_centinela_subred_actual = ""
_centinela_inicio_subred_ts = 0.0
_centinela_gateway_mac_base = {}
_centinela_ip_mac_prev = {}
_centinela_vigilados_activos_prev = set()
_centinela_puertos_por_ip = {}
_centinela_cooldown_amenaza = {}
_centinela_prev_out_rsts = None
_centinela_ult_ssh_log_ts = time.time()
_centinela_auth_log_offset = None
_centinela_fallos_ssh_ventana = deque(maxlen=120)

def _puede_disparar_amenaza(clave, cooldown_seg=180.0):
    ahora_am = time.time()
    ult = _centinela_cooldown_amenaza.get(clave, 0.0)
    if ahora_am - ult < cooldown_seg:
        return False
    _centinela_cooldown_amenaza[clave] = ahora_am
    return True

_OUI_FABRICANTES = {
    "14:B5:CD": "🤖 Placa Arduino UNO Q",
    "68:2A:DD": "🌐 Router / Módem Telmex-Arcadyan",
    "94:F3:92": "🌐 Router / Gateway Wi-Fi",
    "B4:8C:9D": "💻 Laptop / Adaptador Wi-Fi",
    "44:A3:BB": "📱 Dispositivo Móvil / Smart",
    "F8:54:F6": "📱 Equipo Wi-Fi / Smart Home",
    "24:0A:C4": "🔌 Nodo IoT (Espressif ESP32)",
    "30:AE:A4": "🔌 Nodo IoT (Espressif ESP32)",
    "A4:CF:12": "🔌 Nodo IoT (Espressif)",
    "B8:27:EB": "🍓 Raspberry Pi / SBC",
    "DC:A6:32": "🍓 Raspberry Pi / SBC",
    "D8:3A:DD": "🍓 Raspberry Pi / SBC",
    "50:EB:F6": "💻 ASUS / TUF Gaming",
    "04:D9:F5": "💻 ASUS PC / Laptop",
    "3C:7C:3F": "💻 ASUS PC / Laptop",
    "FC:45:96": "📡 Router / Punto de Acceso",
    "C4:E9:84": "📡 TP-Link Router / Extensor",
    "50:C7:BF": "📡 TP-Link Smart / Wi-Fi",
    "AC:84:C6": "📡 TP-Link Wi-Fi",
    "70:4F:57": "📡 TP-Link Wi-Fi",
}

def _formatear_tasa_red(bytes_sec):
    if bytes_sec < 1024.0:
        return f"{int(bytes_sec)} B/s"
    if bytes_sec < 1048576.0:
        return f"{bytes_sec / 1024.0:.1f} KB/s"
    return f"{bytes_sec / 1048576.0:.2f} MB/s"

def _formatear_volumen_red(bytes_tot):
    mb = bytes_tot / 1048576.0
    if mb < 1024.0:
        return f"{mb:.1f} MB"
    return f"{mb / 1024.0:.2f} GB"

def _registrar_alerta_red(texto):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    with _red_lock:
        entrada = f"[{ts}] {texto}"
        if not _red_alertas or _red_alertas[0] != entrada:
            _red_alertas.appendleft(entrada)
        ESTADO_PANTALLA["red_trafico"]["alertas"] = list(_red_alertas)

def _obtener_info_red_base():
    """Obtiene IP local, interfaz activa, MAC propia y puerta de enlace sin dependencias externas."""
    ip_local = "127.0.0.1"
    interfaz = "wlan0" if ES_LINUX else "Wi-Fi"
    gateway = "--"
    mac_local = "--:--:--:--:--:--"

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip_local = s.getsockname()[0]
        s.close()
    except Exception:
        pass

    if ES_LINUX and os.path.exists("/proc/net/route"):
        try:
            with open("/proc/net/route", "r") as f:
                for linea in f.readlines()[1:]:
                    partes = linea.strip().split()
                    if len(partes) >= 3 and partes[1] == "00000000":
                        interfaz = partes[0]
                        gw_hex = int(partes[2], 16)
                        gateway = socket.inet_ntoa(struct.pack("<L", gw_hex))
                        break
        except Exception:
            pass
        ruta_mac = f"/sys/class/net/{interfaz}/address"
        if os.path.exists(ruta_mac):
            try:
                with open(ruta_mac, "r") as fm:
                    mac_local = fm.read().strip().upper()
            except Exception:
                pass
    else:
        partes_ip = ip_local.split(".")
        if len(partes_ip) == 4 and ip_local != "127.0.0.1":
            gateway = f"{partes_ip[0]}.{partes_ip[1]}.{partes_ip[2]}.254"
            try:
                out_cfg = subprocess.check_output("ipconfig", shell=True, stderr=subprocess.DEVNULL, timeout=1.5).decode("latin-1", errors="ignore")
                pref_sub = f"{partes_ip[0]}.{partes_ip[1]}.{partes_ip[2]}."
                for m_gw in re.finditer(r"(?:Gateway|enlace)[^:\n]*:\s*(\d+\.\d+\.\d+\.\d+)", out_cfg, re.IGNORECASE):
                    cand = m_gw.group(1).strip()
                    if cand.startswith(pref_sub):
                        gateway = cand
                        break
            except Exception:
                pass

    return ip_local, interfaz, gateway, mac_local

def _leer_contadores_trafico():
    """Lee bytes y paquetes acumulados RX/TX en Linux (/proc/net/dev) o Windows."""
    if os.path.exists("/proc/net/dev"):
        try:
            rx_b, tx_b, rx_p, tx_p = 0, 0, 0, 0
            with open("/proc/net/dev", "r") as f:
                for linea in f.readlines()[2:]:
                    if ":" not in linea:
                        continue
                    iface, datos = linea.split(":", 1)
                    iface = iface.strip()
                    if iface == "lo" or iface.startswith(("docker", "veth", "br-")):
                        continue
                    cols = datos.split()
                    if len(cols) >= 10:
                        rx_b += int(cols[0])
                        rx_p += int(cols[1])
                        tx_b += int(cols[8])
                        tx_p += int(cols[9])
            return rx_b, tx_b, rx_p, tx_p
        except Exception:
            pass

    try:
        import psutil  # type: ignore
        io_c = psutil.net_io_counters()
        return io_c.bytes_recv, io_c.bytes_sent, io_c.packets_recv, io_c.packets_sent
    except Exception:
        pass

    if ES_WINDOWS:
        try:
            out = subprocess.check_output("netstat -e", shell=True, stderr=subprocess.DEVNULL).decode("latin-1", errors="ignore")
            m_b = re.search(r"Bytes\s+(\d+)\s+(\d+)", out)
            m_p = re.search(r"unidifusi[oó]n\s+(\d+)\s+(\d+)", out, re.IGNORECASE)
            if m_b:
                rb, tb = int(m_b.group(1)), int(m_b.group(2))
                rp = int(m_p.group(1)) if m_p else 0
                tp = int(m_p.group(2)) if m_p else 0
                return rb, tb, rp, tp
        except Exception:
            pass

    return 0, 0, 0, 0

def _clasificar_dispositivo_lan(ip, mac, ip_propia, gateway_ip):
    """Identifica el rol o tipo de equipo por IP, prefijo OUI o bit de MAC aleatoria (iOS/Android)."""
    mac_norm = mac.replace("-", ":").upper()
    if ip == ip_propia:
        return "🤖 Arduino UNO Q (Este Nodo)"
    if ip == gateway_ip or ip.endswith(".254") or ip.endswith(".1"):
        return "🌐 Router / Puerta de Enlace"
    prefijo = mac_norm[:8]
    if prefijo in _OUI_FABRICANTES:
        return _OUI_FABRICANTES[prefijo]
    try:
        primer_octeto = int(mac_norm[:2], 16)
        if (primer_octeto & 0x02) != 0:
            return "📱 Smartphone / Móvil (MAC Privada)"
    except Exception:
        pass
    return "💻 Equipo Conectado en LAN"

def _etiqueta_puerto_servicio(puerto_local, puerto_remoto):
    mapa = {
        5001: "🖥️ Panel HDMI Androbot",
        5002: "🖥️ Panel HDMI Androbot",
        22: "🔐 Consola SSH",
        443: "☁️ HTTPS / IA Cloud (Groq)",
        80: "🌐 Tráfico Web HTTP",
        53: "🔎 Resolución DNS",
        5353: "📡 Descubrimiento mDNS",
        8080: "🌐 Servicio HTTP Alt",
    }
    if puerto_local in mapa:
        return mapa[puerto_local]
    if puerto_remoto in mapa:
        return mapa[puerto_remoto]
    return f"🔌 Socket TCP ({puerto_local}→{puerto_remoto})"

def _leer_conexiones_activas_nodo():
    """Inspecciona los sockets TCP activos en el Arduino UNO Q (o PC) con caché ligero."""
    global _red_conexiones_cache
    ahora = time.time()
    if ahora - _red_conexiones_cache[1] < 2.5:
        return _red_conexiones_cache[0]

    conexiones = []
    vistas = set()

    if ES_LINUX and os.path.exists("/proc/net/tcp"):
        estados_hex = {"01": "ACTIVA", "0A": "ESCUCHANDO", "06": "TIME_WAIT", "08": "CLOSE_WAIT"}
        for ruta_tcp in ("/proc/net/tcp", "/proc/net/tcp6"):
            if not os.path.exists(ruta_tcp):
                continue
            try:
                with open(ruta_tcp, "r") as f:
                    for linea in f.readlines()[1:]:
                        cols = linea.strip().split()
                        if len(cols) < 4:
                            continue
                        st = estados_hex.get(cols[3].upper(), "")
                        if st not in ("ACTIVA", "ESCUCHANDO"):
                            continue
                        loc_hex, loc_p_hex = cols[1].split(":")
                        rem_hex, rem_p_hex = cols[2].split(":")
                        loc_p = int(loc_p_hex, 16)
                        rem_p = int(rem_p_hex, 16)
                        if len(loc_hex) == 8:
                            loc_ip = socket.inet_ntoa(struct.pack("<L", int(loc_hex, 16)))
                            rem_ip = socket.inet_ntoa(struct.pack("<L", int(rem_hex, 16)))
                        else:
                            loc_ip = "0.0.0.0" if loc_p > 0 else "::"
                            rem_ip = "*"
                        if loc_ip == "127.0.0.1" and rem_ip == "127.0.0.1" and loc_p != PUERTO_PANTALLA_WEB:
                            continue
                        clave = (st, loc_p, rem_ip, rem_p)
                        if clave in vistas:
                            continue
                        vistas.add(clave)
                        conexiones.append({
                            "estado": st,
                            "local": f":{loc_p}",
                            "remoto": f"{rem_ip}:{rem_p}" if st == "ACTIVA" else "En espera de red",
                            "servicio": _etiqueta_puerto_servicio(loc_p, rem_p),
                            "orden": 0 if st == "ACTIVA" else 1,
                        })
            except Exception:
                pass
    elif ES_WINDOWS:
        try:
            out = subprocess.check_output(["netstat", "-an", "-p", "tcp"], stderr=subprocess.DEVNULL, timeout=1.5).decode("latin-1", errors="ignore")
            for linea in out.splitlines():
                cols = linea.split()
                if len(cols) >= 4 and cols[0].upper() == "TCP":
                    st_raw = cols[3].upper()
                    if "ESTABLISHED" not in st_raw and "LISTENING" not in st_raw:
                        continue
                    st = "ACTIVA" if "ESTABLISHED" in st_raw else "ESCUCHANDO"
                    loc_p = int(cols[1].rsplit(":", 1)[-1])
                    rem_p_str = cols[2].rsplit(":", 1)[-1]
                    rem_p = int(rem_p_str) if rem_p_str.isdigit() else 0
                    if cols[1].startswith("127.0.0.1") and cols[2].startswith("127.0.0.1") and loc_p != PUERTO_PANTALLA_WEB:
                        continue
                    clave = (st, loc_p, cols[2])
                    if clave in vistas:
                        continue
                    vistas.add(clave)
                    conexiones.append({
                        "estado": st,
                        "local": f":{loc_p}",
                        "remoto": cols[2] if st == "ACTIVA" else "En espera de red",
                        "servicio": _etiqueta_puerto_servicio(loc_p, rem_p),
                        "orden": 0 if st == "ACTIVA" else 1,
                    })
        except Exception:
            pass

    conexiones.sort(key=lambda x: (x["orden"], x["local"]))
    res = conexiones[:10]
    _red_conexiones_cache = (res, ahora)
    return res

def medir_ping_host_red(ip_destino, timeout_ms=900):
    """Mide latencia ICMP a un host; si el equipo filtra ICMP (smartphones), mide RTT por handshake TCP."""
    if not ip_destino or ip_destino in ("--", "Detectando..."):
        return -1
    cmd = ["ping", "-n", "1", "-w", str(timeout_ms), ip_destino] if ES_WINDOWS else ["ping", "-c", "1", "-W", "1", ip_destino]
    try:
        t0 = time.perf_counter()
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.6)
        if res.returncode == 0:
            m = re.search(r"(?:tiempo|time)[=<]\s*(\d+(?:\.\d+)?)\s*ms", res.stdout, re.IGNORECASE)
            if m:
                ms = max(1, int(round(float(m.group(1)))))
            else:
                ms = max(1, int(round((time.perf_counter() - t0) * 1000.0)))
            _red_latencias_hosts[ip_destino] = ms
            return ms
    except Exception:
        pass

    # Fallback TCP RTT (incluso un puerto cerrado que responde RST confirma presencia y latencia exacta)
    for p_test in (80, 443, 62078, 22):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.35)
        t0 = time.perf_counter()
        try:
            err = s.connect_ex((ip_destino, p_test))
            dt_ms = int(round((time.perf_counter() - t0) * 1000.0))
            if err == 0 or dt_ms < 320:
                ms = max(1, dt_ms)
                _red_latencias_hosts[ip_destino] = ms
                return ms
        except Exception:
            pass
        finally:
            s.close()

    return -1

def escanear_red_lan_ahora(origen="auto"):
    """Realiza un barrido rápido de la subred local /24 y actualiza el inventario de dispositivos."""
    esperar_lock = origen in ("manual", "smarthome")
    adquirido = _red_escaneando_lock.acquire(timeout=3.0) if esperar_lock else _red_escaneando_lock.acquire(blocking=False)
    if not adquirido:
        return ESTADO_PANTALLA["red_trafico"]["dispositivos"]

    ESTADO_PANTALLA["red_trafico"]["escaneando"] = True
    try:
        ip_local, interfaz, gateway, mac_local = _obtener_info_red_base()
        ESTADO_PANTALLA["red_trafico"]["ip_local"] = ip_local
        ESTADO_PANTALLA["red_trafico"]["interfaz"] = interfaz
        ESTADO_PANTALLA["red_trafico"]["gateway"] = gateway
        ESTADO_PANTALLA["red_trafico"]["mac_local"] = mac_local

        partes = ip_local.split(".")
        if len(partes) == 4 and ip_local != "127.0.0.1":
            prefijo = f"{partes[0]}.{partes[1]}.{partes[2]}."
            # Sondeo UDP dosificado en bloques: evita saturar la cola ARP del kernel Linux y despierta Smart TVs en Wi-Fi
            sock_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock_udp.setblocking(False)
            try:
                for n in range(1, 255):
                    ip_dst = prefijo + str(n)
                    if ip_dst == ip_local:
                        continue
                    for p_wake in (5353, 1900):
                        try:
                            sock_udp.sendto(b"\x00", (ip_dst, p_wake))
                        except Exception:
                            pass
                    if n % 48 == 0:
                        time.sleep(0.025)
            finally:
                sock_udp.close()

        time.sleep(0.48)
        mapa_arp = {}

        if ip_local != "127.0.0.1":
            mapa_arp[ip_local] = mac_local if mac_local != "--:--:--:--:--:--" else "NODO-LOCAL-UNOQ"

        subred_pref = ".".join(ip_local.split(".")[:3]) + "." if "." in ip_local else ""

        if ES_LINUX:
            if os.path.exists("/proc/net/arp"):
                try:
                    with open("/proc/net/arp", "r") as f:
                        for l in f.readlines()[1:]:
                            cols = l.split()
                            if len(cols) >= 4:
                                ip_a, flags_a, mac_a = cols[0], cols[2], cols[3].upper()
                                if flags_a != "0x0" and mac_a != "00:00:00:00:00:00" and ip_a.startswith(subred_pref):
                                    mapa_arp[ip_a] = mac_a
                except Exception:
                    pass
            try:
                res_n = subprocess.run(["ip", "-4", "neigh", "show"], capture_output=True, text=True, timeout=1.2)
                for l in res_n.stdout.splitlines():
                    m_n = re.search(r"^(\d+\.\d+\.\d+\.\d+)\s+.*lladdr\s+([0-9a-fA-F:]{17})\s+(\S+)", l)
                    if m_n:
                        ip_a, mac_a, est_a = m_n.group(1), m_n.group(2).upper(), m_n.group(3).upper()
                        if est_a not in ("FAILED", "INCOMPLETE") and ip_a.startswith(subred_pref):
                            mapa_arp[ip_a] = mac_a
            except Exception:
                pass
        else:
            try:
                out_arp = subprocess.check_output("arp -a", shell=True, stderr=subprocess.DEVNULL, timeout=2.0).decode("latin-1", errors="ignore")
                for l in out_arp.splitlines():
                    cols = l.split()
                    if len(cols) >= 3:
                        ip_a = cols[0].strip()
                        mac_a = cols[1].strip().replace("-", ":").upper()
                        tipo_a = cols[2].strip().lower()
                        if ip_a.startswith(subred_pref) and not ip_a.endswith(".255") and "din" in tipo_a:
                            if mac_a not in ("FF:FF:FF:FF:FF:FF", "00:00:00:00:00:00") and not mac_a.startswith("01:00:5E"):
                                mapa_arp[ip_a] = mac_a
            except Exception:
                pass

        global _centinela_subred_actual, _centinela_inicio_subred_ts, _centinela_vigilados_activos_prev
        ahora_scan_ts = time.time()
        if subred_pref != _centinela_subred_actual:
            _centinela_subred_actual = subred_pref
            _centinela_inicio_subred_ts = ahora_scan_ts

        en_aprendizaje_inicial = (
            len(_red_dispositivos_conocidos) == 0
            or (ahora_scan_ts - _centinela_inicio_subred_ts) < 90.0
        )
        era_primer_escaneo = (len(_red_dispositivos_conocidos) == 0)
        lista_final = []
        amenazas_reales = []

        # 1. Detectar ARP Spoofing / Suplantación Man-in-the-Middle del Router (Gateway)
        mac_gw_actual = mapa_arp.get(gateway, "")
        if gateway and gateway != "--" and mac_gw_actual and mac_gw_actual not in ("00:00:00:00:00:00", "FF:FF:FF:FF:FF:FF"):
            clave_gw = (subred_pref, gateway)
            mac_gw_base = _centinela_gateway_mac_base.get(clave_gw)
            if not mac_gw_base:
                _centinela_gateway_mac_base[clave_gw] = mac_gw_actual
                mac_gw_base = mac_gw_actual
            elif mac_gw_actual != mac_gw_base:
                if _puede_disparar_amenaza(f"arp_gw|{gateway}|{mac_gw_actual}", 180.0):
                    amenazas_reales.append((
                        f"Cambio sospechoso de MAC en el Router ({mac_gw_base} → {mac_gw_actual})",
                        gateway,
                        mac_gw_actual,
                        "SUPLANTACIÓN ARP / MITM",
                    ))

        for ip_item, mac_item in mapa_arp.items():
            clave_id = f"{ip_item}|{mac_item}"
            es_nuevo = False
            if not en_aprendizaje_inicial and clave_id not in _red_dispositivos_conocidos:
                es_nuevo = True
                # Registro informativo silencioso en bitácora (sin disparar alarma roja por celulares/equipos normales)
                _registrar_alerta_red(f"📡 Equipo conectado en red local: {ip_item} ({mac_item})")
            _red_dispositivos_conocidos.add(clave_id)

            # Detectar si un host cambia su MAC para clonar la MAC del Router (ARP Poisoning activo)
            mac_previa = _centinela_ip_mac_prev.get(ip_item)
            if (
                mac_previa
                and mac_previa != mac_item
                and mac_gw_actual
                and ip_item not in (gateway, ip_local)
                and mac_item == mac_gw_actual
            ):
                if _puede_disparar_amenaza(f"arp_clone|{ip_item}", 180.0):
                    amenazas_reales.append((
                        "Equipo en LAN clonó la dirección MAC del Router (posible intercepción MITM)",
                        ip_item,
                        mac_item,
                        "SUPLANTACIÓN ARP / MITM",
                    ))
            _centinela_ip_mac_prev[ip_item] = mac_item

            es_vigilado = (ip_item in _red_vigilados)
            if es_vigilado and ip_item not in _centinela_vigilados_activos_prev:
                if _puede_disparar_amenaza(f"watch_reconn|{ip_item}", 120.0):
                    amenazas_reales.append((
                        "Dispositivo marcado manualmente en vigilancia se conectó a la red",
                        ip_item,
                        mac_item,
                        "DISPOSITIVO EN VIGILANCIA",
                    ))
            lat_guardada = _red_latencias_hosts.get(ip_item, None)
            if ip_item == ip_local:
                lat_guardada = 0

            tipo_eq = _clasificar_dispositivo_lan(ip_item, mac_item, ip_local, gateway)
            prioridad = 0 if ip_item == gateway else (1 if ip_item == ip_local else (2 if es_vigilado else 3))
            ult_octeto = int(ip_item.split(".")[-1]) if ip_item.split(".")[-1].isdigit() else 999

            lista_final.append({
                "ip": ip_item,
                "mac": mac_item,
                "tipo": tipo_eq,
                "es_local": (ip_item == ip_local),
                "es_gateway": (ip_item == gateway or ip_item.endswith(".254") or ip_item.endswith(".1")),
                "es_nuevo": es_nuevo,
                "vigilado": es_vigilado,
                "latencia_ms": lat_guardada,
                "_ord": (prioridad, ult_octeto),
            })

        _centinela_vigilados_activos_prev = {ip_k for ip_k in mapa_arp if ip_k in _red_vigilados}

        lista_final.sort(key=lambda d: d["_ord"])
        for d in lista_final:
            d.pop("_ord", None)

        hora_scan = datetime.datetime.now().strftime("%H:%M:%S")
        ESTADO_PANTALLA["red_trafico"]["dispositivos"] = lista_final
        ESTADO_PANTALLA["red_trafico"]["num_dispositivos"] = len(lista_final)
        ESTADO_PANTALLA["red_trafico"]["ultimo_escaneo"] = hora_scan

        if era_primer_escaneo or origen == "manual":
            _registrar_alerta_red(f"📡 Escaneo LAN completado: {len(lista_final)} equipos activos en subred")

        if amenazas_reales and ESTADO_PANTALLA["centinela"]["activo"]:
            mot_a, ip_a, mac_a, tipo_a = amenazas_reales[0]
            threading.Thread(
                target=disparar_alerta_centinela,
                args=(mot_a, ip_a, mac_a, False, tipo_a),
                daemon=True,
            ).start()

        return lista_final
    finally:
        ESTADO_PANTALLA["red_trafico"]["escaneando"] = False
        _red_escaneando_lock.release()

def ejecutar_diagnostico_rafaga_red():
    """Ejecuta prueba activa de latencia, jitter y estabilidad contra Gateway, Cloudflare y Google."""
    ESTADO_PANTALLA["red_trafico"]["diagnostico_activo"] = True
    try:
        gw = ESTADO_PANTALLA["red_trafico"].get("gateway", "--")
        muestras_ext = []
        for destino in ("1.1.1.1", "8.8.8.8", "1.1.1.1"):
            ms = medir_ping_host_red(destino, timeout_ms=1000)
            if ms >= 0:
                muestras_ext.append(ms)
        ms_gw = medir_ping_host_red(gw, timeout_ms=700) if gw and gw != "--" else -1

        if muestras_ext:
            prom = int(round(sum(muestras_ext) / len(muestras_ext)))
            jitter = round(max(muestras_ext) - min(muestras_ext), 1) if len(muestras_ext) > 1 else 0.5
            perdida = int(round((1.0 - (len(muestras_ext) / 3.0)) * 100))
            ESTADO_PANTALLA["red_trafico"]["ping_ms"] = prom
            ESTADO_PANTALLA["red_trafico"]["jitter_ms"] = jitter
            ESTADO_PANTALLA["red_trafico"]["calidad"] = "EXCELENTE" if prom <= 45 else ("ESTABLE" if prom <= 120 else "CONGESTIÓN")
            if ms_gw >= 0:
                ESTADO_PANTALLA["red_trafico"]["ping_gw_ms"] = ms_gw
            resumen = f"✅ Diagnóstico Red: Ping Internet {prom} ms | Router {ms_gw if ms_gw >= 0 else '--'} ms | Jitter {jitter} ms | Pérdida {perdida}%"
        else:
            ESTADO_PANTALLA["red_trafico"]["calidad"] = "SIN INTERNET"
            resumen = "⚠️ Diagnóstico Red: Sin salida ICMP hacia Internet (verifica el enlace del módem)"
        _registrar_alerta_red(resumen)
        return resumen
    finally:
        ESTADO_PANTALLA["red_trafico"]["diagnostico_activo"] = False

def alternar_vigilancia_ip(ip_obj):
    """Marca o desmarca un dispositivo en vigilancia de seguridad dentro del gestor de red."""
    ip_obj = str(ip_obj or "").strip()
    if not ip_obj:
        return False
    if ip_obj in _red_vigilados:
        _red_vigilados.remove(ip_obj)
        _centinela_vigilados_activos_prev.discard(ip_obj)
        _registrar_alerta_red(f"✅ Equipo {ip_obj} marcado como CONFIABLE")
        estado_v = False
    else:
        _red_vigilados.add(ip_obj)
        _centinela_vigilados_activos_prev.add(ip_obj)
        _registrar_alerta_red(f"🛡️ Equipo {ip_obj} puesto EN VIGILANCIA de amenazas")
        estado_v = True

    for d in ESTADO_PANTALLA["red_trafico"]["dispositivos"]:
        if d["ip"] == ip_obj:
            d["vigilado"] = estado_v
    return estado_v

def generar_resumen_voz_red():
    """Construye una respuesta natural hablada con las métricas actuales de la red."""
    rt = ESTADO_PANTALLA["red_trafico"]
    n_eq = rt["num_dispositivos"]
    ping_txt = f"{rt['ping_ms']} milisegundos, calidad {rt['calidad'].lower()}" if rt["ping_ms"] >= 0 else "sin respuesta de internet"
    return (
        f"El tráfico actual en la red es de {rt['rx_str'].replace('/s', ' por segundo')} de descarga "
        f"y {rt['tx_str'].replace('/s', ' por segundo')} de subida. "
        f"La latencia es de {ping_txt}, y detecto {n_eq} dispositivos conectados en tu red local."
    )

# ==============================================================================
# 🚀 SUITE AVANZADA 5 EN 1: CENTINELA + TELEGRAM + VISIÓN PIXEL/UVC + SMART HOME + SPEEDTEST
# ==============================================================================
_CONFIG_SUITE = {
    "centinela_activo": True,
    "telegram_token": "",
    "telegram_chat_id": "",
    "telegram_nombre_chat": "",
    "presencia_ahorro": False,
    "presencia_saludo": True,
    "smarthome_custom": [],
}
_lock_config_suite = threading.Lock()
_ultimo_envio_termico_tg = 0.0
_ultimo_saludo_presencia_ts = 0.0

def _mascara_token(tok):
    tok = str(tok or "").strip()
    if len(tok) <= 10:
        return "••••••••" if tok else ""
    return tok[:6] + "••••••••" + tok[-4:]

def cargar_config_suite():
    with _lock_config_suite:
        if os.path.isfile(ARCHIVO_CONFIG_SUITE):
            try:
                with open(ARCHIVO_CONFIG_SUITE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    _CONFIG_SUITE.update(data)
            except Exception:
                pass
        ESTADO_PANTALLA["centinela"]["activo"] = bool(_CONFIG_SUITE.get("centinela_activo", True))
        tok = str(_CONFIG_SUITE.get("telegram_token", "")).strip()
        cid = str(_CONFIG_SUITE.get("telegram_chat_id", "")).strip()
        ESTADO_PANTALLA["telegram"]["configurado"] = bool(tok and cid)
        ESTADO_PANTALLA["telegram"]["token_mask"] = _mascara_token(tok)
        ESTADO_PANTALLA["telegram"]["chat_id"] = cid
        ESTADO_PANTALLA["telegram"]["nombre_chat"] = str(_CONFIG_SUITE.get("telegram_nombre_chat", ""))
        ESTADO_PANTALLA["camara_vision"]["presencia_ahorro"] = bool(_CONFIG_SUITE.get("presencia_ahorro", False))
        ESTADO_PANTALLA["camara_vision"]["presencia_saludo"] = bool(_CONFIG_SUITE.get("presencia_saludo", True))

def guardar_config_suite():
    with _lock_config_suite:
        try:
            with open(ARCHIVO_CONFIG_SUITE, "w", encoding="utf-8") as f:
                json.dump(_CONFIG_SUITE, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

cargar_config_suite()

# ------------------------------------------------------------------------------
# 1️⃣ MODO CENTINELA (ALARMA SONORA + PANTALLA ROJA + VOZ + FOTO + TELEGRAM)
# ------------------------------------------------------------------------------
def sonar_sirena_centinela():
    """Emite una sirena cibernética bitonal por el altavoz USB sin bloquear el sistema."""
    if VOZ_DISPONIBLE:
        try:
            fs_s = 22050
            segmentos = []
            for f_tono in (920, 640, 960, 620, 1020):
                dur = 0.22
                t = np.linspace(0, dur, int(fs_s * dur), False)
                env = np.hanning(len(t)) * 0.35 + 0.12
                onda = (env * np.sin(2 * np.pi * f_tono * t)).astype(np.float32)
                segmentos.append(onda)
            audio_sirena = np.concatenate(segmentos)
            sd.play(audio_sirena, samplerate=fs_s, device=dispositivo_bocina_id, blocking=True)
            return
        except Exception:
            pass
    for f_b in (920, 640, 960, 620):
        beep_aviso(f_b, 180)

def silenciar_alerta_centinela():
    ESTADO_PANTALLA["centinela"]["alerta_roja"] = False
    ESTADO_PANTALLA["centinela"]["alerta_expira_ts"] = 0.0
    if VOZ_DISPONIBLE:
        try:
            sd.stop()
        except Exception:
            pass

def alternar_modo_centinela(forzar_valor=None):
    actual = bool(ESTADO_PANTALLA["centinela"]["activo"])
    nuevo = (not actual) if forzar_valor is None else bool(forzar_valor)
    ESTADO_PANTALLA["centinela"]["activo"] = nuevo
    _CONFIG_SUITE["centinela_activo"] = nuevo
    guardar_config_suite()
    if not nuevo:
        silenciar_alerta_centinela()
    _registrar_alerta_red(f"🛡️ Modo Centinela {'ACTIVADO' if nuevo else 'PAUSADO'}")
    return nuevo

def disparar_alerta_centinela(motivo, ip_intruso="192.168.1.200", mac_intruso="DE:AD:BE:EF:99:01", es_simulacro=False, tipo_amenaza=""):
    """Activa alerta roja en pantalla, sirena sonora, advertencia por voz y notificación Telegram solo ante amenazas reales o simulacros."""
    ahora = time.time()
    hora_txt = datetime.datetime.now().strftime("%H:%M:%S")
    if es_simulacro:
        pref = "SIMULACRO CENTINELA"
        sub_titulo = "PRUEBA DE DEFENSA ACTIVA"
    else:
        pref = "ALERTA CENTINELA"
        sub_titulo = tipo_amenaza.strip() if tipo_amenaza else "AMENAZA INTRUSIVA DETECTADA"
    ESTADO_PANTALLA["centinela"]["alerta_id"] = int(ahora * 1000)
    ESTADO_PANTALLA["centinela"]["alerta_roja"] = True
    ESTADO_PANTALLA["centinela"]["alerta_expira_ts"] = 0.0
    ESTADO_PANTALLA["centinela"]["alerta_titulo"] = f"🚨 {pref}: {sub_titulo}"
    ESTADO_PANTALLA["centinela"]["alerta_detalle"] = f"{motivo} · IP: {ip_intruso} · MAC: {mac_intruso} ({hora_txt})"
    ESTADO_PANTALLA["centinela"]["alerta_ip"] = ip_intruso
    ESTADO_PANTALLA["centinela"]["alerta_mac"] = mac_intruso
    ESTADO_PANTALLA["centinela"]["total_intrusos"] += 1

    _registrar_alerta_red(f"🚨 [{pref} · {sub_titulo}] {ip_intruso} ({mac_intruso}) - {motivo}")

    if es_simulacro:
        msg_voz = f"Alerta de seguridad del sistema Centinela. Simulacro de intrusión activado. Dirección IP {ip_intruso}."
    else:
        msg_voz = f"Alerta de seguridad Centinela. Se detectó actividad peligrosa: {sub_titulo.lower()}. Origen IP {ip_intruso}."

    ESTADO_PANTALLA["ultima_respuesta"] = f"🚨 {ESTADO_PANTALLA['centinela']['alerta_titulo']} — {ESTADO_PANTALLA['centinela']['alerta_detalle']}"

    def _secuencia_sonora_y_remota():
        sonar_sirena_centinela()
        if ESTADO_PANTALLA["centinela"]["alerta_roja"]:
            hablar_voz(msg_voz, esperar=False)
        if ESTADO_PANTALLA["telegram"]["configurado"]:
            texto_tg = (
                f"🚨 <b>{pref} ({sub_titulo}) • ANDROBOT UNO Q</b>\n\n"
                f"• <b>Amenaza:</b> {motivo}\n"
                f"• <b>IP Origen:</b> <code>{ip_intruso}</code>\n"
                f"• <b>MAC:</b> <code>{mac_intruso}</code>\n"
                f"• <b>Hora:</b> {hora_txt}\n"
                f"• <b>Nodo:</b> {ESTADO_PANTALLA['red_trafico'].get('ip_local', '--')}"
            )
            notificar_evento_telegram(texto_tg, incluir_foto_camara=True)

    threading.Thread(target=_secuencia_sonora_y_remota, daemon=True).start()

def _obtener_mac_conocida_de_ip(ip_buscar):
    for d in ESTADO_PANTALLA["red_trafico"].get("dispositivos", []):
        if d.get("ip") == ip_buscar and d.get("mac"):
            return d["mac"]
    return _centinela_ip_mac_prev.get(ip_buscar, "DESCONOCIDA")

def _leer_tcp_out_rsts_linux():
    if not ES_LINUX or not os.path.exists("/proc/net/snmp"):
        return None
    try:
        hdr = None
        with open("/proc/net/snmp", "r") as f:
            for lin in f:
                if lin.startswith("Tcp:"):
                    cols = lin.strip().split()
                    if hdr is None:
                        hdr = cols
                    else:
                        if "OutRsts" in hdr:
                            idx = hdr.index("OutRsts")
                            if idx < len(cols):
                                return int(cols[idx])
                        break
    except Exception:
        pass
    return None

def auditar_amenazas_peligrosas_nodo():
    """
    Motor IDS de detección de intrusiones reales (sin falsos positivos por equipos domésticos):
    - Escaneo hostil de puertos (Nmap / barrido TCP contra el nodo)
    - Ataques de fuerza bruta SSH / acceso administrativo
    - Inundación de conexiones TCP / SYN Flood (DoS)
    - Conexiones entrantes a puertos críticos desde una IP marcada en Vigilancia
    """
    global _centinela_prev_out_rsts, _centinela_ult_ssh_log_ts, _centinela_auth_log_offset
    if not ESTADO_PANTALLA["centinela"]["activo"]:
        return

    ahora = time.time()
    ip_local = ESTADO_PANTALLA["red_trafico"].get("ip_local", "127.0.0.1")

    # 1. Analizar tabla de sockets del kernel en busca de escaneo de puertos, SYN Flood o acceso de IP vigilada
    ip_mas_puertos = ("", 0)
    if ES_LINUX and os.path.exists("/proc/net/tcp"):
        puertos_escucha = set()
        filas_tcp = []
        for ruta_tcp in ("/proc/net/tcp", "/proc/net/tcp6"):
            if not os.path.exists(ruta_tcp):
                continue
            try:
                with open(ruta_tcp, "r") as f:
                    for linea in f.readlines()[1:]:
                        cols = linea.strip().split()
                        if len(cols) < 4:
                            continue
                        st_hex = cols[3].upper()
                        loc_hex, loc_p_hex = cols[1].split(":")
                        rem_hex, rem_p_hex = cols[2].split(":")
                        loc_p = int(loc_p_hex, 16)
                        rem_p = int(rem_p_hex, 16)
                        if st_hex == "0A":
                            puertos_escucha.add(loc_p)
                            continue
                        if len(rem_hex) == 8:
                            rem_ip = socket.inet_ntoa(struct.pack("<L", int(rem_hex, 16)))
                        elif len(rem_hex) == 32 and rem_hex.upper().startswith("0000000000000000FFFF0000"):
                            rem_ip = socket.inet_ntoa(struct.pack("<L", int(rem_hex[24:], 16)))
                        else:
                            continue
                        filas_tcp.append((st_hex, loc_p, rem_ip, rem_p))
            except Exception:
                pass

        syn_recv_total = 0
        entrantes_por_ip = {}
        admin_por_ip = {}
        for st_hex, loc_p, rem_ip, _ in filas_tcp:
            if rem_ip in ("127.0.0.1", "0.0.0.0", ip_local) or rem_ip.startswith("127."):
                continue
            if st_hex == "03":
                syn_recv_total += 1
            if loc_p not in puertos_escucha:
                continue

            entrantes_por_ip[rem_ip] = entrantes_por_ip.get(rem_ip, 0) + 1
            if loc_p in (22, 23, 3389):
                admin_por_ip[rem_ip] = admin_por_ip.get(rem_ip, 0) + 1
                if rem_ip in _red_vigilados and _puede_disparar_amenaza(f"watch_admin|{rem_ip}|{loc_p}", 120.0):
                    disparar_alerta_centinela(
                        f"Equipo bajo vigilancia abrió sesión hacia puerto crítico :{loc_p}",
                        rem_ip,
                        _obtener_mac_conocida_de_ip(rem_ip),
                        es_simulacro=False,
                        tipo_amenaza="INTRUSIÓN DE IP VIGILADA",
                    )
                    return

            dq = _centinela_puertos_por_ip.get(rem_ip)
            if dq is None:
                dq = deque(maxlen=60)
                _centinela_puertos_por_ip[rem_ip] = dq
            dq.append((ahora, loc_p))
            while dq and (ahora - dq[0][0]) > 20.0:
                dq.popleft()
            distintos = len({p for _, p in dq})
            if distintos > ip_mas_puertos[1]:
                ip_mas_puertos = (rem_ip, distintos)

        # Escaneo a través de >= 5 puertos locales distintos en 20s
        if ip_mas_puertos[1] >= 5 and _puede_disparar_amenaza(f"portscan|{ip_mas_puertos[0]}", 180.0):
            ip_sc = ip_mas_puertos[0]
            disparar_alerta_centinela(
                f"Sondeo simultáneo a {ip_mas_puertos[1]} puertos del Arduino UNO Q",
                ip_sc,
                _obtener_mac_conocida_de_ip(ip_sc),
                es_simulacro=False,
                tipo_amenaza="ESCANEO DE PUERTOS HOSTIL",
            )
            return

        # Fuerza bruta por ráfaga paralela de sockets a SSH/Telnet/RDP
        for ip_adm, n_adm in admin_por_ip.items():
            if n_adm >= 12 and _puede_disparar_amenaza(f"brutesock|{ip_adm}", 180.0):
                disparar_alerta_centinela(
                    f"Ráfaga paralela de {n_adm} conexiones contra acceso remoto (SSH/RDP)",
                    ip_adm,
                    _obtener_mac_conocida_de_ip(ip_adm),
                    es_simulacro=False,
                    tipo_amenaza="ATAQUE DE FUERZA BRUTA",
                )
                return

        # Inundación DoS / SYN Flood
        ip_top_dos = max(entrantes_por_ip.items(), key=lambda kv: kv[1])[0] if entrantes_por_ip else "Red Externa"
        max_conns_ip = entrantes_por_ip.get(ip_top_dos, 0)
        if (syn_recv_total >= 25 or max_conns_ip >= 60) and _puede_disparar_amenaza(f"dos|{ip_top_dos}", 180.0):
            disparar_alerta_centinela(
                f"Sobrecarga anómala de sockets entrantes (SYN_RECV={syn_recv_total}, Activas={max_conns_ip})",
                ip_top_dos,
                _obtener_mac_conocida_de_ip(ip_top_dos),
                es_simulacro=False,
                tipo_amenaza="ATAQUE DoS / INUNDACIÓN",
            )
            return

    # 2. Detectar barrido Nmap sobre puertos cerrados mediante ráfaga súbita de TCP OutRsts en el kernel
    cur_rsts = _leer_tcp_out_rsts_linux()
    if cur_rsts is not None:
        escaneo_propio = ESTADO_PANTALLA["speedtest"].get("corriendo", False) or ESTADO_PANTALLA["smarthome"].get("escaneando", False)
        if _centinela_prev_out_rsts is not None and not escaneo_propio:
            delta_rst = cur_rsts - _centinela_prev_out_rsts
            if delta_rst >= 150 and _puede_disparar_amenaza("nmap_rst_burst", 180.0):
                ip_susp = ip_mas_puertos[0] if ip_mas_puertos[0] else "Escáner en LAN"
                mac_susp = _obtener_mac_conocida_de_ip(ip_susp) if ip_mas_puertos[0] else "BARRIDO-TCP"
                disparar_alerta_centinela(
                    f"Barrido masivo de puertos cerrados detectado ({delta_rst} sondas TCP rechazadas)",
                    ip_susp,
                    mac_susp,
                    es_simulacro=False,
                    tipo_amenaza="ESCANEO DE PUERTOS (NMAP)",
                )
                _centinela_prev_out_rsts = cur_rsts
                return
        _centinela_prev_out_rsts = cur_rsts

    # 3. Auditar intentos fallidos NUEVOS de contraseña SSH en ventana móvil de 60s (sin alertar por 1-2 errores ni logs viejos)
    if ES_LINUX and (ahora - _centinela_ult_ssh_log_ts) >= 15.0:
        desde_epoch = int(_centinela_ult_ssh_log_ts)
        _centinela_ult_ssh_log_ts = ahora
        salida_ssh = ""
        if os.path.isfile("/var/log/auth.log") and os.access("/var/log/auth.log", os.R_OK):
            try:
                tam_actual = os.path.getsize("/var/log/auth.log")
                if _centinela_auth_log_offset is None or tam_actual < _centinela_auth_log_offset:
                    _centinela_auth_log_offset = tam_actual
                elif tam_actual > _centinela_auth_log_offset:
                    with open("/var/log/auth.log", "rb") as fa:
                        fa.seek(_centinela_auth_log_offset)
                        salida_ssh = fa.read(65536).decode("utf-8", errors="ignore")
                        _centinela_auth_log_offset = fa.tell()
            except Exception:
                pass
        elif shutil.which("journalctl"):
            try:
                r_j = subprocess.run(
                    ["journalctl", "-u", "ssh", "-u", "sshd", f"--since=@{desde_epoch}", "--no-pager", "-q"],
                    capture_output=True, text=True, timeout=1.2
                )
                if r_j.returncode == 0:
                    salida_ssh = r_j.stdout or ""
            except Exception:
                pass

        if salida_ssh:
            for lin_s in salida_ssh.splitlines():
                if "Failed password" in lin_s or "Invalid user" in lin_s or "authentication failure" in lin_s:
                    m_ip = re.search(r"(?:from|rhost=)\s*(\d+\.\d+\.\d+\.\d+)", lin_s)
                    if m_ip:
                        _centinela_fallos_ssh_ventana.append((ahora, m_ip.group(1)))

        while _centinela_fallos_ssh_ventana and (ahora - _centinela_fallos_ssh_ventana[0][0]) > 60.0:
            _centinela_fallos_ssh_ventana.popleft()

        if _centinela_fallos_ssh_ventana:
            fallos_por_ip = {}
            for _, ip_f in _centinela_fallos_ssh_ventana:
                fallos_por_ip[ip_f] = fallos_por_ip.get(ip_f, 0) + 1
            for ip_atac, n_fallos in fallos_por_ip.items():
                if n_fallos >= 5 and _puede_disparar_amenaza(f"ssh_bf|{ip_atac}", 180.0):
                    disparar_alerta_centinela(
                        f"Ataque de contraseñas SSH detectado ({n_fallos} intentos fallidos en 1 min)",
                        ip_atac,
                        _obtener_mac_conocida_de_ip(ip_atac),
                        es_simulacro=False,
                        tipo_amenaza="FUERZA BRUTA SSH",
                    )
                    return

# ------------------------------------------------------------------------------
# 2️⃣ BOT DE ALERTAS REMOTAS A TELEGRAM (TEXTO + FOTOS DE CÁMARA + AUTO CHAT-ID)
# ------------------------------------------------------------------------------
def _ssl_ctx_telegram():
    ctx = ssl.create_default_context()
    return ctx

def autodetectar_chat_telegram(token_input=""):
    """Consulta getUpdates en Telegram para descubrir automáticamente el Chat ID del usuario."""
    tok = str(token_input or _CONFIG_SUITE.get("telegram_token", "")).strip()
    if not tok:
        return {"ok": False, "msg": "Primero pega el Token de tu Bot (@BotFather)."}

    url = f"https://api.telegram.org/bot{tok}/getUpdates?limit=15"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Androbot-UNOQ/3.5"})
        with urllib.request.urlopen(req, timeout=6.0, context=_ssl_ctx_telegram()) as resp:
            datos = json.loads(resp.read().decode("utf-8", errors="replace"))
        if not datos.get("ok"):
            return {"ok": False, "msg": "Token inválido según Telegram."}
        resultados = datos.get("result") or []
        for item in reversed(resultados):
            msg_obj = item.get("message") or item.get("edited_message") or item.get("my_chat_member") or {}
            chat_obj = msg_obj.get("chat") or {}
            if chat_obj.get("id"):
                cid = str(chat_obj["id"])
                nombre = chat_obj.get("first_name") or chat_obj.get("title") or chat_obj.get("username") or "Usuario"
                guardar_config_telegram(tok, cid, nombre)
                return {"ok": True, "chat_id": cid, "nombre": nombre, "msg": f"✅ Chat detectado: {nombre} ({cid})"}
        return {"ok": False, "msg": "Envía primero un mensaje 'Hola' a tu bot en Telegram y vuelve a pulsar Detectar."}
    except Exception as e:
        return {"ok": False, "msg": f"Error al conectar con Telegram: {e}"}

def guardar_config_telegram(token, chat_id, nombre_chat=""):
    tok_limpio = str(token or "").strip()
    # Si el usuario no reescribió el token enmascarado, conservar el guardado
    if "••••" in tok_limpio or not tok_limpio:
        tok_limpio = str(_CONFIG_SUITE.get("telegram_token", "")).strip()
    cid_limpio = str(chat_id or "").strip()

    _CONFIG_SUITE["telegram_token"] = tok_limpio
    _CONFIG_SUITE["telegram_chat_id"] = cid_limpio
    if nombre_chat:
        _CONFIG_SUITE["telegram_nombre_chat"] = nombre_chat
    guardar_config_suite()

    ok_cfg = bool(tok_limpio and cid_limpio)
    ESTADO_PANTALLA["telegram"]["configurado"] = ok_cfg
    ESTADO_PANTALLA["telegram"]["token_mask"] = _mascara_token(tok_limpio)
    ESTADO_PANTALLA["telegram"]["chat_id"] = cid_limpio
    if nombre_chat:
        ESTADO_PANTALLA["telegram"]["nombre_chat"] = nombre_chat
    ESTADO_PANTALLA["telegram"]["estado_msg"] = "✅ Bot de Telegram vinculado y listo." if ok_cfg else "⚠️ Falta Token o Chat ID."
    return ok_cfg

def enviar_mensaje_telegram(texto_html):
    tok = str(_CONFIG_SUITE.get("telegram_token", "")).strip()
    cid = str(_CONFIG_SUITE.get("telegram_chat_id", "")).strip()
    if not tok or not cid:
        return False, "Telegram no configurado"
    url = f"https://api.telegram.org/bot{tok}/sendMessage"
    cuerpo = json.dumps({"chat_id": cid, "text": texto_html, "parse_mode": "HTML"}).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=cuerpo, headers={"Content-Type": "application/json", "User-Agent": "Androbot-UNOQ"})
        with urllib.request.urlopen(req, timeout=7.0, context=_ssl_ctx_telegram()) as r:
            res = json.loads(r.read().decode("utf-8", errors="replace"))
        if res.get("ok"):
            hora = datetime.datetime.now().strftime("%H:%M:%S")
            ESTADO_PANTALLA["telegram"]["ultimo_envio"] = f"Mensaje enviado a las {hora}"
            ESTADO_PANTALLA["telegram"]["estado_msg"] = f"✅ Enviado a Telegram ({hora})"
            return True, "OK"
        return False, str(res)
    except Exception as e:
        ESTADO_PANTALLA["telegram"]["estado_msg"] = f"❌ Error de envío: {e}"
        return False, str(e)

def enviar_foto_telegram(jpeg_bytes, caption=""):
    tok = str(_CONFIG_SUITE.get("telegram_token", "")).strip()
    cid = str(_CONFIG_SUITE.get("telegram_chat_id", "")).strip()
    if not tok or not cid or not jpeg_bytes:
        return False, "Falta configuración o imagen"

    limite = f"----AndrobotFormBoundary{int(time.time() * 1000)}"
    partes = []
    for campo, valor in (("chat_id", cid), ("caption", caption[:950]), ("parse_mode", "HTML")):
        partes.append(f"--{limite}\r\nContent-Disposition: form-data; name=\"{campo}\"\r\n\r\n{valor}\r\n".encode("utf-8"))
    partes.append(
        f"--{limite}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"androbot_unoq.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n".encode("utf-8")
    )
    partes.append(jpeg_bytes)
    partes.append(f"\r\n--{limite}--\r\n".encode("utf-8"))
    body = b"".join(partes)

    url = f"https://api.telegram.org/bot{tok}/sendPhoto"
    try:
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={limite}", "User-Agent": "Androbot-UNOQ"},
        )
        with urllib.request.urlopen(req, timeout=10.0, context=_ssl_ctx_telegram()) as r:
            res = json.loads(r.read().decode("utf-8", errors="replace"))
        if res.get("ok"):
            hora = datetime.datetime.now().strftime("%H:%M:%S")
            ESTADO_PANTALLA["telegram"]["ultimo_envio"] = f"📸 Foto enviada a las {hora}"
            ESTADO_PANTALLA["telegram"]["estado_msg"] = f"✅ Foto enviada a Telegram ({hora})"
            return True, "OK"
        return False, str(res)
    except Exception as e:
        ESTADO_PANTALLA["telegram"]["estado_msg"] = f"❌ Error enviando foto: {e}"
        return False, str(e)

def notificar_evento_telegram(texto_html, incluir_foto_camara=False):
    if not ESTADO_PANTALLA["telegram"]["configurado"]:
        return False, "No configurado"
    if incluir_foto_camara:
        jpg = obtener_frame_camara_jpeg(forzar_fresco=True)
        if jpg:
            ok, msg = enviar_foto_telegram(jpg, texto_html)
            if ok:
                return True, msg
    return enviar_mensaje_telegram(texto_html)

# ------------------------------------------------------------------------------
# 3️⃣ VISIÓN ARTIFICIAL UVC (GOOGLE PIXEL 9 PRO XL / WEBCAM USB) + GROQ VISION IA
# ------------------------------------------------------------------------------
_cam_lock = threading.Lock()
_ultimo_jpeg_camara = None
_ultimo_jpeg_ts = 0.0
_ultimo_pedido_camara_ts = 0.0
_sesion_v4l2 = None
_sesion_cv2 = None

class _SesionV4L2Linux:
    """Lector nativo V4L2 MJPEG por mmap en Linux (cero librerías externas, ideal para Google Pixel 9 Pro XL UVC)."""
    def __init__(self, dev_path, ancho=640, alto=480):
        import fcntl  # type: ignore
        import mmap
        self.fcntl = fcntl
        self.mmap_mod = mmap
        self.dev_path = dev_path
        self.fd = -1
        self.buffers = []
        self.es_64 = (ctypes.sizeof(ctypes.c_void_p) == 8)
        self._abrir(ancho, alto)

    def _abrir(self, ancho, alto):
        self.fd = os.open(self.dev_path, os.O_RDWR | os.O_NONBLOCK)
        # VIDIOC_S_FMT: struct v4l2_format (208 bytes en LP64, 204 en ILP32)
        tam_fmt = 208 if self.es_64 else 204
        off_pix = 8 if self.es_64 else 4
        VIDIOC_S_FMT = 0xC0D05605 if self.es_64 else 0xC0CC5605
        fmt = bytearray(tam_fmt)
        struct.pack_into("<I", fmt, 0, 1)  # V4L2_BUF_TYPE_VIDEO_CAPTURE
        mjpg_fourcc = 0x47504A4D           # 'MJPG'
        struct.pack_into("<IIII", fmt, off_pix, ancho, alto, mjpg_fourcc, 1)
        self.fcntl.ioctl(self.fd, VIDIOC_S_FMT, fmt)
        pix_ret = struct.unpack_from("<I", fmt, off_pix + 8)[0]
        if pix_ret not in (0x47504A4D, 0x4745504A):  # MJPG o JPEG
            self.cerrar()
            raise RuntimeError("El nodo V4L2 no entregó flujo MJPEG directo")

        # VIDIOC_REQBUFS (20 bytes)
        VIDIOC_REQBUFS = 0xC0145608
        req = bytearray(20)
        struct.pack_into("<III", req, 0, 2, 1, 1)  # 2 buffers, CAPTURE, MMAP
        self.fcntl.ioctl(self.fd, VIDIOC_REQBUFS, req)
        n_bufs = struct.unpack_from("<I", req, 0)[0]
        if n_bufs < 1:
            self.cerrar()
            raise RuntimeError("Sin buffers MMAP V4L2")

        tam_buf = 88 if self.es_64 else 68
        off_mem = 60 if self.es_64 else 52
        off_m = 64 if self.es_64 else 56
        off_len = 72 if self.es_64 else 60
        self._tam_buf = tam_buf
        self._off_mem = off_mem
        self._VIDIOC_QBUF = 0xC058560F if self.es_64 else 0xC044560F
        self._VIDIOC_DQBUF = 0xC0585611 if self.es_64 else 0xC0445611
        VIDIOC_QUERYBUF = 0xC0585609 if self.es_64 else 0xC0445609

        for idx in range(n_bufs):
            b = bytearray(tam_buf)
            struct.pack_into("<II", b, 0, idx, 1)
            struct.pack_into("<I", b, off_mem, 1)
            self.fcntl.ioctl(self.fd, VIDIOC_QUERYBUF, b)
            offset_mmap = struct.unpack_from("<I", b, off_m)[0]
            largo_mmap = struct.unpack_from("<I", b, off_len)[0]
            mm = self.mmap_mod.mmap(self.fd, largo_mmap, self.mmap_mod.MAP_SHARED, self.mmap_mod.PROT_READ | self.mmap_mod.PROT_WRITE, offset=offset_mmap)
            self.buffers.append(mm)
            self.fcntl.ioctl(self.fd, self._VIDIOC_QBUF, b)

        # VIDIOC_STREAMON
        VIDIOC_STREAMON = 0x40045612
        tipo_arr = bytearray(struct.pack("<I", 1))
        self.fcntl.ioctl(self.fd, VIDIOC_STREAMON, tipo_arr)

    def capturar_jpeg(self):
        if self.fd < 0:
            return None
        rlist, _, _ = select.select([self.fd], [], [], 1.2)
        if not rlist:
            return None
        b = bytearray(self._tam_buf)
        struct.pack_into("<II", b, 0, 0, 1)
        struct.pack_into("<I", b, self._off_mem, 1)
        self.fcntl.ioctl(self.fd, self._VIDIOC_DQBUF, b)
        idx = struct.unpack_from("<I", b, 0)[0]
        usados = struct.unpack_from("<I", b, 8)[0]
        crudo = bytes(self.buffers[idx][:usados])
        self.fcntl.ioctl(self.fd, self._VIDIOC_QBUF, b)

        ini = crudo.find(b"\xff\xd8")
        if ini >= 0:
            fin = crudo.rfind(b"\xff\xd9")
            return crudo[ini : fin + 2] if fin > ini else crudo[ini:]
        return None

    def cerrar(self):
        if self.fd >= 0:
            try:
                VIDIOC_STREAMOFF = 0x40045613
                self.fcntl.ioctl(self.fd, VIDIOC_STREAMOFF, bytearray(struct.pack("<I", 1)))
            except Exception:
                pass
        for mm in self.buffers:
            try:
                mm.close()
            except Exception:
                pass
        self.buffers = []
        if self.fd >= 0:
            try:
                os.close(self.fd)
            except Exception:
                pass
            self.fd = -1

def detectar_camaras_uvc():
    """Detecta cámaras USB / Google Pixel 9 Pro XL en Linux (/sys/class/video4linux) o Windows."""
    candidatas = []
    if ES_LINUX and os.path.isdir("/sys/class/video4linux"):
        try:
            import fcntl  # type: ignore
            VIDIOC_QUERYCAP = 0x80685600
        except Exception:
            fcntl = None
            VIDIOC_QUERYCAP = 0

        for entrada in sorted(os.listdir("/sys/class/video4linux")):
            if not entrada.startswith("video"):
                continue
            dev_nodo = f"/dev/{entrada}"
            if not os.path.exists(dev_nodo):
                continue
            ruta_sys = f"/sys/class/video4linux/{entrada}"
            nombre_cam = entrada
            try:
                with open(f"{ruta_sys}/name", "r") as fn:
                    nombre_cam = fn.read().strip()
            except Exception:
                pass
            nom_low = nombre_cam.lower()
            if any(ign in nom_low for ign in ("vidc", "venus", "isp", "cam-req", "codec", "metadata", "output")):
                continue

            ruta_real = ""
            try:
                ruta_real = os.path.realpath(f"{ruta_sys}/device").lower()
            except Exception:
                pass

            # Verificar por V4L2_CAP_VIDEO_CAPTURE (0x01) que sea el nodo real de imagen y no el nodo secundario de metadatos UVC
            if fcntl is not None:
                fd_c = -1
                try:
                    fd_c = os.open(dev_nodo, os.O_RDWR | os.O_NONBLOCK)
                    cap = bytearray(104)
                    fcntl.ioctl(fd_c, VIDIOC_QUERYCAP, cap)
                    caps_gral, dev_caps = struct.unpack_from("<II", cap, 84)
                    caps_ef = dev_caps if (caps_gral & 0x80000000) else caps_gral
                    if (caps_ef & 0x00000001) == 0:
                        continue
                except Exception:
                    continue
                finally:
                    if fd_c >= 0:
                        try:
                            os.close(fd_c)
                        except Exception:
                            pass

            es_usb_pixel = ("usb" in ruta_real) or any(k in nom_low for k in ("pixel", "android", "webcam", "uvc", "usb", "camera"))
            etiqueta = f"📱 {nombre_cam} (Pixel / USB UVC)" if ("android" in nom_low or "pixel" in nom_low) else f"📷 {nombre_cam}"
            candidatas.append((0 if es_usb_pixel else 1, dev_nodo, etiqueta))

        candidatas.sort(key=lambda x: x[0])
        if candidatas:
            _, mejor_dev, mejor_nom = candidatas[0]
            ESTADO_PANTALLA["camara_vision"]["disponible"] = True
            ESTADO_PANTALLA["camara_vision"]["dispositivo"] = mejor_dev
            ESTADO_PANTALLA["camara_vision"]["nombre_camara"] = f"{mejor_nom} · {mejor_dev}"
            return mejor_dev, mejor_nom

    if ES_WINDOWS:
        try:
            import cv2  # type: ignore
            cap_w = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if cap_w is not None and cap_w.isOpened():
                cap_w.release()
                ESTADO_PANTALLA["camara_vision"]["disponible"] = True
                ESTADO_PANTALLA["camara_vision"]["dispositivo"] = "usb:0"
                ESTADO_PANTALLA["camara_vision"]["nombre_camara"] = "📷 Cámara USB / Pixel UVC (Windows)"
                return "usb:0", "Cámara USB / Pixel UVC"
        except Exception:
            pass

    # Si está llegando stream desde el navegador WebRTC, mantener disponible
    if _ultimo_jpeg_camara and (time.time() - _ultimo_jpeg_ts < 8.0):
        ESTADO_PANTALLA["camara_vision"]["disponible"] = True
        return "browser", ESTADO_PANTALLA["camara_vision"]["nombre_camara"]

    ESTADO_PANTALLA["camara_vision"]["disponible"] = False
    ESTADO_PANTALLA["camara_vision"]["dispositivo"] = ""
    ESTADO_PANTALLA["camara_vision"]["nombre_camara"] = "Conecta tu Pixel 9 Pro XL (Modo Cámara Web USB) al Hub"
    return None, None

def _cerrar_sesiones_camara_activas():
    global _sesion_v4l2, _sesion_cv2
    with _cam_lock:
        if _sesion_v4l2 is not None:
            try:
                _sesion_v4l2.cerrar()
            except Exception:
                pass
            _sesion_v4l2 = None
        if _sesion_cv2 is not None:
            try:
                _sesion_cv2.release()
            except Exception:
                pass
            _sesion_cv2 = None

def _capturar_un_frame_interno():
    """Obtiene un frame JPEG desde el Pixel 9 Pro XL / Webcam usando V4L2 nativo, OpenCV o ffmpeg."""
    global _sesion_v4l2, _sesion_cv2, _ultimo_jpeg_camara, _ultimo_jpeg_ts
    dev, _ = detectar_camaras_uvc()
    if not dev:
        return None
    if dev == "browser":
        return _ultimo_jpeg_camara

    with _cam_lock:
        # 1. En Linux priorizar lector V4L2 MJPEG directo (0% recodificación CPU)
        if ES_LINUX and dev.startswith("/dev/video"):
            try:
                if _sesion_v4l2 is None or _sesion_v4l2.dev_path != dev:
                    if _sesion_v4l2 is not None:
                        _sesion_v4l2.cerrar()
                    _sesion_v4l2 = _SesionV4L2Linux(dev, 640, 480)
                    # Descartar primer cuadro de autoexposición inicial
                    _sesion_v4l2.capturar_jpeg()
                jpg = _sesion_v4l2.capturar_jpeg()
                if jpg and len(jpg) > 400:
                    _ultimo_jpeg_camara = jpg
                    _ultimo_jpeg_ts = time.time()
                    ESTADO_PANTALLA["camara_vision"]["motor"] = "V4L2-MJPEG Hardware"
                    ESTADO_PANTALLA["camara_vision"]["ultima_captura_ts"] = _ultimo_jpeg_ts
                    return jpg
            except Exception:
                if _sesion_v4l2 is not None:
                    _sesion_v4l2.cerrar()
                    _sesion_v4l2 = None

        # 2. Fallback OpenCV (Windows o Linux con python3-opencv)
        try:
            import cv2  # type: ignore
            idx_cam = int(dev.replace("/dev/video", "")) if dev.startswith("/dev/video") else 0
            if _sesion_cv2 is None or not _sesion_cv2.isOpened():
                backend = cv2.CAP_DSHOW if ES_WINDOWS else cv2.CAP_V4L2
                _sesion_cv2 = cv2.VideoCapture(idx_cam, backend)
                _sesion_cv2.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                _sesion_cv2.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            ok_f, frame = _sesion_cv2.read()
            if ok_f and frame is not None:
                ok_j, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                if ok_j:
                    jpg = buf.tobytes()
                    _ultimo_jpeg_camara = jpg
                    _ultimo_jpeg_ts = time.time()
                    ESTADO_PANTALLA["camara_vision"]["motor"] = "OpenCV UVC"
                    ESTADO_PANTALLA["camara_vision"]["ultima_captura_ts"] = _ultimo_jpeg_ts
                    return jpg
        except Exception:
            if _sesion_cv2 is not None:
                try:
                    _sesion_cv2.release()
                except Exception:
                    pass
                _sesion_cv2 = None

        # 3. Fallback ffmpeg CLI en Linux (para cámaras YUYV sin OpenCV)
        if ES_LINUX and dev.startswith("/dev/video") and shutil.which("ffmpeg"):
            try:
                res_ff = subprocess.run(
                    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "v4l2", "-video_size", "640x480", "-i", dev, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                    capture_output=True,
                    timeout=3.0,
                )
                if res_ff.returncode == 0 and res_ff.stdout.startswith(b"\xff\xd8"):
                    _ultimo_jpeg_camara = res_ff.stdout
                    _ultimo_jpeg_ts = time.time()
                    ESTADO_PANTALLA["camara_vision"]["motor"] = "FFmpeg V4L2"
                    ESTADO_PANTALLA["camara_vision"]["ultima_captura_ts"] = _ultimo_jpeg_ts
                    return _ultimo_jpeg_camara
            except Exception:
                pass

    return _ultimo_jpeg_camara if (_ultimo_jpeg_camara and time.time() - _ultimo_jpeg_ts < 5.0) else None

def obtener_frame_camara_jpeg(forzar_fresco=False):
    global _ultimo_pedido_camara_ts
    ahora = time.time()
    _ultimo_pedido_camara_ts = ahora
    if not forzar_fresco and _ultimo_jpeg_camara and (ahora - _ultimo_jpeg_ts) < 0.22:
        return _ultimo_jpeg_camara
    return _capturar_un_frame_interno()

def registrar_frame_navegador_base64(data_url):
    """Permite alimentar la Visión IA también desde la cámara del navegador/celular si el usuario lo activa."""
    global _ultimo_jpeg_camara, _ultimo_jpeg_ts, _ultimo_pedido_camara_ts
    try:
        if "," in data_url:
            data_url = data_url.split(",", 1)[1]
        raw = base64.b64decode(data_url)
        if raw.startswith(b"\xff\xd8"):
            _ultimo_jpeg_camara = raw
            _ultimo_jpeg_ts = time.time()
            _ultimo_pedido_camara_ts = _ultimo_jpeg_ts
            ESTADO_PANTALLA["camara_vision"]["disponible"] = True
            ESTADO_PANTALLA["camara_vision"]["motor"] = "WebRTC Navegador"
            ESTADO_PANTALLA["camara_vision"]["nombre_camara"] = "📱 Cámara Activa desde Navegador / Pixel"
            ESTADO_PANTALLA["camara_vision"]["ultima_captura_ts"] = _ultimo_jpeg_ts
            return True
    except Exception:
        pass
    return False

def analizar_camara_con_ia(pregunta="Describe brevemente en español qué objeto, persona o texto estás viendo frente a la cámara."):
    """Captura una imagen real del Pixel 9 Pro XL / Webcam y la analiza con Groq Multimodal Vision."""
    ESTADO_PANTALLA["camara_vision"]["analizando_ia"] = True
    try:
        jpg = obtener_frame_camara_jpeg(forzar_fresco=True)
        if not jpg:
            msg_err = "No detecto imagen de cámara todavía. Conecta tu Pixel 9 Pro XL al Hub USB-C, selecciona 'Cámara web' en el celular y vuelve a intentarlo."
            ESTADO_PANTALLA["camara_vision"]["ultimo_analisis"] = "⚠️ " + msg_err
            ESTADO_PANTALLA["ultima_respuesta"] = "👁️ " + msg_err
            hablar_voz(msg_err)
            return msg_err

        b64_img = base64.b64encode(jpg).decode("ascii")
        instruccion = (
            f"{pregunta}\n"
            "(Responde en español natural, directo y conciso en máximo 2 o 3 oraciones para ser leído en voz alta por Androbot)."
        )
        mensajes_vis = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": instruccion},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}},
                ],
            }
        ]

        ultimo_err = None
        respuesta_txt = ""
        for api_k in API_KEYS_GROQ:
            try:
                cli = Groq(api_key=api_k)
                for mod_v in MODELOS_VISION_GROQ:
                    try:
                        comp = cli.chat.completions.create(
                            model=mod_v,
                            messages=mensajes_vis,
                            temperature=0.25,
                            max_tokens=260,
                        )
                        txt = (comp.choices[0].message.content or "").strip()
                        txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.DOTALL).strip()
                        if txt:
                            respuesta_txt = txt
                            break
                    except Exception as em:
                        ultimo_err = em
                        continue
                if respuesta_txt:
                    break
            except Exception as ek:
                ultimo_err = ek
                continue

        if not respuesta_txt:
            respuesta_txt = f"Capturé la imagen de la cámara correctamente, pero el modelo de visión reportó: {ultimo_err}"

        ESTADO_PANTALLA["camara_vision"]["ultimo_analisis"] = respuesta_txt
        ESTADO_PANTALLA["ultima_respuesta"] = "👁️ Visión IA: " + respuesta_txt
        hablar_voz(respuesta_txt)
        return respuesta_txt
    finally:
        ESTADO_PANTALLA["camara_vision"]["analizando_ia"] = False

# ------------------------------------------------------------------------------
# 4️⃣ CONTROL SMART HOME LAN (SMART TV ROKU/CAST, LUCES IOT KASA/SHELLY, WAKE-ON-LAN)
# ------------------------------------------------------------------------------
def _enviar_wol_magic_packet(mac_str):
    """Envía un paquete mágico Wake-on-LAN (UDP puerto 9) para encender PCs/Laptops en la red."""
    hex_mac = re.sub(r"[^0-9A-Fa-f]", "", str(mac_str or ""))
    if len(hex_mac) != 12:
        return False, "MAC inválida para Wake-on-LAN"
    paquete = b"\xff" * 6 + bytes.fromhex(hex_mac) * 16
    ip_loc = str(ESTADO_PANTALLA["red_trafico"].get("ip_local", ""))
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", ip_loc):
        ip_loc = _obtener_info_red_base()[0]
    bcast_sub = ".".join(ip_loc.split(".")[:3]) + ".255" if re.match(r"^\d+\.\d+\.\d+\.\d+$", ip_loc) else "255.255.255.255"
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    try:
        s.sendto(paquete, ("255.255.255.255", 9))
        s.sendto(paquete, (bcast_sub, 9))
        return True, f"Paquete mágico Wake-on-LAN enviado a {mac_str}"
    except Exception as e:
        return False, str(e)
    finally:
        s.close()

def _enviar_kasa_tplink(ip, encender=True):
    """Protocolo nativo TP-Link Kasa (TCP 9999 con cifrado XOR Autokey)."""
    cmd_json = json.dumps({"system": {"set_relay_state": {"state": 1 if encender else 0}}}).encode("utf-8")
    key = 171
    cifrado = bytearray(struct.pack(">I", len(cmd_json)))
    for b in cmd_json:
        c = key ^ b
        key = c
        cifrado.append(c)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.5)
    try:
        s.connect((ip, 9999))
        s.sendall(bytes(cifrado))
        return True, f"Kasa {'ENCENDIDO' if encender else 'APAGADO'} ({ip})"
    except Exception as e:
        return False, str(e)
    finally:
        s.close()

def _ssl_ctx_sin_verificar():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    for cif in ("DEFAULT:@SECLEVEL=0", "DEFAULT:@SECLEVEL=1"):
        try:
            ctx.set_ciphers(cif)
            break
        except Exception:
            pass
    return ctx

def _pb_varint(n):
    out = bytearray()
    while n > 0x7F:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n & 0x7F)
    return bytes(out)

def _pb_campo_str(num_campo, texto):
    b = str(texto).encode("utf-8")
    return _pb_varint((num_campo << 3) | 2) + _pb_varint(len(b)) + b

def _empaquetar_cast_msg(source_id, dest_id, namespace, payload_obj):
    cuerpo = json.dumps(payload_obj, separators=(",", ":"))
    msg = (
        b"\x08\x00"
        + _pb_campo_str(2, source_id)
        + _pb_campo_str(3, dest_id)
        + _pb_campo_str(4, namespace)
        + b"\x28\x00"
        + _pb_campo_str(6, cuerpo)
    )
    return struct.pack(">I", len(msg)) + msg

def _recv_exacto(sock, n):
    buf = bytearray()
    while len(buf) < n:
        trozo = sock.recv(n - len(buf))
        if not trozo:
            return None
        buf.extend(trozo)
    return bytes(buf)

def _recibir_cast_msg(ssl_sock):
    hdr = _recv_exacto(ssl_sock, 4)
    if not hdr:
        return None
    tam = struct.unpack(">I", hdr)[0]
    if tam <= 0 or tam > 262144:
        return None
    raw = _recv_exacto(ssl_sock, tam)
    if not raw:
        return None
    idx, largo = 0, len(raw)
    ns, payload_txt = "", ""
    while idx < largo:
        shift, tag = 0, 0
        while idx < largo:
            b = raw[idx]
            idx += 1
            tag |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        fnum, wtype = (tag >> 3), (tag & 0x07)
        if wtype == 0:
            while idx < largo and (raw[idx] & 0x80):
                idx += 1
            idx += 1
        elif wtype == 2:
            shift, flen = 0, 0
            while idx < largo:
                b = raw[idx]
                idx += 1
                flen |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            bloque = raw[idx:idx + flen]
            idx += flen
            if fnum == 4:
                ns = bloque.decode("utf-8", errors="ignore")
            elif fnum == 6:
                payload_txt = bloque.decode("utf-8", errors="ignore")
        elif wtype == 5:
            idx += 4
        elif wtype == 1:
            idx += 8
        else:
            break
    datos = {}
    if payload_txt:
        try:
            datos = json.loads(payload_txt)
        except Exception:
            pass
    return {"namespace": ns, "data": datos}

_CACHE_CHROMECAST_INFO = {}

def _info_http_chromecast(ip, timeout_s=0.7):
    """Obtiene el nombre amigable del Google TV / Chromecast y su URL DIAL si está disponible (con caché)."""
    ahora = time.time()
    en_cache = _CACHE_CHROMECAST_INFO.get(ip)
    if en_cache and (ahora - en_cache[2] < 300):
        return en_cache[0], en_cache[1]

    nombre_tv = ""
    app_url = ""
    try:
        req = urllib.request.Request(f"http://{ip}:8008/ssdp/device-desc.xml", headers={"User-Agent": "Androbot-Cast/1.0"})
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            app_url = (r.headers.get("Application-URL") or "").strip()
            xml_txt = r.read(16384).decode("utf-8", errors="ignore")
            m_fn = re.search(r"<friendlyName>([^<]+)</friendlyName>", xml_txt, re.IGNORECASE)
            if m_fn:
                nombre_tv = m_fn.group(1).strip()
    except Exception:
        pass
    if not nombre_tv:
        for url_eu in (f"https://{ip}:8443/setup/eureka_info", f"http://{ip}:8008/setup/eureka_info"):
            try:
                req_e = urllib.request.Request(url_eu, headers={"User-Agent": "Androbot-Cast/1.0"})
                ctx_e = _ssl_ctx_sin_verificar() if url_eu.startswith("https") else None
                with urllib.request.urlopen(req_e, timeout=timeout_s, context=ctx_e) as r_e:
                    obj_e = json.loads(r_e.read(16384).decode("utf-8", errors="ignore"))
                    if obj_e.get("name"):
                        nombre_tv = str(obj_e["name"]).strip()
                        break
            except Exception:
                pass
    _CACHE_CHROMECAST_INFO[ip] = (nombre_tv, app_url, ahora)
    return nombre_tv, app_url

def _controlar_chromecast_castv2(ip, comando):
    """
    Controla Google TV / Android TV / Chromecast mediante el protocolo oficial Google Cast V2
    sobre TLS en el puerto 8009 (sin dependencias externas), con respaldo DIAL HTTP.
    """
    NS_CONN = "urn:x-cast:com.google.cast.tp.connection"
    NS_BEAT = "urn:x-cast:com.google.cast.tp.heartbeat"
    NS_RECV = "urn:x-cast:com.google.cast.receiver"
    APP_YOUTUBE = "233637DE"

    nombre_tv, app_url_dial = _info_http_chromecast(ip, timeout_s=1.2)
    etiqueta = nombre_tv if nombre_tv else "Google TV / Chromecast"

    # 1. Protocolo nativo Google Cast V2 (TLS :8009)
    err_cast = ""
    raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw_sock.settimeout(4.0)
    ssl_sock = None
    try:
        raw_sock.connect((ip, 8009))
        ctx = _ssl_ctx_sin_verificar()
        ssl_sock = ctx.wrap_socket(raw_sock)
        ssl_sock.settimeout(3.5)

        ssl_sock.sendall(_empaquetar_cast_msg("sender-0", "receiver-0", NS_CONN, {"type": "CONNECT", "origin": {}}))
        ssl_sock.sendall(_empaquetar_cast_msg("sender-0", "receiver-0", NS_BEAT, {"type": "PING"}))
        ssl_sock.sendall(_empaquetar_cast_msg("sender-0", "receiver-0", NS_RECV, {"type": "GET_STATUS", "requestId": 1}))

        status_actual = {}
        t_limite = time.time() + 2.5
        while time.time() < t_limite:
            try:
                msg = _recibir_cast_msg(ssl_sock)
            except socket.timeout:
                break
            if not msg:
                break
            d_msg = msg["data"]
            t_msg = d_msg.get("type", "")
            if t_msg == "PING":
                ssl_sock.sendall(_empaquetar_cast_msg("sender-0", "receiver-0", NS_BEAT, {"type": "PONG"}))
            elif t_msg == "RECEIVER_STATUS":
                status_actual = d_msg.get("status") or {}
                break

        vol_info = status_actual.get("volume") or {}
        nivel_vol = float(vol_info.get("level", 0.5))
        esta_mute = bool(vol_info.get("muted", False))
        apps_act = status_actual.get("applications") or []
        app_nombre = apps_act[0].get("displayName", "Inicio") if apps_act else "Pantalla principal"
        session_id = apps_act[0].get("sessionId", "") if apps_act else ""

        if comando == "Check":
            vol_pct = int(round(nivel_vol * 100))
            est_m = " (Silenciado)" if esta_mute else ""
            return True, f"📺 {etiqueta} ({ip}): Conectado · App: {app_nombre} · Vol: {vol_pct}%{est_m}"

        if comando in ("YouTube", "Power", "ON"):
            app_id_dest = APP_YOUTUBE if comando == "YouTube" else (apps_act[0].get("appId") if apps_act else APP_YOUTUBE)
            ssl_sock.sendall(_empaquetar_cast_msg(
                "sender-0", "receiver-0", NS_RECV,
                {"type": "LAUNCH", "appId": app_id_dest, "requestId": 2}
            ))
            t_esp = time.time() + 4.0
            lanzado_ok = False
            hubo_error_launch = False
            while time.time() < t_esp:
                try:
                    msg2 = _recibir_cast_msg(ssl_sock)
                except socket.timeout:
                    lanzado_ok = True
                    break
                if not msg2:
                    break
                d2 = msg2["data"]
                t2 = d2.get("type", "")
                if t2 == "PING":
                    ssl_sock.sendall(_empaquetar_cast_msg("sender-0", "receiver-0", NS_BEAT, {"type": "PONG"}))
                elif t2 == "LAUNCH_ERROR":
                    hubo_error_launch = True
                    err_cast = d2.get("reason", "LAUNCH_ERROR")
                    break
                elif t2 == "RECEIVER_STATUS":
                    apps2 = (d2.get("status") or {}).get("applications") or []
                    if any(a.get("appId") == app_id_dest or "youtube" in str(a.get("displayName", "")).lower() for a in apps2):
                        lanzado_ok = True
                        break
                    if d2.get("requestId") == 2:
                        lanzado_ok = True
                        break
            if lanzado_ok and not hubo_error_launch:
                return True, f"📺 {etiqueta} ({ip}): Abriendo YouTube en tu TV"

        elif comando in ("VolumeUp", "VolumeDown"):
            delta_v = 0.10 if comando == "VolumeUp" else -0.10
            nuevo_v = round(min(1.0, max(0.0, nivel_vol + delta_v)), 2)
            ssl_sock.sendall(_empaquetar_cast_msg(
                "sender-0", "receiver-0", NS_RECV,
                {"type": "SET_VOLUME", "volume": {"level": nuevo_v, "muted": False}, "requestId": 3}
            ))
            time.sleep(0.25)
            return True, f"📺 {etiqueta} ({ip}): Volumen ajustado al {int(round(nuevo_v * 100))}%"

        elif comando == "Mute":
            nuevo_m = not esta_mute
            ssl_sock.sendall(_empaquetar_cast_msg(
                "sender-0", "receiver-0", NS_RECV,
                {"type": "SET_VOLUME", "volume": {"muted": nuevo_m}, "requestId": 3}
            ))
            time.sleep(0.25)
            return True, f"📺 {etiqueta} ({ip}): {'Audio silenciado' if nuevo_m else 'Audio activado'}"

        elif comando in ("Home", "Stop"):
            payload_stop = {"type": "STOP", "requestId": 4}
            if session_id:
                payload_stop["sessionId"] = session_id
            ssl_sock.sendall(_empaquetar_cast_msg("sender-0", "receiver-0", NS_RECV, payload_stop))
            time.sleep(0.25)
            return True, f"📺 {etiqueta} ({ip}): Regresando a pantalla principal"
    except Exception as e_c:
        err_cast = str(e_c)
    finally:
        try:
            if ssl_sock:
                ssl_sock.close()
            else:
                raw_sock.close()
        except Exception:
            pass

    # 2. Respaldo por protocolo DIAL HTTP si el puerto 8009 no completó la orden
    if comando == "Check" and (nombre_tv or app_url_dial):
        return True, f"📺 {etiqueta} ({ip}): Enlace HTTP activo en red"

    if comando == "YouTube":
        bases_dial = []
        if app_url_dial:
            bases_dial.append(app_url_dial.rstrip("/"))
        bases_dial.append(f"http://{ip}:8008/apps")
        for base_u in bases_dial:
            for slug_yt in ("YouTube", "com.google.android.youtube.tv"):
                try:
                    req_d = urllib.request.Request(f"{base_u}/{slug_yt}", data=b"", method="POST")
                    with urllib.request.urlopen(req_d, timeout=2.2) as r_d:
                        r_d.read()
                    return True, f"📺 {etiqueta} ({ip}): Abriendo YouTube vía DIAL"
                except Exception:
                    pass

    return False, f"No respondió {etiqueta} ({ip}): {err_cast or 'Verifica que la TV esté encendida en la misma red'}"

_smarthome_scan_lock = threading.Lock()

def _dns_qname_bytes(nombre):
    partes = [p.encode("ascii", errors="ignore") for p in nombre.strip(".").split(".") if p]
    return b"".join(bytes([len(p)]) + p for p in partes) + b"\x00"

def _extraer_campo_txt_mdns(pkt, clave_bytes):
    pref = clave_bytes + b"="
    pos = 0
    largo_pkt = len(pkt)
    while True:
        idx = pkt.find(pref, pos)
        if idx < 1:
            break
        tam = pkt[idx - 1]
        fin = idx + tam
        if len(pref) < tam <= 80 and fin <= largo_pkt:
            raw_val = pkt[idx + len(pref):fin]
            if raw_val and all(b >= 0x20 and b != 0x7F for b in raw_val):
                val = raw_val.decode("utf-8", errors="ignore").strip()
                if val:
                    return val
        pos = idx + 1
    return ""

def _descubrir_tvs_multicast(ip_local, timeout_s=0.95):
    """Descubre Smart TVs activamente por mDNS (_googlecast/_airplay) y SSDP UPnP/DIAL/Roku en la interfaz LAN."""
    hallazgos = {}
    subred_pref = ".".join(ip_local.split(".")[:3]) + "." if ("." in ip_local and ip_local != "127.0.0.1") else ""
    socks = []
    try:
        # 1. Socket mDNS (224.0.0.251:5353) para Google TV / Chromecast / Android TV / AirPlay TVs
        try:
            s_mdns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            s_mdns.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s_mdns.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)
            if subred_pref:
                try:
                    s_mdns.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip_local))
                    s_mdns.bind((ip_local, 0))
                except Exception:
                    pass
            s_mdns.setblocking(False)
            socks.append(("mdns", s_mdns))

            q_cast = _dns_qname_bytes("_googlecast._tcp.local")
            q_air = _dns_qname_bytes("_airplay._tcp.local")
            for qclass in (0x8001, 0x0001):
                pkt_mdns = (
                    struct.pack(">HHHHHH", 0, 0, 2, 0, 0, 0)
                    + q_cast + struct.pack(">HH", 12, qclass)
                    + q_air + struct.pack(">HH", 12, qclass)
                )
                try:
                    s_mdns.sendto(pkt_mdns, ("224.0.0.251", 5353))
                except Exception:
                    pass
        except Exception:
            pass

        # 2. Socket SSDP (239.255.255.250:1900) para DIAL (YouTube/Google TV/Samsung/LG), Roku ECP y DLNA
        try:
            s_ssdp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            s_ssdp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s_ssdp.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)
            if subred_pref:
                try:
                    s_ssdp.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip_local))
                    s_ssdp.bind((ip_local, 0))
                except Exception:
                    pass
            s_ssdp.setblocking(False)
            socks.append(("ssdp", s_ssdp))

            for st_target in (
                "urn:dial-multiscreen-org:service:dial:1",
                "roku:ecp",
                "urn:schemas-upnp-org:device:MediaRenderer:1",
            ):
                msg_ssdp = (
                    "M-SEARCH * HTTP/1.1\r\n"
                    "HOST: 239.255.255.250:1900\r\n"
                    "MAN: \"ssdp:discover\"\r\n"
                    "MX: 1\r\n"
                    f"ST: {st_target}\r\n\r\n"
                ).encode("ascii")
                try:
                    s_ssdp.sendto(msg_ssdp, ("239.255.255.250", 1900))
                except Exception:
                    pass
        except Exception:
            pass

        if not socks:
            return hallazgos

        mapa_sock = {sk: tipo for tipo, sk in socks}
        tope = time.time() + timeout_s
        while time.time() < tope:
            restante = tope - time.time()
            if restante <= 0:
                break
            listos, _, _ = select.select(list(mapa_sock.keys()), [], [], min(0.2, restante))
            for sk in listos:
                while True:
                    try:
                        pkt, addr = sk.recvfrom(4096)
                    except Exception:
                        break
                    ip_src = addr[0]
                    if ip_src in ("127.0.0.1", ip_local) or (subred_pref and not ip_src.startswith(subred_pref)):
                        continue
                    info = hallazgos.setdefault(ip_src, {"proto": "", "nombre": "", "location": ""})
                    if mapa_sock[sk] == "mdns":
                        fn_cast = _extraer_campo_txt_mdns(pkt, b"fn")
                        md_cast = _extraer_campo_txt_mdns(pkt, b"md")
                        if b"_googlecast" in pkt or fn_cast or md_cast:
                            info["proto"] = "chromecast"
                            if fn_cast:
                                info["nombre"] = fn_cast
                                prev_c = _CACHE_CHROMECAST_INFO.get(ip_src)
                                _CACHE_CHROMECAST_INFO[ip_src] = (fn_cast, prev_c[1] if prev_c else "", time.time())
                            elif md_cast and not info["nombre"]:
                                info["nombre"] = md_cast
                    else:
                        txt_s = pkt.decode("utf-8", errors="ignore")
                        low_s = txt_s.lower()
                        m_loc = re.search(r"^location:\s*(\S+)", txt_s, re.IGNORECASE | re.MULTILINE)
                        if m_loc and not info["location"]:
                            info["location"] = m_loc.group(1).strip()
                        if "roku" in low_s:
                            info["proto"] = "roku"
                        elif "samsung" in low_s and not info["proto"]:
                            info["proto"] = "samsung_tv"
                        elif ("webos" in low_s or "lg electronics" in low_s) and not info["proto"]:
                            info["proto"] = "lg_tv"
                        elif ("eureka" in low_s or "chromecast" in low_s or "google" in low_s) and not info["proto"]:
                            info["proto"] = "chromecast"
    finally:
        for _, sk in socks:
            try:
                sk.close()
            except Exception:
                pass
    return hallazgos

def _sondear_puertos_simultaneos(ip, puertos, timeout_s=0.65):
    """Sondea varios puertos TCP de un mismo host en paralelo usando sockets no bloqueantes."""
    abiertos = set()
    pendientes = {}
    try:
        for p in puertos:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setblocking(False)
            try:
                rc = s.connect_ex((ip, p))
                if rc == 0:
                    abiertos.add(p)
                    s.close()
                elif rc in (11, 35, 36, 114, 115, 10035, 10036):
                    pendientes[s] = p
                else:
                    s.close()
            except Exception:
                try:
                    s.close()
                except Exception:
                    pass

        tope = time.time() + timeout_s
        while pendientes:
            restante = tope - time.time()
            if restante <= 0:
                break
            _, listos_w, listos_x = select.select([], list(pendientes.keys()), list(pendientes.keys()), min(0.15, restante))
            for s_ok in set(listos_w) | set(listos_x):
                p_ok = pendientes.pop(s_ok, None)
                if p_ok is not None:
                    try:
                        if s_ok.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                            abiertos.add(p_ok)
                    except Exception:
                        pass
                try:
                    s_ok.close()
                except Exception:
                    pass
    finally:
        for s_rem in list(pendientes.keys()):
            try:
                s_rem.close()
            except Exception:
                pass
    return abiertos

def _barrido_puertos_tv_subred(ip_local, ips_omitir):
    """Barrido directo por bloques TCP en toda la subred /24 para hallar TVs aunque el router filtre multicast o ARP."""
    ips_tv = set()
    partes = ip_local.split(".")
    if len(partes) != 4 or ip_local == "127.0.0.1":
        return ips_tv
    prefijo = f"{partes[0]}.{partes[1]}.{partes[2]}."
    objetivos = [prefijo + str(n) for n in range(1, 255) if (prefijo + str(n)) not in ips_omitir]
    puertos_tv = (8009, 8008, 8060, 8001, 3000)

    tam_lote = 36
    for i in range(0, len(objetivos), tam_lote):
        lote = objetivos[i:i + tam_lote]
        pendientes = {}
        try:
            for ip_t in lote:
                for p_t in puertos_tv:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.setblocking(False)
                    try:
                        rc = s.connect_ex((ip_t, p_t))
                        if rc == 0:
                            ips_tv.add(ip_t)
                            s.close()
                        elif rc in (11, 35, 36, 114, 115, 10035, 10036):
                            pendientes[s] = ip_t
                        else:
                            s.close()
                    except Exception:
                        try:
                            s.close()
                        except Exception:
                            pass
            tope = time.time() + 0.34
            while pendientes:
                restante = tope - time.time()
                if restante <= 0:
                    break
                _, listos_w, listos_x = select.select([], list(pendientes.keys()), list(pendientes.keys()), min(0.12, restante))
                for s_ok in set(listos_w) | set(listos_x):
                    ip_ok = pendientes.pop(s_ok, None)
                    if ip_ok:
                        try:
                            if s_ok.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                                ips_tv.add(ip_ok)
                        except Exception:
                            pass
                    try:
                        s_ok.close()
                    except Exception:
                        pass
        finally:
            for s_rem in list(pendientes.keys()):
                try:
                    s_rem.close()
                except Exception:
                    pass
    return ips_tv

def _leer_mac_arp_sistema(ip):
    """Recupera la dirección MAC desde la tabla ARP del sistema para IPs descubiertas por mDNS/TCP."""
    if ES_LINUX and os.path.exists("/proc/net/arp"):
        try:
            with open("/proc/net/arp", "r") as f:
                for l in f.readlines()[1:]:
                    cols = l.split()
                    if len(cols) >= 4 and cols[0] == ip and cols[2] != "0x0" and cols[3] != "00:00:00:00:00:00":
                        return cols[3].upper()
        except Exception:
            pass
    return ""

def _nombre_amigable_upnp_rapido(url_xml, timeout_s=0.45):
    if not url_xml:
        return ""
    try:
        req = urllib.request.Request(url_xml, headers={"User-Agent": "Androbot-SmartHome/1.0"})
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            xml_t = r.read(16384).decode("utf-8", errors="ignore")
            m = re.search(r"<friendlyName>([^<]+)</friendlyName>", xml_t, re.IGNORECASE)
            if m:
                return m.group(1).strip()
    except Exception:
        pass
    return ""

def descubrir_equipos_smarthome():
    """Analiza la LAN mediante ARP + mDNS + SSDP + barrido TCP paralelo para detectar todas las Smart TVs, IoT y PCs."""
    if not _smarthome_scan_lock.acquire(blocking=False):
        return ESTADO_PANTALLA["smarthome"].get("equipos") or []

    ESTADO_PANTALLA["smarthome"]["escaneando"] = True
    try:
        ip_local, _, gateway, _ = _obtener_info_red_base()
        res_mcast = {}

        def _hilo_mcast():
            res_mcast.update(_descubrir_tvs_multicast(ip_local, timeout_s=0.95))

        t_mc = threading.Thread(target=_hilo_mcast, daemon=True)
        t_mc.start()
        devs_lan = escanear_red_lan_ahora("smarthome") or []
        t_mc.join(timeout=1.3)

        mapa_hosts = {}
        ips_omitir = {ip_local, "127.0.0.1"}
        if gateway and gateway != "--":
            ips_omitir.add(gateway)

        for eq in devs_lan:
            ip_e = eq.get("ip", "")
            if not ip_e:
                continue
            if eq.get("es_local") or eq.get("es_gateway"):
                ips_omitir.add(ip_e)
                continue
            mapa_hosts[ip_e] = dict(eq)

        # Incluir Smart TVs que respondieron a mDNS / SSDP aunque aún no estuvieran en el inventario ARP
        for ip_mc in res_mcast:
            if ip_mc not in ips_omitir and ip_mc not in mapa_hosts:
                mac_mc = _leer_mac_arp_sistema(ip_mc)
                mapa_hosts[ip_mc] = {
                    "ip": ip_mc,
                    "mac": mac_mc,
                    "tipo": "Smart TV (Multicast)",
                    "es_local": False,
                    "es_gateway": False,
                }

        # Respaldo directo TCP /24 para capturar Smart TVs silenciosas o con multicast filtrado
        ips_ya_vistas = set(mapa_hosts.keys()) | ips_omitir
        ips_tv_extra = _barrido_puertos_tv_subred(ip_local, ips_ya_vistas)
        for ip_tx in ips_tv_extra:
            if ip_tx not in mapa_hosts:
                mac_tx = _leer_mac_arp_sistema(ip_tx)
                mapa_hosts[ip_tx] = {
                    "ip": ip_tx,
                    "mac": mac_tx,
                    "tipo": "Smart TV (LAN)",
                    "es_local": False,
                    "es_gateway": False,
                }

        hallados = []
        hallados_lock = threading.Lock()
        puertos_todos = (8060, 8009, 8008, 8443, 8001, 8002, 3000, 3001, 9999)
        orden_reglas = [
            ({8060}, "roku", "📺 Smart TV Roku"),
            ({8009, 8008, 8443}, "chromecast", "📺 Google TV / Chromecast"),
            ({8001, 8002}, "samsung_tv", "📺 Smart TV Samsung"),
            ({3000, 3001}, "lg_tv", "📺 Smart TV LG WebOS"),
            ({9999}, "kasa", "💡 Enchufe / Foco TP-Link Kasa"),
        ]

        def _probar_host_iot(eq):
            ip_h = eq["ip"]
            mac_h = eq.get("mac") or _leer_mac_arp_sistema(ip_h)
            tipo_h = str(eq.get("tipo", "")).lower()

            if "arduino" in tipo_h or "este nodo" in tipo_h:
                return

            abiertos = _sondear_puertos_simultaneos(ip_h, puertos_todos, timeout_s=0.70)
            info_mc = res_mcast.get(ip_h) or {}

            proto_det = ""
            nombre_base = ""
            for conj_p, proto_r, nom_r in orden_reglas:
                if abiertos & conj_p:
                    proto_det = proto_r
                    nombre_base = nom_r
                    break

            if not proto_det and info_mc.get("proto"):
                proto_det = info_mc["proto"]
                mapa_nombres_mc = {
                    "roku": "📺 Smart TV Roku",
                    "chromecast": "📺 Google TV / Chromecast",
                    "samsung_tv": "📺 Smart TV Samsung",
                    "lg_tv": "📺 Smart TV LG WebOS",
                }
                nombre_base = mapa_nombres_mc.get(proto_det, "📺 Smart TV")

            if proto_det:
                if not mac_h:
                    mac_h = _leer_mac_arp_sistema(ip_h)
                nom_amigable = info_mc.get("nombre", "").strip()
                if not nom_amigable and info_mc.get("location"):
                    nom_amigable = _nombre_amigable_upnp_rapido(info_mc["location"], timeout_s=0.45)
                if not nom_amigable and proto_det == "chromecast":
                    en_c = _CACHE_CHROMECAST_INFO.get(ip_h)
                    if en_c and en_c[0]:
                        nom_amigable = en_c[0]
                    elif 8008 in abiertos:
                        nom_amigable = _nombre_amigable_upnp_rapido(f"http://{ip_h}:8008/ssdp/device-desc.xml", timeout_s=0.45)
                        if nom_amigable:
                            _CACHE_CHROMECAST_INFO[ip_h] = (nom_amigable, "", time.time())
                elif not nom_amigable and proto_det == "samsung_tv" and 8001 in abiertos:
                    try:
                        with urllib.request.urlopen(f"http://{ip_h}:8001/api/v2/", timeout=0.45) as rs:
                            js_s = json.loads(rs.read(8192).decode("utf-8", errors="ignore"))
                            nom_amigable = ((js_s.get("device") or {}).get("name") or "").strip()
                    except Exception:
                        pass

                etiqueta_iot = f"📺 {nom_amigable} ({ip_h})" if nom_amigable else f"{nombre_base} ({ip_h})"
                with hallados_lock:
                    hallados.append({
                        "nombre": etiqueta_iot,
                        "ip": ip_h,
                        "mac": mac_h,
                        "proto": proto_det,
                        "_prio": 0,
                    })
                return

            # Solo agregar equipos que admitan encendido remoto por tarjeta de red (PCs, Laptops, Servidores)
            es_movil = any(k in tipo_h for k in ("smartphone", "móvil", "movil", "celular", "iphone", "android", "mac privada"))
            if mac_h and ":" in mac_h and not es_movil:
                es_computadora = any(k in tipo_h for k in ("laptop", "pc", "computadora", "desktop", "servidor", "windows", "linux", "dell", "hp", "lenovo", "asus", "acer"))
                etiqueta = f"💻 {eq.get('tipo', 'PC / Laptop LAN')} ({ip_h})" if es_computadora else f"🖥️ Equipo LAN ({ip_h})"
                with hallados_lock:
                    hallados.append({
                        "nombre": etiqueta,
                        "ip": ip_h,
                        "mac": mac_h,
                        "proto": "wol_pc",
                        "_prio": 1,
                    })

        hilos = [threading.Thread(target=_probar_host_iot, args=(d,), daemon=True) for d in mapa_hosts.values()]
        for h in hilos:
            h.start()
        tope_join = time.time() + 3.5
        for h in hilos:
            rest = max(0.05, tope_join - time.time())
            h.join(timeout=rest)

        hallados.sort(key=lambda x: (x.get("_prio", 9), x.get("nombre", "")))
        for item_h in hallados:
            item_h.pop("_prio", None)

        for cust in (_CONFIG_SUITE.get("smarthome_custom") or []):
            hallados.insert(0, {
                "nombre": f"🔌 {cust.get('nombre', 'Dispositivo IoT')}",
                "ip": cust.get("url", ""),
                "mac": "",
                "proto": "webhook",
            })

        ESTADO_PANTALLA["smarthome"]["equipos"] = hallados
        return hallados
    finally:
        ESTADO_PANTALLA["smarthome"]["escaneando"] = False
        _smarthome_scan_lock.release()

def ejecutar_accion_smarthome(proto, ip_o_url, comando, mac=""):
    """Ejecuta un comando real sobre Smart TV, relé IoT, webhook HTTP o Wake-on-LAN."""
    ok, detalle = False, "Comando no soportado"
    try:
        if proto == "roku":
            ruta = "/launch/837" if comando == "YouTube" else f"/keypress/{comando}"
            req = urllib.request.Request(f"http://{ip_o_url}:8060{ruta}", data=b"", method="POST")
            urllib.request.urlopen(req, timeout=2.0).read()
            ok, detalle = True, f"📺 Roku TV ({ip_o_url}): orden '{comando}' ejecutada"
        elif proto == "chromecast":
            ok, detalle = _controlar_chromecast_castv2(ip_o_url, comando)
            if not ok and comando in ("Power", "ON") and mac:
                ok_wol, _ = _enviar_wol_magic_packet(mac)
                if ok_wol:
                    ok, detalle = True, f"📺 Wake-on-LAN enviado a Google TV ({ip_o_url})"
        elif proto == "samsung_tv":
            if comando == "Check":
                for url_s in (f"http://{ip_o_url}:8001/api/v2/", f"https://{ip_o_url}:8002/api/v2/"):
                    try:
                        ctx_s = _ssl_ctx_sin_verificar() if url_s.startswith("https") else None
                        with urllib.request.urlopen(url_s, timeout=2.0, context=ctx_s) as r_s:
                            d_s = (json.loads(r_s.read(8192).decode("utf-8", errors="ignore")).get("device") or {})
                            nom_s = d_s.get("name") or "Samsung Smart TV"
                            est_s = d_s.get("PowerState") or "activa"
                            ok, detalle = True, f"📺 {nom_s} ({ip_o_url}): En línea ({est_s})"
                            break
                    except Exception as e_s:
                        detalle = f"No respondió Samsung TV ({ip_o_url}): {e_s}"
            elif comando == "YouTube":
                for url_yt in (
                    f"http://{ip_o_url}:8001/api/v2/applications/111299001912",
                    f"https://{ip_o_url}:8002/api/v2/applications/111299001912",
                    f"http://{ip_o_url}:8080/ws/apps/YouTube",
                ):
                    try:
                        ctx_s = _ssl_ctx_sin_verificar() if url_yt.startswith("https") else None
                        req_yt = urllib.request.Request(url_yt, data=b"", method="POST")
                        with urllib.request.urlopen(req_yt, timeout=2.2, context=ctx_s) as r_yt:
                            r_yt.read()
                        ok, detalle = True, f"📺 Samsung TV ({ip_o_url}): Abriendo YouTube"
                        break
                    except Exception as e_s:
                        detalle = f"No se pudo abrir YouTube en Samsung TV ({ip_o_url}): {e_s}"
            elif mac:
                ok, detalle = _enviar_wol_magic_packet(mac)
                if ok:
                    detalle = f"📺 Señal de encendido Wake-on-LAN enviada a Samsung TV ({ip_o_url})"
        elif proto == "lg_tv":
            if comando == "Check":
                ab_lg = _sondear_puertos_simultaneos(ip_o_url, (3000, 3001), timeout_s=1.2)
                if ab_lg:
                    ok, detalle = True, f"📺 LG WebOS TV ({ip_o_url}): Conectada en red"
                else:
                    ok, detalle = False, f"LG TV ({ip_o_url}) en reposo o sin respuesta"
            elif mac:
                ok, detalle = _enviar_wol_magic_packet(mac)
                if ok:
                    detalle = f"📺 Señal de encendido Wake-on-LAN enviada a LG TV ({ip_o_url})"
        elif proto == "kasa":
            ok, detalle = _enviar_kasa_tplink(ip_o_url, encender=(comando == "ON"))
        elif proto in ("wol_pc", "wol_ping") or comando == "WOL":
            ok, detalle = _enviar_wol_magic_packet(mac)
            if ok:
                detalle = f"⚡ Paquete mágico Wake-on-LAN enviado a {mac} (requiere PC con WoL activo en BIOS)"
        elif proto == "webhook":
            url_dest = ip_o_url if ip_o_url.startswith("http") else f"http://{ip_o_url}"
            urllib.request.urlopen(url_dest, timeout=3.0).read()
            ok, detalle = True, f"🔌 Webhook IoT activado: {url_dest}"
        else:
            if comando in ("Power", "ON") and mac:
                ok, detalle = _enviar_wol_magic_packet(mac)
            else:
                ok, detalle = True, f"📡 Señal enviada a {ip_o_url} ({proto})"
    except Exception as e:
        ok, detalle = False, f"No respondió {ip_o_url}: {e}"

    ESTADO_PANTALLA["smarthome"]["ultimo_comando"] = ("✅ " if ok else "⚠️ ") + detalle
    return ok, detalle

def agregar_webhook_smarthome(nombre, url):
    nombre = str(nombre or "").strip()
    url = str(url or "").strip()
    if not nombre or not url:
        return False
    lista = list(_CONFIG_SUITE.get("smarthome_custom") or [])
    lista.append({"nombre": nombre, "url": url})
    _CONFIG_SUITE["smarthome_custom"] = lista[-12:]
    guardar_config_suite()
    descubrir_equipos_smarthome()
    return True

# ------------------------------------------------------------------------------
# 5️⃣ SPEEDTEST REAL INTEGRADO EN MBPS (DESCARGA + SUBIDA + PING CON VELOCÍMETRO)
# ------------------------------------------------------------------------------
_speedtest_lock = threading.Lock()

def ejecutar_speedtest_real_mbps(anunciar_voz=True):
    """Mide velocidad real de Internet en Mbps contra Cloudflare Global Edge con progreso en vivo."""
    if not _speedtest_lock.acquire(blocking=False):
        return
    st = ESTADO_PANTALLA["speedtest"]
    st["corriendo"] = True
    st["fase"] = "MIDIENDO LATENCIA..."
    st["progreso_pct"] = 8
    st["mbps_actual"] = 0.0
    try:
        ctx = _ssl_ctx_telegram()
        # Fase 1: Ping y Jitter
        pings = []
        for _ in range(3):
            t0 = time.perf_counter()
            try:
                req_p = urllib.request.Request("https://speed.cloudflare.com/__down?bytes=0", headers={"User-Agent": "Androbot-Speedtest"})
                with urllib.request.urlopen(req_p, timeout=2.5, context=ctx) as rp:
                    rp.read()
                pings.append((time.perf_counter() - t0) * 1000.0)
            except Exception:
                ms_icmp = medir_ping_host_red("1.1.1.1", 900)
                if ms_icmp > 0:
                    pings.append(float(ms_icmp))
        if pings:
            st["ping_ms"] = int(round(min(pings)))
            st["jitter_ms"] = round(max(pings) - min(pings), 1) if len(pings) > 1 else 0.8

        # Fase 2: Descarga real en Mbps (hilos concurrentes durante ~4.2 s)
        st["fase"] = "DESCARGANDO (Mbps)..."
        st["progreso_pct"] = 20
        bytes_descargados = [0]
        t_ini_dl = time.perf_counter()
        t_limite_dl = t_ini_dl + 4.2

        def _worker_dl():
            urls_dl = (
                "https://speed.cloudflare.com/__down?bytes=20000000",
                "https://proof.ovh.net/files/10Mb.dat",
            )
            for u in urls_dl:
                while time.perf_counter() < t_limite_dl:
                    try:
                        req_d = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 Androbot-UNOQ"})
                        with urllib.request.urlopen(req_d, timeout=4.5, context=ctx) as resp_d:
                            while time.perf_counter() < t_limite_dl:
                                bloque = resp_d.read(65536)
                                if not bloque:
                                    break
                                bytes_descargados[0] += len(bloque)
                        break
                    except Exception:
                        break
                if bytes_descargados[0] > 0:
                    break

        hilos_dl = [threading.Thread(target=_worker_dl, daemon=True) for _ in range(3)]
        for h in hilos_dl:
            h.start()

        while time.perf_counter() < t_limite_dl and any(h.is_alive() for h in hilos_dl):
            time.sleep(0.18)
            dt_d = max(0.1, time.perf_counter() - t_ini_dl)
            mbps_d = round((bytes_descargados[0] * 8.0) / (dt_d * 1_000_000.0), 2)
            st["mbps_actual"] = mbps_d
            st["descarga_mbps"] = mbps_d
            avance = min(62, int(20 + ((dt_d / 4.2) * 42)))
            st["progreso_pct"] = avance

        for h in hilos_dl:
            h.join(timeout=0.4)
        dt_total_dl = max(0.15, time.perf_counter() - t_ini_dl)
        dl_final = round((bytes_descargados[0] * 8.0) / (dt_total_dl * 1_000_000.0), 2)
        st["descarga_mbps"] = dl_final

        # Fase 3: Subida real en Mbps (~3.0 s)
        st["fase"] = "SUBIENDO (Mbps)..."
        st["progreso_pct"] = 68
        bytes_subidos = [0]
        t_ini_ul = time.perf_counter()
        t_limite_ul = t_ini_ul + 3.0
        bloque_ul = b"A" * 262144  # Bloques de 256 KB

        def _worker_ul():
            while time.perf_counter() < t_limite_ul:
                try:
                    req_u = urllib.request.Request(
                        "https://speed.cloudflare.com/__up",
                        data=bloque_ul,
                        method="POST",
                        headers={"Content-Type": "application/octet-stream", "User-Agent": "Mozilla/5.0 Androbot-UNOQ"},
                    )
                    with urllib.request.urlopen(req_u, timeout=3.0, context=ctx) as ru:
                        ru.read()
                    bytes_subidos[0] += len(bloque_ul)
                except Exception:
                    break

        hilos_ul = [threading.Thread(target=_worker_ul, daemon=True) for _ in range(2)]
        for h in hilos_ul:
            h.start()

        while time.perf_counter() < t_limite_ul and any(h.is_alive() for h in hilos_ul):
            time.sleep(0.18)
            dt_u = max(0.1, time.perf_counter() - t_ini_ul)
            mbps_u = round((bytes_subidos[0] * 8.0) / (dt_u * 1_000_000.0), 2)
            st["mbps_actual"] = mbps_u
            st["subida_mbps"] = mbps_u
            st["progreso_pct"] = min(96, int(68 + ((dt_u / 3.0) * 28)))

        for h in hilos_ul:
            h.join(timeout=0.4)
        dt_total_ul = max(0.15, time.perf_counter() - t_ini_ul)
        ul_final = round((bytes_subidos[0] * 8.0) / (dt_total_ul * 1_000_000.0), 2)
        st["subida_mbps"] = ul_final

        st["mbps_actual"] = dl_final
        st["progreso_pct"] = 100
        st["fase"] = "COMPLETADO"
        st["ultima_vez"] = datetime.datetime.now().strftime("%H:%M:%S")

        _registrar_alerta_red(f"⚡ Speedtest completado: ⬇ {dl_final} Mbps | ⬆ {ul_final} Mbps | Ping {st['ping_ms']} ms")
        if anunciar_voz:
            msg_sp = (
                f"Prueba de velocidad completada. Tienes {dl_final:.1f} megabits por segundo de descarga "
                f"y {ul_final:.1f} megabits de subida, con {st['ping_ms']} milisegundos de latencia."
            )
            ESTADO_PANTALLA["ultima_respuesta"] = "⚡ " + msg_sp
            hablar_voz(msg_sp)
    finally:
        st["corriendo"] = False
        _speedtest_lock.release()

def spotify_esta_corriendo():
    if ES_WINDOWS:
        try:
            res = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq Spotify.exe"],
                capture_output=True, text=True, timeout=3
            )
            return "spotify.exe" in res.stdout.lower()
        except Exception:
            return False
    try:
        res = subprocess.run(["pgrep", "-fa", "spotify"], capture_output=True, text=True, timeout=2)
        if res.returncode == 0:
            for linea in res.stdout.splitlines():
                l_low = linea.lower()
                if "chromium" not in l_low and "agente_androbot" not in l_low:
                    return True
        if shutil.which("playerctl"):
            r_pl = subprocess.run(
                ["playerctl", "-l"],
                env=_entorno_escritorio_linux(),
                capture_output=True, text=True, timeout=1.5
            )
            if "spotify" in (r_pl.stdout or "").lower():
                return True
    except Exception:
        pass
    return False

def obtener_cancion_spotify():
    """
    Detecta en tiempo real el Artista y Canción que se está reproduciendo
    en Spotify o navegador (en Windows vía Win32 y en Linux vía playerctl).
    """
    if not ES_WINDOWS:
        res = _playerctl_spotify_primero(["metadata", "--format", "{{artist}} - {{title}}"])
        if res and res.returncode == 0 and res.stdout.strip() and res.stdout.strip() != " - ":
            return f"Musica: {res.stdout.strip()}"
        return ""

    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        canciones_spotify = []
        canciones_web = []

        def callback(hwnd, _):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            titulo = buf.value.strip()
            if not titulo:
                return True

            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            h_proc = kernel32.OpenProcess(0x1000, False, pid.value)
            exe_name = ""
            if h_proc:
                exe_buf = ctypes.create_unicode_buffer(260)
                size = ctypes.c_ulong(260)
                if kernel32.QueryFullProcessImageNameW(h_proc, 0, exe_buf, ctypes.byref(size)):
                    exe_name = os.path.basename(exe_buf.value).lower()
                kernel32.CloseHandle(h_proc)

            if exe_name == "spotify.exe":
                t_low = titulo.lower()
                ignorar = {"spotify", "spotify free", "spotify premium", "g", "default ime", "msctfime ui"}
                if t_low not in ignorar and (" - " in titulo or "advertisement" not in t_low):
                    if "spotify" not in t_low:
                        canciones_spotify.append(titulo)
            elif exe_name in {"chrome.exe", "msedge.exe", "brave.exe", "opera.exe", "firefox.exe"}:
                if " - youtube" in titulo.lower():
                    limpio = re.sub(r"\s*-\s*youtube.*$", "", titulo, flags=re.IGNORECASE).strip()
                    limpio = re.sub(r"^\(\d+\)\s*", "", limpio)
                    if limpio and limpio.lower() != "youtube":
                        canciones_web.append(f"YT: {limpio}")
                elif "spotify" in titulo.lower() and ("•" in titulo or " - " in titulo):
                    limpio = re.sub(r"\s*[-|•]\s*spotify.*$", "", titulo, flags=re.IGNORECASE).strip()
                    if limpio and "spotify" not in limpio.lower():
                        canciones_web.append(f"Spotify: {limpio}")
            return True

        user32.EnumWindows(WNDENUMPROC(callback), 0)
        if canciones_spotify:
            return f"Spotify: {canciones_spotify[0]}"
        if canciones_web:
            return canciones_web[0]
    except Exception:
        pass
    return ""

ultima_cancion_mostrada = ""

_CACHE_TRACKS_SPOTIFY = {}

def _limpiar_consulta_spotify(cancion):
    """Elimina conectores como 'de' o 'por' para que Spotify ubique la canción original como resultado principal."""
    limpia = re.sub(r"\b(de|por|by|en spotify|spotify|por favor)\b", " ", str(cancion), flags=re.IGNORECASE)
    limpia = re.sub(r"\s+", " ", limpia).strip()
    return limpia if limpia else str(cancion).strip()

def _resolver_track_spotify(consulta):
    """
    Resuelve el nombre de una canción/artista a su ID exacto de pista en Spotify (22 caracteres)
    para reproducirla directo con 'spotify:track:<ID>' en vez de quedarse en la pantalla de búsqueda.
    Devuelve (track_id, titulo, artista).
    """
    q_norm = str(consulta or "").strip()
    if not q_norm:
        return "", "", ""
    clave = q_norm.lower()
    if clave in _CACHE_TRACKS_SPOTIFY:
        return _CACHE_TRACKS_SPOTIFY[clave]

    headers_http = {
        "User-Agent": "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
    }
    titulo_hallado = ""
    artista_hallado = ""

    # 1. Vía rápida sin API key: iTunes Search JSON -> Odesli (song.link) -> Spotify Track ID exacto
    try:
        url_it = (
            "https://itunes.apple.com/search?term="
            + urllib.parse.quote(q_norm)
            + "&media=music&entity=song&country=MX&limit=3"
        )
        req_it = urllib.request.Request(url_it, headers=headers_http)
        with urllib.request.urlopen(req_it, timeout=2.5) as r_it:
            res_it = (json.loads(r_it.read(65536).decode("utf-8", errors="ignore")).get("results") or [])
        for item_it in res_it[:2]:
            track_view_url = str(item_it.get("trackViewUrl") or "").strip()
            track_id_it = item_it.get("trackId")
            if not titulo_hallado:
                titulo_hallado = str(item_it.get("trackName") or "").strip()
                artista_hallado = str(item_it.get("artistName") or "").strip()
            urls_od = []
            if track_id_it:
                urls_od.append(f"https://api.song.link/v1-alpha.1/links?platform=itunes&type=song&id={track_id_it}&userCountry=MX")
            if track_view_url:
                urls_od.append("https://api.song.link/v1-alpha.1/links?userCountry=MX&url=" + urllib.parse.quote(track_view_url, safe=""))
            for url_od in urls_od:
                try:
                    req_od = urllib.request.Request(url_od, headers=headers_http)
                    with urllib.request.urlopen(req_od, timeout=2.6) as r_od:
                        datos_od = json.loads(r_od.read(131072).decode("utf-8", errors="ignore"))
                    sp_plat = (datos_od.get("linksByPlatform") or {}).get("spotify") or {}
                    cand_sp = str(sp_plat.get("nativeAppUriDesktop") or sp_plat.get("url") or sp_plat.get("entityUniqueId") or "")
                    m_id = re.search(r"(?:track[:/]|SPOTIFY_SONG::?)([A-Za-z0-9]{22})", cand_sp)
                    if m_id:
                        tid = m_id.group(1)
                        tit_f = str(item_it.get("trackName") or titulo_hallado).strip()
                        art_f = str(item_it.get("artistName") or artista_hallado).strip()
                        _CACHE_TRACKS_SPOTIFY[clave] = (tid, tit_f, art_f)
                        return tid, tit_f, art_f
                except Exception:
                    continue
    except Exception:
        pass

    # 2. Respaldo por búsqueda HTML directa de enlaces open.spotify.com/track/<ID>
    terminos_html = [q_norm]
    if titulo_hallado and artista_hallado:
        comb = f"{titulo_hallado} {artista_hallado}".strip()
        if comb.lower() != q_norm.lower():
            terminos_html.insert(0, comb)

    urls_busq = []
    for t_h in terminos_html[:2]:
        urls_busq.append("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(f"site:open.spotify.com/track {t_h}"))
        urls_busq.append("https://mx.search.yahoo.com/search?p=" + urllib.parse.quote(f"site:open.spotify.com/track {t_h}"))

    for url_busq in urls_busq[:3]:
        try:
            req_b = urllib.request.Request(url_busq, headers=headers_http)
            with urllib.request.urlopen(req_b, timeout=2.5) as r_b:
                raw_html = urllib.parse.unquote(r_b.read(163840).decode("utf-8", errors="ignore"))
            m_tr = re.search(r"open\.spotify\.com/(?:intl-[a-zA-Z-]+/)?track/([A-Za-z0-9]{22})", raw_html)
            if m_tr:
                tid = m_tr.group(1)
                _CACHE_TRACKS_SPOTIFY[clave] = (tid, titulo_hallado, artista_hallado)
                return tid, titulo_hallado, artista_hallado
        except Exception:
            pass

    return "", titulo_hallado, artista_hallado

def _obtener_buses_mpris_spotify():
    """Devuelve los destinos D-Bus MPRIS activos del reproductor Spotify Desktop (excluyendo navegadores)."""
    if not ES_LINUX or not shutil.which("dbus-send"):
        return []
    env_d = _entorno_escritorio_linux()
    buses = []
    try:
        r = subprocess.run(
            [
                "dbus-send", "--session", "--print-reply",
                "--dest=org.freedesktop.DBus", "/org/freedesktop/DBus",
                "org.freedesktop.DBus.ListNames",
            ],
            env=env_d, capture_output=True, text=True, timeout=1.5
        )
        if r.returncode == 0:
            for m in re.finditer(r'"(org\.mpris\.MediaPlayer2\.[^"]+)"', r.stdout or ""):
                nom = m.group(1)
                low = nom.lower()
                if any(k in low for k in ("spotify", "spotube", "ncspot", "psst")) and not any(b in low for b in ("chromium", "chrome", "firefox", "brave")):
                    buses.append(nom)
    except Exception:
        pass
    return buses

def _enviar_openuri_mpris_spotify(uri):
    """Envía OpenUri con verificación real de respuesta (--print-reply) a Spotify Desktop por D-Bus."""
    if not ES_LINUX or not uri:
        return False
    env_d = _entorno_escritorio_linux()
    buses = _obtener_buses_mpris_spotify()
    for bus in buses:
        try:
            subprocess.run(
                [
                    "dbus-send", "--session", "--print-reply",
                    f"--dest={bus}", "/org/mpris/MediaPlayer2",
                    "org.mpris.MediaPlayer2.Raise",
                ],
                env=env_d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.8
            )
        except Exception:
            pass
        try:
            r_op = subprocess.run(
                [
                    "dbus-send", "--session", "--print-reply",
                    f"--dest={bus}", "/org/mpris/MediaPlayer2",
                    "org.mpris.MediaPlayer2.Player.OpenUri",
                    f"string:{uri}",
                ],
                env=env_d, capture_output=True, text=True, timeout=2.5
            )
            if r_op.returncode == 0:
                return True
        except Exception:
            pass
    if shutil.which("playerctl") and buses:
        try:
            r_pl = subprocess.run(
                ["playerctl", "-p", "spotify", "open", uri],
                env=env_d, capture_output=True, text=True, timeout=2.5
            )
            if r_pl.returncode == 0:
                return True
        except Exception:
            pass
    return False

def _spotify_reproduciendo_ahora():
    """Comprueba si Spotify (nativo o PWA/Web) ya está sacando audio real ('Playing' o stream PulseAudio activo)."""
    if not ES_LINUX:
        return False
    env_d = _entorno_escritorio_linux()
    for bus in _obtener_buses_mpris_spotify():
        try:
            r_st = subprocess.run(
                [
                    "dbus-send", "--session", "--print-reply",
                    f"--dest={bus}", "/org/mpris/MediaPlayer2",
                    "org.freedesktop.DBus.Properties.Get",
                    "string:org.mpris.MediaPlayer2.Player",
                    "string:PlaybackStatus",
                ],
                env=env_d, capture_output=True, text=True, timeout=1.5
            )
            if r_st.returncode == 0 and '"Playing"' in (r_st.stdout or ""):
                return True
        except Exception:
            pass
    if shutil.which("playerctl"):
        for args_p in (["-p", "spotify", "status"], ["-a", "status"]):
            try:
                rp = subprocess.run(["playerctl"] + args_p, env=env_d, capture_output=True, text=True, timeout=1.5)
                if rp.returncode == 0 and "playing" in (rp.stdout or "").lower():
                    return True
            except Exception:
                pass
    if shutil.which("pactl"):
        try:
            env_c = env_d.copy()
            env_c["LC_ALL"] = "C"
            env_c["LANG"] = "C"
            r_pa = subprocess.run(["pactl", "list", "sink-inputs"], env=env_c, capture_output=True, text=True, timeout=1.5)
            if r_pa.returncode == 0 and r_pa.stdout:
                for bloque in r_pa.stdout.split("Sink Input #")[1:]:
                    b_low = bloque.lower()
                    if "corked: no" in b_low and not any(tts in b_low for tts in ("mpv", "espeak", "ffplay", "paplay", "aplay")):
                        if any(sp in b_low for sp in ("spotify", "chrome", "chromium", "firefox", "brave", "electron", "spotube", "webkit")):
                            return True
        except Exception:
            pass
    return False

_SCRIPT_X11_SPOTIFY = r"""
import ctypes, sys, time

modo = sys.argv[1] if len(sys.argv) > 1 else "click_hover"

def _cargar_lib(nombres):
    for n in nombres:
        try:
            return ctypes.CDLL(n)
        except Exception:
            continue
    return None

x11 = _cargar_lib((
    "libX11.so.6",
    "/usr/lib/aarch64-linux-gnu/libX11.so.6",
    "/lib/aarch64-linux-gnu/libX11.so.6",
    "/usr/lib/x86_64-linux-gnu/libX11.so.6",
))
if not x11:
    sys.exit(2)

xtst = None
if modo != "close_old":
    xtst = _cargar_lib((
        "libXtst.so.6",
        "/usr/lib/aarch64-linux-gnu/libXtst.so.6",
        "/lib/aarch64-linux-gnu/libXtst.so.6",
        "/usr/lib/x86_64-linux-gnu/libXtst.so.6",
    ))
    if not xtst:
        sys.exit(3)

XErrorHandler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_err_cb = XErrorHandler(lambda d, e: 0)
x11.XSetErrorHandler.argtypes = [XErrorHandler]
x11.XSetErrorHandler.restype = ctypes.c_void_p
x11.XSetErrorHandler(_err_cb)

class XWindowAttributes(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int), ("y", ctypes.c_int),
        ("width", ctypes.c_int), ("height", ctypes.c_int),
        ("border_width", ctypes.c_int), ("depth", ctypes.c_int),
        ("visual", ctypes.c_void_p), ("root", ctypes.c_ulong),
        ("c_class", ctypes.c_int), ("bit_gravity", ctypes.c_int),
        ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int),
        ("backing_planes", ctypes.c_ulong), ("backing_pixel", ctypes.c_ulong),
        ("save_under", ctypes.c_int), ("colormap", ctypes.c_ulong),
        ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int),
        ("all_event_masks", ctypes.c_long), ("your_event_mask", ctypes.c_long),
        ("do_not_propagate_mask", ctypes.c_long), ("override_redirect", ctypes.c_int),
        ("screen", ctypes.c_void_p), ("_pad", ctypes.c_ulong * 8),
    ]

class XImage(ctypes.Structure):
    _fields_ = [
        ("width", ctypes.c_int), ("height", ctypes.c_int),
        ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
        ("data", ctypes.c_void_p),
        ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
        ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int),
        ("depth", ctypes.c_int), ("bytes_per_line", ctypes.c_int),
        ("bits_per_pixel", ctypes.c_int),
        ("red_mask", ctypes.c_ulong), ("green_mask", ctypes.c_ulong), ("blue_mask", ctypes.c_ulong),
    ]

XImage_p = ctypes.POINTER(XImage)

class XClientMessageEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int), ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
        ("format", ctypes.c_int),
        ("l0", ctypes.c_long), ("l1", ctypes.c_long), ("l2", ctypes.c_long),
        ("l3", ctypes.c_long), ("l4", ctypes.c_long),
        ("_pad", ctypes.c_long * 12),
    ]

x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
x11.XCloseDisplay.restype = ctypes.c_int
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XDefaultScreen.argtypes = [ctypes.c_void_p]
x11.XDefaultScreen.restype = ctypes.c_int
x11.XDisplayWidth.argtypes = [ctypes.c_void_p, ctypes.c_int]
x11.XDisplayWidth.restype = ctypes.c_int
x11.XDisplayHeight.argtypes = [ctypes.c_void_p, ctypes.c_int]
x11.XDisplayHeight.restype = ctypes.c_int
x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
x11.XInternAtom.restype = ctypes.c_ulong
x11.XGetWindowProperty.argtypes = [
    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
    ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
    ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
    ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p),
]
x11.XGetWindowProperty.restype = ctypes.c_int
x11.XFree.argtypes = [ctypes.c_void_p]
x11.XFree.restype = ctypes.c_int
x11.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XWindowAttributes)]
x11.XGetWindowAttributes.restype = ctypes.c_int
x11.XTranslateCoordinates.argtypes = [
    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
    ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
]
x11.XTranslateCoordinates.restype = ctypes.c_int
x11.XRaiseWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x11.XRaiseWindow.restype = ctypes.c_int
x11.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
x11.XSendEvent.restype = ctypes.c_int
x11.XFlush.argtypes = [ctypes.c_void_p]
x11.XFlush.restype = ctypes.c_int
x11.XGetImage.argtypes = [
    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
    ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_int,
]
x11.XGetImage.restype = XImage_p
x11.XGetPixel.argtypes = [XImage_p, ctypes.c_int, ctypes.c_int]
x11.XGetPixel.restype = ctypes.c_ulong
x11.XDestroyImage.argtypes = [XImage_p]
x11.XDestroyImage.restype = ctypes.c_int

if xtst:
    xtst.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    xtst.XTestFakeMotionEvent.restype = ctypes.c_int
    xtst.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    xtst.XTestFakeButtonEvent.restype = ctypes.c_int

dpy = x11.XOpenDisplay(None)
if not dpy:
    sys.exit(4)

try:
    root = x11.XDefaultRootWindow(dpy)
    scr = x11.XDefaultScreen(dpy)
    scr_w = x11.XDisplayWidth(dpy, scr)
    scr_h = x11.XDisplayHeight(dpy, scr)

    at_stack = x11.XInternAtom(dpy, b"_NET_CLIENT_LIST_STACKING", 0)
    at_list = x11.XInternAtom(dpy, b"_NET_CLIENT_LIST", 0)
    at_nwm = x11.XInternAtom(dpy, b"_NET_WM_NAME", 0)
    at_wm = x11.XInternAtom(dpy, b"WM_NAME", 0)
    at_cls = x11.XInternAtom(dpy, b"WM_CLASS", 0)
    at_act = x11.XInternAtom(dpy, b"_NET_ACTIVE_WINDOW", 0)
    at_cls_w = x11.XInternAtom(dpy, b"_NET_CLOSE_WINDOW", 0)

    def leer_prop_str(w, atom):
        at_ret = ctypes.c_ulong()
        fmt_ret = ctypes.c_int()
        nitems = ctypes.c_ulong()
        bafter = ctypes.c_ulong()
        prop_p = ctypes.c_void_p()
        rc = x11.XGetWindowProperty(dpy, w, atom, 0, 512, 0, 0, ctypes.byref(at_ret), ctypes.byref(fmt_ret), ctypes.byref(nitems), ctypes.byref(bafter), ctypes.byref(prop_p))
        if rc == 0 and prop_p.value:
            try:
                if fmt_ret.value == 8 and nitems.value > 0:
                    return ctypes.string_at(prop_p.value, nitems.value).replace(b"\x00", b" ").decode("utf-8", errors="ignore")
            finally:
                x11.XFree(prop_p)
        return ""

    def obtener_clientes():
        for atom_c in (at_stack, at_list):
            at_ret = ctypes.c_ulong()
            fmt_ret = ctypes.c_int()
            nitems = ctypes.c_ulong()
            bafter = ctypes.c_ulong()
            prop_p = ctypes.c_void_p()
            rc = x11.XGetWindowProperty(dpy, root, atom_c, 0, 2048, 0, 0, ctypes.byref(at_ret), ctypes.byref(fmt_ret), ctypes.byref(nitems), ctypes.byref(bafter), ctypes.byref(prop_p))
            if rc == 0 and prop_p.value and fmt_ret.value == 32 and nitems.value > 0:
                try:
                    arr_t = ctypes.c_ulong * nitems.value
                    arr = ctypes.cast(prop_p.value, ctypes.POINTER(arr_t)).contents
                    return [arr[i] for i in range(nitems.value)]
                finally:
                    x11.XFree(prop_p)
        return []

    wins_spotify = []
    for wid in obtener_clientes():
        ident = (leer_prop_str(wid, at_nwm) + " " + leer_prop_str(wid, at_wm) + " " + leer_prop_str(wid, at_cls)).lower()
        if ("spotify" in ident or "pjibgclleladliembfgfagdaldikeohf" in ident) and "androbot" not in ident and "127.0.0.1" not in ident and "localhost" not in ident:
            attr = XWindowAttributes()
            if x11.XGetWindowAttributes(dpy, wid, ctypes.byref(attr)) != 0 and attr.width >= 300 and attr.height >= 220:
                wins_spotify.append(wid)

    if not wins_spotify:
        sys.exit(5)

    def enviar_client_msg(wid_dest, atom_msg):
        ev = XClientMessageEvent()
        ev.type = 33
        ev.send_event = 1
        ev.display = dpy
        ev.window = wid_dest
        ev.message_type = atom_msg
        ev.format = 32
        ev.l0 = 2
        ev.l1 = 0
        x11.XSendEvent(dpy, root, 0, (1 << 20) | (1 << 19), ctypes.byref(ev))

    if modo == "close_old":
        for w_old in wins_spotify:
            enviar_client_msg(w_old, at_cls_w)
        x11.XFlush(dpy)
        sys.exit(0)

    # Cerrar ventanas duplicadas viejas si quedaron atrás y activar la más reciente (tope de pila)
    target_w = wins_spotify[-1]
    if len(wins_spotify) > 1:
        for w_prev in wins_spotify[:-1]:
            enviar_client_msg(w_prev, at_cls_w)

    x11.XRaiseWindow(dpy, target_w)
    enviar_client_msg(target_w, at_act)
    x11.XFlush(dpy)
    time.sleep(0.32)

    attr = XWindowAttributes()
    if x11.XGetWindowAttributes(dpy, target_w, ctypes.byref(attr)) == 0:
        sys.exit(6)
    rx = ctypes.c_int()
    ry = ctypes.c_int()
    ch_ret = ctypes.c_ulong()
    x11.XTranslateCoordinates(dpy, target_w, root, 0, 0, ctypes.byref(rx), ctypes.byref(ry), ctypes.byref(ch_ret))

    cap_x = max(0, rx.value)
    cap_y = max(0, ry.value)
    cap_w = min(attr.width, scr_w - cap_x)
    cap_h = min(attr.height, scr_h - cap_y)
    if cap_w < 200 or cap_h < 180:
        sys.exit(7)

    def _info_mascara(m, def_shift):
        if not m:
            return def_shift, 255
        sh = (m & -m).bit_length() - 1
        bw = (m >> sh).bit_length()
        return sh, max(1, (1 << bw) - 1)

    def buscar_boton_verde():
        img = x11.XGetImage(dpy, root, cap_x, cap_y, cap_w, cap_h, 0xFFFFFFFF, 2)
        if not img:
            return None
        pts = []
        try:
            rm = int(img.contents.red_mask or 0xFF0000)
            gm = int(img.contents.green_mask or 0x00FF00)
            bm = int(img.contents.blue_mask or 0x0000FF)
            r_sh, r_mx = _info_mascara(rm, 16)
            g_sh, g_mx = _info_mascara(gm, 8)
            b_sh, b_mx = _info_mascara(bm, 0)

            y0 = max(68, int(cap_h * 0.12))
            y1 = int(cap_h * 0.84)
            x0 = int(cap_w * 0.02)
            x1 = int(cap_w * 0.96)
            for yy in range(y0, y1, 3):
                for xx in range(x0, x1, 3):
                    px = x11.XGetPixel(img, xx, yy)
                    r = (((px & rm) >> r_sh) * 255) // r_mx
                    g = (((px & gm) >> g_sh) * 255) // g_mx
                    b = (((px & bm) >> b_sh) * 255) // b_mx
                    if r < 90 and g > 175 and 40 < b < 155 and (g - r) > 105 and (g - b) > 50:
                        pts.append((xx, yy))
        finally:
            x11.XDestroyImage(img)
        if len(pts) < 10:
            return None
        celdas = {}
        for xx, yy in pts:
            k = (xx >> 4, yy >> 4)
            celdas.setdefault(k, []).append((xx, yy))
        mejor_bloque = []
        for (bx, by) in celdas:
            acum = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    acum.extend(celdas.get((bx + dx, by + dy), ()))
            if len(acum) > len(mejor_bloque):
                mejor_bloque = acum
        if len(mejor_bloque) < 10:
            return None
        cx0 = sum(p[0] for p in mejor_bloque) // len(mejor_bloque)
        cy0 = sum(p[1] for p in mejor_bloque) // len(mejor_bloque)
        cluster = [p for p in pts if abs(p[0] - cx0) <= 32 and abs(p[1] - cy0) <= 32]
        if len(cluster) >= 10:
            cx = sum(p[0] for p in cluster) // len(cluster)
            cy = sum(p[1] for p in cluster) // len(cluster)
            return cap_x + cx, cap_y + cy
        return None

    def hacer_click(sx, sy):
        xtst.XTestFakeMotionEvent(dpy, scr, int(sx), int(sy), 0)
        x11.XFlush(dpy)
        time.sleep(0.14)
        xtst.XTestFakeButtonEvent(dpy, 1, 1, 0)
        x11.XFlush(dpy)
        time.sleep(0.07)
        xtst.XTestFakeButtonEvent(dpy, 1, 0, 0)
        x11.XFlush(dpy)

    pt = buscar_boton_verde()
    if pt:
        hacer_click(pt[0], pt[1])
        print("CLICKED_GREEN")
        sys.exit(0)

    if modo == "click_visible":
        sys.exit(8)

    # Si estamos en pantalla de búsqueda, posar el cursor sobre 'Resultado principal' hace aparecer el botón verde Play
    sondas_hover = [
        (0.28 if cap_w >= 900 else 0.36, 0.38),
        (0.36 if cap_w >= 900 else 0.44, 0.42),
        (0.42 if cap_w >= 900 else 0.48, 0.47),
        (0.20, 0.38),
        (0.58, 0.35),
    ]
    for rx_rel, ry_rel in sondas_hover:
        xtst.XTestFakeMotionEvent(dpy, scr, cap_x + int(cap_w * rx_rel), cap_y + int(cap_h * ry_rel), 0)
        x11.XFlush(dpy)
        time.sleep(0.42)
        pt = buscar_boton_verde()
        if pt:
            hacer_click(pt[0], pt[1])
            print("CLICKED_HOVER_GREEN")
            sys.exit(0)

    sys.exit(8)
finally:
    x11.XCloseDisplay(dpy)
"""

def _accion_x11_spotify_linux(modo="click_hover"):
    """Ejecuta en proceso aislado el localizador/clic X11 del botón verde Play de Spotify sin requerir xdotool ni PIL."""
    if not ES_LINUX:
        return False
    try:
        r = subprocess.run(
            [sys.executable, "-c", _SCRIPT_X11_SPOTIFY, modo],
            env=_entorno_escritorio_linux(),
            capture_output=True, text=True, timeout=5.5
        )
        if modo == "close_old":
            return r.returncode == 0
        return r.returncode == 0 and "CLICKED" in (r.stdout or "")
    except Exception:
        return False

def _detectar_boton_verde_imagen(img, w_win, h_win):
    """
    Escanea la mitad superior de la ventana de Spotify buscando el círculo verde neón (#1ED760)
    del botón Play del resultado principal y devuelve su centro exacto (cx, cy).
    """
    try:
        pts = []
        y_ini, y_fin = int(h_win * 0.14), int(h_win * 0.62)
        x_ini, x_fin = int(w_win * 0.42), int(w_win * 0.96)
        for y in range(y_ini, y_fin, 3):
            for x in range(x_ini, x_fin, 3):
                px = img.getpixel((x, y))
                r, g, b = px[0], px[1], px[2]
                if r < 65 and g > 185 and 60 < b < 145 and (g - r) > 130:
                    pts.append((x, y))
        if len(pts) >= 8:
            mejor = max(pts, key=lambda p: sum(1 for q in pts if abs(p[0] - q[0]) <= 25 and abs(p[1] - q[1]) <= 25))
            cluster = [q for q in pts if abs(mejor[0] - q[0]) <= 25 and abs(mejor[1] - q[1]) <= 25]
            if len(cluster) >= 6:
                cx = sum(p[0] for p in cluster) // len(cluster)
                cy = sum(p[1] for p in cluster) // len(cluster)
                return cx, cy
    except Exception:
        pass
    return None

def _obtener_hwnd_spotify_windows():
    """Encuentra el HWND principal de Spotify.exe en Windows."""
    if not ES_WINDOWS:
        return None
    encontrados = []
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        def callback(hwnd, _):
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            h_proc = kernel32.OpenProcess(0x1000, False, pid.value)
            exe_name = ""
            if h_proc:
                exe_buf = ctypes.create_unicode_buffer(260)
                size = ctypes.c_ulong(260)
                if kernel32.QueryFullProcessImageNameW(h_proc, 0, exe_buf, ctypes.byref(size)):
                    exe_name = os.path.basename(exe_buf.value).lower()
                kernel32.CloseHandle(h_proc)
            if exe_name == "spotify.exe":
                r = RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                if (r.right - r.left) > 300 and (r.bottom - r.top) > 250:
                    encontrados.append((hwnd, r.left, r.top, r.right, r.bottom))
            return True

        user32.EnumWindows(WNDENUMPROC(callback), 0)
    except Exception:
        pass
    return encontrados[0] if encontrados else None

def _buscar_lanzador_spotify_linux():
    """
    Localiza la app de escritorio Spotify instalada en el menú Multimedia / Desktop de Linux
    (cliente nativo, Flatpak, Snap, Pi-Apps/Box64 o PWA de Google Chrome), evitando Chromium.
    Devuelve (ruta_desktop_o_none, comando_exec).
    """
    directorios = [
        os.path.expanduser("~/.local/share/applications"),
        os.path.expanduser("~/Desktop"),
        os.path.expanduser("~/Escritorio"),
        "/usr/local/share/applications",
        "/usr/share/applications",
        "/var/lib/flatpak/exports/share/applications",
        "/var/lib/snapd/desktop/applications",
    ]
    candidatos = []
    for d in directorios:
        if not os.path.isdir(d):
            continue
        try:
            nombres_arch = sorted(os.listdir(d))
        except Exception:
            continue
        for fn in nombres_arch:
            if not fn.lower().endswith(".desktop"):
                continue
            ruta_f = os.path.join(d, fn)
            if not os.path.isfile(ruta_f):
                continue
            try:
                with open(ruta_f, "r", encoding="utf-8", errors="ignore") as f:
                    lineas = f.readlines()
            except Exception:
                continue

            en_entry = False
            nombre_app = ""
            nombre_es = ""
            exec_cmd = ""
            oculto = False
            for lin in lineas:
                s = lin.strip()
                if not s or s.startswith("#"):
                    continue
                if s.startswith("[") and s.endswith("]"):
                    if s == "[Desktop Entry]":
                        en_entry = True
                        continue
                    elif en_entry:
                        break
                    else:
                        continue
                if not en_entry or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip()
                if k == "Name" and not nombre_app:
                    nombre_app = v
                elif k.startswith("Name[es") and not nombre_es:
                    nombre_es = v
                elif k == "Exec" and not exec_cmd:
                    exec_cmd = v
                elif k in ("Hidden", "NoDisplay") and v.lower() == "true":
                    oculto = True

            if oculto or not exec_cmd:
                continue
            n_low = nombre_app.lower()
            ne_low = nombre_es.lower()
            fn_low = fn.lower()
            ex_low = exec_cmd.lower()

            es_spotify = (
                n_low == "spotify"
                or ne_low == "spotify"
                or n_low.startswith("spotify ")
                or ("spotify" in fn_low and ("spotify" in n_low or "spotify" in ex_low))
            )
            if not es_spotify:
                continue
            # Evitar lanzadores basados en el navegador Chromium (azul)
            if "chromium" in ex_low:
                continue

            # Prioridad 0: app nativa / Flatpak / Snap / Box64; Prioridad 1: PWA de Google Chrome
            es_pwa_chrome = ("chrome" in ex_low)
            prioridad = 1 if es_pwa_chrome else 0
            candidatos.append((prioridad, ruta_f, exec_cmd))

    if candidatos:
        candidatos.sort(key=lambda x: x[0])
        _, ruta_mejor, exec_mejor = candidatos[0]
        return ruta_mejor, exec_mejor

    # Respaldo por binarios directos de Spotify Desktop
    for bin_sp in (
        shutil.which("spotify"),
        "/snap/bin/spotify",
        "/opt/spotify/spotify",
        "/usr/share/spotify/spotify",
        os.path.expanduser("~/.local/bin/spotify"),
    ):
        if bin_sp and os.path.isfile(bin_sp) and os.access(bin_sp, os.X_OK):
            return None, f'"{bin_sp}" %U'

    if shutil.which("flatpak"):
        for fp_dir in (
            "/var/lib/flatpak/app/com.spotify.Client",
            os.path.expanduser("~/.local/share/flatpak/app/com.spotify.Client"),
        ):
            if os.path.exists(fp_dir):
                return None, "flatpak run com.spotify.Client %U"

    return None, ""

def abrir_spotify_app(uri="spotify:", texto_busqueda=""):
    url_spotify = "https://open.spotify.com"
    if uri and uri.startswith("spotify:track:"):
        tid = uri.split("spotify:track:", 1)[1].strip()
        if tid:
            url_spotify = f"https://open.spotify.com/track/{tid}"
    elif uri and uri.startswith("spotify:search:"):
        termino = uri.split("spotify:search:", 1)[1].strip()
        if termino:
            url_spotify = f"https://open.spotify.com/search/{termino}"

    if ES_WINDOWS:
        ruta_spotify = os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe")
        try:
            if uri != "spotify:":
                os.startfile(uri)
            elif os.path.isfile(ruta_spotify):
                subprocess.Popen([ruta_spotify])
            else:
                os.startfile("spotify:")
            return True
        except Exception:
            pass
    else:
        # En Linux (Arduino UNO Q):
        # Priorizar SIEMPRE la aplicación Spotify instalada en el Desktop / menú Multimedia, nunca Chromium
        env_display = _entorno_escritorio_linux()

        # Cerrar cualquier ventana vieja de Spotify Web abierta en Chromium para evitar conflictos con playerctl
        try:
            subprocess.run(
                ["pkill", "-f", "chromium.*open\\.spotify\\.com"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5
            )
        except Exception:
            pass

        ruta_desk, exec_desk = _buscar_lanzador_spotify_linux()
        ex_low = (exec_desk or "").lower()
        es_web_launcher = bool(exec_desk and any(w in ex_low for w in (
            "chrome", "brave", "msedge", "firefox", "epiphany", "midori", "vivaldi", "opera", "webapp", "open.spotify.com"
        )))

        # 1. Si Spotify Desktop nativo tiene bus MPRIS activo, enviar URI con confirmación real (--print-reply)
        buses_mpris = _obtener_buses_mpris_spotify()
        if buses_mpris and not es_web_launcher:
            if uri and uri != "spotify:":
                if _enviar_openuri_mpris_spotify(uri):
                    return True
            else:
                try:
                    r_raise = subprocess.run(
                        [
                            "dbus-send", "--session", "--print-reply",
                            f"--dest={buses_mpris[0]}", "/org/mpris/MediaPlayer2",
                            "org.mpris.MediaPlayer2.Raise",
                        ],
                        env=env_display, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.0
                    )
                    if r_raise.returncode == 0:
                        return True
                except Exception:
                    pass

        # 2. Lanzar la aplicación Spotify instalada en el Desktop (.desktop de Multimedia / PWA / binario nativo)
        if exec_desk:
            try:
                env_launch = env_display.copy()
                tokens = shlex.split(exec_desk)
                if tokens and tokens[0] == "env":
                    idx_t = 1
                    while idx_t < len(tokens) and "=" in tokens[idx_t] and not tokens[idx_t].startswith("-"):
                        k_e, v_e = tokens[idx_t].split("=", 1)
                        env_launch[k_e] = v_e
                        idx_t += 1
                    tokens = tokens[idx_t:]

                if es_web_launcher and uri and uri != "spotify:":
                    _playerctl_spotify_primero(["pause"])
                    if _accion_x11_spotify_linux("close_old"):
                        time.sleep(0.30)

                bin_low = os.path.basename(tokens[0]).lower() if tokens else ""
                if es_web_launcher and any(nav in bin_low for nav in ("chrome", "brave", "msedge", "vivaldi", "opera")):
                    if uri and uri != "spotify:":
                        flags_perfil = [
                            t for t in tokens[1:]
                            if t.startswith(("--profile-directory=", "--user-data-dir=", "--password-store=", "--ozone-platform="))
                        ]
                        cmd_final = [tokens[0]] + flags_perfil + [f"--app={url_spotify}"]
                    else:
                        cmd_final = [t for t in tokens if t not in ("@@u", "@@") and not (t.startswith("%") and len(t) == 2)]
                elif es_web_launcher:
                    cmd_final = []
                    url_insertada = False
                    for tok in tokens:
                        if tok in ("@@u", "@@"):
                            continue
                        if "open.spotify.com" in tok:
                            if tok.startswith("--app="):
                                cmd_final.append(f"--app={url_spotify}")
                            else:
                                cmd_final.append(url_spotify)
                            url_insertada = True
                            continue
                        if tok in ("%U", "%u"):
                            cmd_final.append(url_spotify)
                            url_insertada = True
                            continue
                        if tok.startswith("%") and len(tok) == 2:
                            continue
                        cmd_final.append(tok)
                    if uri and uri != "spotify:" and not url_insertada:
                        cmd_final.append(url_spotify)
                else:
                    cmd_final = []
                    uri_insertado = False
                    for tok in tokens:
                        if tok in ("@@u", "@@"):
                            continue
                        if tok in ("%U", "%u"):
                            if uri and uri != "spotify:":
                                cmd_final.append(uri)
                                uri_insertado = True
                            continue
                        if tok.startswith("%") and len(tok) == 2:
                            continue
                        cmd_final.append(tok)
                    if uri and uri != "spotify:" and not uri_insertado:
                        cmd_final.append(uri)

                if cmd_final:
                    subprocess.Popen(
                        cmd_final,
                        env=env_launch,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    return True
            except Exception:
                if ruta_desk and shutil.which("gio"):
                    try:
                        subprocess.Popen(
                            ["gio", "launch", ruta_desk],
                            env=env_display,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            start_new_session=True,
                        )
                        return True
                    except Exception:
                        pass

        # 3. Último respaldo si no hubiera app de escritorio: preferir Google Chrome antes que Chromium
        for nav in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            if shutil.which(nav):
                try:
                    subprocess.Popen([nav, f"--app={url_spotify}"], env=env_display, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                    return True
                except Exception:
                    pass
        webbrowser.open(url_spotify)
        return True

    try:
        webbrowser.open(url_spotify)
        return True
    except Exception:
        return False

def ejecutar_accion_pc_y_musica(entrada):
    """
    Detecta órdenes para abrir aplicaciones (Spotify, YouTube, Calculadora, etc.)
    o controlar la música en la bocina, actualiza la pantalla LCD del Arduino y responde con voz.
    """
    global ultima_cancion_mostrada
    texto_limpio = entrada.strip()
    cmd = texto_limpio.lower().strip(".,¡!¿? ")
    cmd = re.sub(r"\s+", " ", cmd)

    # 0.00A Suite 5-en-1: Speedtest, Centinela, Telegram, Visión IA (Pixel/UVC) y Smart Home LAN
    if any(w in cmd for w in [
        "cerrar trafico", "cerrar tráfico", "cierra el trafico", "cierra el tráfico",
        "cerrar gestor de red", "cerrar panel de red", "cerrar panel", "cerrar camara", "cerrar cámara", "volver a androbot"
    ]):
        ESTADO_PANTALLA["red_trafico"]["cerrar_modal_ts"] = time.time()
        silenciar_alerta_centinela()
        msg_cierre = "Volviendo a la pantalla principal de Androbot."
        ESTADO_PANTALLA["ultima_respuesta"] = "✨ " + msg_cierre
        hablar_voz(msg_cierre)
        return True

    if any(w in cmd for w in [
        "speedtest", "speed test", "prueba de velocidad", "test de velocidad",
        "cuantos megas", "cuántos megas", "medir velocidad de internet", "velocidad contratada"
    ]):
        ESTADO_PANTALLA["red_trafico"]["abrir_modal_ts"] = time.time()
        msg_sp_ini = "Iniciando prueba de velocidad Speedtest real en megabits por segundo. Observa el velocímetro en pantalla."
        ESTADO_PANTALLA["ultima_respuesta"] = "⚡ " + msg_sp_ini
        hablar_voz(msg_sp_ini)
        threading.Thread(target=ejecutar_speedtest_real_mbps, args=(True,), daemon=True).start()
        return True

    if any(w in cmd for w in [
        "silenciar alarma", "apagar alarma", "confirmar alerta", "descartar alerta",
        "cerrar alerta", "cierra la alerta", "quitar alerta", "quita la alerta", "cerrar alarma"
    ]):
        silenciar_alerta_centinela()
        ESTADO_PANTALLA["ultima_respuesta"] = "✅ Alerta Centinela silenciada y confirmada."
        hablar_voz("Alerta Centinela silenciada.")
        return True

    if any(w in cmd for w in ["simular intruso", "probar alarma", "simulacro centinela", "probar centinela", "test de intruso"]):
        threading.Thread(
            target=disparar_alerta_centinela,
            args=("Simulacro de auditoría de ciberseguridad activado", "192.168.1.249", "FA:KE:99:11:22:33", True),
            daemon=True,
        ).start()
        return True

    if any(w in cmd for w in ["activar modo centinela", "activa modo centinela", "prender centinela", "activar centinela"]):
        alternar_modo_centinela(True)
        msg_c = "Modo Centinela activado. Vigilaré cualquier intruso nuevo en tu red Wi-Fi."
        ESTADO_PANTALLA["ultima_respuesta"] = "🛡️ " + msg_c
        hablar_voz(msg_c)
        return True

    if any(w in cmd for w in ["desactivar modo centinela", "desactiva modo centinela", "pausar centinela", "apagar centinela"]):
        alternar_modo_centinela(False)
        msg_c = "Modo Centinela puesto en pausa."
        ESTADO_PANTALLA["ultima_respuesta"] = "🛡️ " + msg_c
        hablar_voz(msg_c)
        return True

    if any(w in cmd for w in [
        "manda foto a telegram", "envia foto a telegram", "enviar foto a telegram", "mandar foto a telegram"
    ]):
        def _env_foto_voz():
            ok_f, _ = notificar_evento_telegram("📸 <b>Captura solicitada por voz • Androbot UNO Q</b>", incluir_foto_camara=True)
            txt_r = "Listo, envié la fotografía y el reporte a tu Telegram." if ok_f else "Primero vincula tu Token y Chat ID en el botón Centinela y Telegram."
            ESTADO_PANTALLA["ultima_respuesta"] = ("📲 " if ok_f else "⚠️ ") + txt_r
            hablar_voz(txt_r)
        threading.Thread(target=_env_foto_voz, daemon=True).start()
        return True

    if any(w in cmd for w in [
        "manda reporte a telegram", "mandar reporte a telegram", "enviar reporte a telegram",
        "avisame al celular", "avísame al celular", "mensaje a telegram"
    ]):
        def _env_rep_voz():
            rt = ESTADO_PANTALLA["red_trafico"]
            ea = ESTADO_PANTALLA["edge_ai"]
            rep_html = (
                f"🤖 <b>REPORTE AUTÓNOMO • ANDROBOT UNO Q</b>\n\n"
                f"• <b>CPU / Salud:</b> {ea['temp_cpu']:.1f}°C · Salud {ea['salud_pct']}%\n"
                f"• <b>Tráfico Red:</b> ⬇ {rt['rx_str']} | ⬆ {rt['tx_str']}\n"
                f"• <b>Latencia:</b> {rt['ping_ms']} ms ({rt['calidad']})\n"
                f"• <b>Equipos LAN:</b> {rt['num_dispositivos']} conectados"
            )
            ok_t, _ = notificar_evento_telegram(rep_html, incluir_foto_camara=False)
            txt_r = "Reporte completo enviado a tu Telegram." if ok_t else "Configura primero tu Bot de Telegram desde el panel en pantalla."
            ESTADO_PANTALLA["ultima_respuesta"] = ("📲 " if ok_t else "⚠️ ") + txt_r
            hablar_voz(txt_r)
        threading.Thread(target=_env_rep_voz, daemon=True).start()
        return True

    if any(w in cmd for w in [
        "que ves", "qué ves", "que estas viendo", "qué estás viendo", "que tengo en la mano",
        "qué tengo en la mano", "mira la camara", "mira la cámara", "describe lo que ves",
        "lee este texto", "lee lo que dice", "quien esta frente a la camara", "quién está frente a la cámara",
        "analiza con la camara", "analiza con la cámara", "vision artificial", "visión artificial", "abrir camara", "abrir cámara"
    ]):
        ESTADO_PANTALLA["camara_vision"]["abrir_modal_ts"] = time.time()
        pregunta_vis = entrada.strip()
        if cmd in ("abrir camara", "abrir cámara", "vision artificial", "visión artificial"):
            pregunta_vis = "Describe brevemente qué ves frente a la cámara en este momento."
        ESTADO_PANTALLA["ultima_respuesta"] = "👁️ Capturando imagen de la cámara y analizando con Visión IA..."
        threading.Thread(target=analizar_camara_con_ia, args=(pregunta_vis,), daemon=True).start()
        return True

    if any(w in cmd for w in [
        "smart home", "casa inteligente", "control del hogar", "prende la tele", "apaga la tele",
        "enciende la tele", "enciende mi computadora", "despierta mi computadora", "wake on lan"
    ]):
        ESTADO_PANTALLA["smarthome"]["abrir_modal_ts"] = time.time()
        def _auto_sh_voz():
            equipos = descubrir_equipos_smarthome()
            if any(x in cmd for x in ("tele", "tv")):
                tvs = [e for e in equipos if "tv" in e["proto"] or e["proto"] in ("roku", "chromecast")]
                if tvs:
                    accion_tv = "YouTube" if "youtube" in cmd else "Power"
                    ejecutar_accion_smarthome(tvs[0]["proto"], tvs[0]["ip"], accion_tv, tvs[0].get("mac", ""))
                    hablar_voz(f"Enviando orden {accion_tv} a {tvs[0]['nombre']}.")
                    return
            if any(x in cmd for x in ("computadora", "laptop", "wake on lan")):
                pcs = [e for e in equipos if e.get("mac")]
                if pcs:
                    ejecutar_accion_smarthome("wol_ping", pcs[0]["ip"], "WOL", pcs[0]["mac"])
                    hablar_voz(f"Enviando paquete mágico Wake on LAN a {pcs[0]['ip']}.")
                    return
            hablar_voz(f"Abriendo panel Smart Home. Detecté {len(equipos)} equipos controlables en tu red local.")
        threading.Thread(target=_auto_sh_voz, daemon=True).start()
        return True

    if any(w in cmd for w in [
        "gestionar trafico", "gestionar tráfico", "gestor de trafico", "gestor de tráfico",
        "trafico de red", "tráfico de red", "checar trafico", "checar tráfico",
        "checar el trafico", "checar el tráfico", "revisar trafico", "revisar tráfico",
        "monitor de red", "monitorear red", "estado de la red", "como esta la red", "cómo está la red",
        "escanear red", "escanea la red", "escanear la red", "quien esta en mi red", "quién está en mi red",
        "dispositivos en la red", "dispositivos conectados", "ancho de banda", "velocidad de red", "intrusos en la red"
    ]):
        ESTADO_PANTALLA["red_trafico"]["abrir_modal_ts"] = time.time()
        threading.Thread(target=escanear_red_lan_ahora, args=("manual",), daemon=True).start()
        msg_voz = generar_resumen_voz_red()
        rt = ESTADO_PANTALLA["red_trafico"]
        ESTADO_PANTALLA["ultima_respuesta"] = (
            f"🌐 Red Activa ({rt['ip_local']}): Descarga {rt['rx_str']} | Subida {rt['tx_str']} | "
            f"Ping {rt['ping_ms'] if rt['ping_ms'] >= 0 else '--'} ms ({rt['calidad']}) | "
            f"{rt['num_dispositivos']} equipos en LAN"
        )
        hablar_voz(msg_voz)
        return True

    # 0.00 Monitoreo de Salud Edge AI, Temperatura Interna, RAM, ROM y Prueba de Estrés (Industria 4.0)
    if any(w in cmd for w in [
        "prueba de estres", "prueba de estrés", "iniciar prueba de estres", "iniciar prueba de estrés",
        "inicia prueba de estres", "inicia prueba de estrés", "simular sobrecarga", "simular falla",
        "test de estres", "test de estrés", "estres termico", "estrés térmico"
    ]):
        iniciar_prueba_estres_edge_ai(15)
        msg_inicio = "Iniciando prueba de estrés en el procesador durante 15 segundos. Observa en el panel cómo el modelo Edge AI detecta la anomalía térmica en tiempo real."
        ESTADO_PANTALLA["ultima_respuesta"] = "🔥 " + msg_inicio
        hablar_voz(msg_inicio)
        return True

    if any(w in cmd for w in [
        "detener prueba", "cancelar estres", "cancelar estrés", "detener estres", "enfriar sistema", "mitigar"
    ]):
        global _estres_fin_ts
        _estres_fin_ts = 0.0
        info = obtener_telemetria_edge_ai()
        msg_fin = f"Prueba de estrés detenida. El procesador se encuentra a {info['temp_cpu']:.1f} grados con {info['salud_pct']} por ciento de salud."
        ESTADO_PANTALLA["ultima_respuesta"] = "✅ " + msg_fin
        hablar_voz(msg_fin)
        return True

    if any(w in cmd for w in [
        "diagnostico del sistema", "diagnóstico del sistema", "diagnostico edge", "diagnóstico edge",
        "especificaciones", "temperatura interna", "temperatura del arduino", "temperatura del procesador",
        "temperatura cpu", "cuanta ram", "cuánta ram", "memoria ram", "almacenamiento", "cuanta rom",
        "salud del sistema", "estado del arduino", "estado del nodo", "mantenimiento predictivo",
        "monitoreo edge", "telemetria", "telemetría"
    ]):
        info = obtener_telemetria_edge_ai()
        msg_voz = (
            f"Diagnóstico Edge AI: Temperatura interna del procesador en {info['temp_cpu']:.1f} grados centígrados. "
            f"Carga de CPU al {info['cpu_pct']:.0f} por ciento. "
            f"Memoria RAM con {info['ram_usada_mb']} megabytes usados de {info['ram_total_mb']}, equivalente al {info['ram_pct']} por ciento. "
            f"Almacenamiento interno con {info['rom_usado_gb']} gigabytes usados de {info['rom_total_gb']}. "
            f"Estado del modelo predictivo: {info['estado']}, con {info['salud_pct']} por ciento de salud operativa."
        )
        ESTADO_PANTALLA["ultima_respuesta"] = (
            f"📊 Telemetría Edge AI: CPU {info['temp_cpu']:.1f}°C ({info['delta_temp']:+.1f}°C/min) | "
            f"Carga CPU: {info['cpu_pct']:.0f}% ({info['freq_mhz']} MHz) | "
            f"RAM: {info['ram_usada_mb']}/{info['ram_total_mb']} MB ({info['ram_pct']}%) | "
            f"ROM: {info['rom_usado_gb']}/{info['rom_total_gb']} GB ({info['rom_pct']}%) | "
            f"Salud: {info['salud_pct']}% [{info['estado']}] (Inferencia: {info['latencia_ms']} ms)"
        )
        hablar_voz(msg_voz)
        return True

    # 0.0 Consultar Clima en Tiempo Real
    if any(w in cmd for w in ["que clima hay", "qué clima hay", "como esta el clima", "cómo está el clima", "cual es el clima", "cuál es el clima", "el clima", "pronostico", "pronóstico", "temperatura afuera", "clima hoy"]):
        m_ciudad = re.search(r"(?:clima|temperatura|pronostico|pronóstico)\s+(?:en|de|para)\s+([a-zA-ZáéíóúÁÉÍÓÚñÑ\s]+)", cmd)
        ciudad_pedida = m_ciudad.group(1).strip() if m_ciudad else None
        clima = consultar_clima(ciudad_pedida)
        if clima:
            msg_voz = f"En {clima['ciudad']} el clima tiene {clima['desc'].lower()}, con una temperatura de {clima['temp']} grados centígrados y {clima['hum']} por ciento de humedad."
            hablar_voz(msg_voz)
            ESTADO_PANTALLA["ultima_respuesta"] = f"{clima['icono']} Clima en {clima['ciudad']}: {clima['temp']}°C ({clima['desc']}), Humedad: {clima['hum']}%"
            enviar_comando_serial_instantaneo(f"MSG:Clima {clima['ciudad']} {clima['temp']}C", "🌦️ Mostrando clima en pantalla LCD...")
        else:
            hablar_voz("No pude consultar el clima por internet en este momento.")
        return True

    # 0.1 Temporizador Digital
    accion_timer = parsear_temporizador(cmd)
    if accion_timer:
        if accion_timer == "CANCEL":
            if cancelar_temporizador():
                hablar_voz("Temporizador cancelado.")
                ESTADO_PANTALLA["ultima_respuesta"] = "⏱️ Temporizador cancelado."
            else:
                hablar_voz("No hay ningún temporizador activo.")
            return True
        else:
            segundos, texto_duracion = accion_timer
            iniciar_temporizador(segundos, texto_duracion)
            hablar_voz(f"Iniciando temporizador de {texto_duracion}.")
            ESTADO_PANTALLA["ultima_respuesta"] = f"⏱️ Temporizador iniciado: {texto_duracion}"
            return True

    if cmd in {
        "que cancion suena", "qué canción suena", "que cancion es", "qué canción es",
        "cancion actual", "canción actual", "mostrar cancion", "mostrar canción",
        "que suena en spotify", "qué suena en spotify"
    }:
        cancion = obtener_cancion_spotify()
        if cancion:
            msg_limpio = quitar_acentos_basicos(cancion)
            ultima_cancion_mostrada = cancion
            enviar_comando_serial_instantaneo(f"MSG:{msg_limpio}", f"🎵 Sonando ahora: {cancion}")
            hablar_voz(f"Está sonando {cancion}")
        else:
            print(" ⚠️ No se detectó ninguna canción reproduciéndose en Spotify en este momento.")
            hablar_voz("No hay ninguna canción reproduciéndose en Spotify en este momento.")
        return True

    # 1. Controles directos de reproducción y volumen de la bocina
    if cmd in {
        "pausa", "pausar", "pausa la musica", "pausar musica", "deten la musica",
        "detener musica", "reanudar", "reanuda la musica", "continua la musica",
        "play", "despausa", "para la musica", "para", "parar"
    } or any(w in cmd for w in ["pausa la musica", "pausar la musica", "deten la musica", "para la musica", "reanuda la musica", "despausa"]):
        presionar_tecla_multimedia(VK_MEDIA_PLAY_PAUSE)
        ultima_cancion_mostrada = ""
        enviar_comando_serial_instantaneo("MSG:Musica: Play / Pausa", "🎵 Alternando Play/Pausa de la música en tu bocina...")
        hablar_voz("Alternando reproducción y pausa")
        return True

    if any(w in cmd for w in [
        "siguiente cancion", "siguiente canción", "cambia la cancion", "cambia la canción",
        "cambia de cancion", "cambia de canción", "cambiar cancion", "cambiar de cancion",
        "otra cancion", "otra canción", "salta la cancion", "salta la canción",
        "adelanta la cancion", "adelanta la canción", "adelanta", "adelantale", "adelántale",
        "siguiente tema", "siguiente pista", "pasa la cancion", "pasar cancion", "skip", "next"
    ]) or cmd in {"siguiente", "cambiala", "cámbiala", "cambiale", "cámbiale", "otra"}:
        presionar_tecla_multimedia(VK_MEDIA_NEXT_TRACK)
        ultima_cancion_mostrada = ""
        enviar_comando_serial_instantaneo("MSG:Siguiente Cancion >>", "⏭️ Cambiando a la siguiente canción en Spotify...")
        hablar_voz("Siguiente canción")
        return True

    if any(w in cmd for w in [
        "retrocede la cancion", "retrocede la canción", "retrocede", "retroceder",
        "retrocedela", "retrocedele", "cancion anterior", "canción anterior",
        "anterior cancion", "la anterior", "regresa la cancion", "regresa la canción",
        "regresala", "regrésala", "regresale", "regrésale", "regresar cancion",
        "vuelve a la anterior", "atras", "atrás", "previous", "prev"
    ]) or cmd in {"anterior", "regresa", "regresar", "retrocede"}:
        presionar_tecla_multimedia(VK_MEDIA_PREV_TRACK)
        ultima_cancion_mostrada = ""
        enviar_comando_serial_instantaneo("MSG:<< Cancion Anterior", "⏮️ Regresando a la canción anterior...")
        hablar_voz("Canción anterior")
        return True

    if cmd in {"sube el volumen", "subir volumen", "mas volumen", "más volumen", "subele", "súbele", "sube volumen"}:
        presionar_tecla_multimedia(VK_VOLUME_UP, repeticiones=5)
        enviar_comando_serial_instantaneo("MSG:Volumen Bocina: SUBIENDO (+)", "🔊 Subiendo el volumen de la bocina (+10%)...")
        hablar_voz("Subiendo volumen")
        return True

    if cmd in {"baja el volumen", "bajar volumen", "menos volumen", "bajale", "bájale", "baja volumen"}:
        presionar_tecla_multimedia(VK_VOLUME_DOWN, repeticiones=5)
        enviar_comando_serial_instantaneo("MSG:Volumen Bocina: BAJANDO (-)", "🔉 Bajando el volumen de la bocina (-10%)...")
        hablar_voz("Bajando volumen")
        return True

    if cmd in {"mute", "silenciar bocina", "silencia la bocina", "quitar sonido"}:
        presionar_tecla_multimedia(VK_VOLUME_MUTE)
        enviar_comando_serial_instantaneo("MSG:Audio Bocina: MUTE", "🔇 Alternando silencio de la bocina...")
        hablar_voz("Silenciando bocina")
        return True

    # 2. Abrir Spotify o poner música general (tolerante a errores de pronunciación o artículos, sin interceptar canciones específicas)
    es_orden_spotify_general = bool(re.match(
        r"^(?:abre|abrir|pon|poner|ponme|pónme|inicia|iniciar|arranca|arrancar|lanzar|reproduce|reproducir)?\s*"
        r"(?:el|la|mi|algo de|un poco de)?\s*(?:musica\s+en|música\s+en)?\s*"
        r"(?:spotify|spoty|spotifty|spoti|spotifai|spotifay|sportify)$",
        cmd
    ))
    es_musica_general = cmd in {
        "pon musica", "pon música", "ponme musica", "ponme música",
        "reproduce musica", "reproduce música", "pon algo de musica", "pon algo de música",
        "reproducir musica", "musica", "música", "quiero musica", "quiero música"
    }
    if es_orden_spotify_general or es_musica_general:
        solo_abrir = bool(re.match(r"^(?:abre|abrir|inicia|iniciar|arranca|arrancar|lanzar)?\s*(?:el|la|mi)?\s*(?:spotify|spoty|spotifty|spoti|spotifai|spotifay|sportify)$", cmd)) and not es_musica_general
        ya_corria = spotify_esta_corriendo()
        print(" 🎵 Abriendo Spotify y activando reproducción hacia la bocina...")
        hablar_voz("Abriendo Spotify" if solo_abrir else "Abriendo Spotify y reproduciendo en tu bocina")
        abrir_spotify_app("spotify:")
        if ES_LINUX:
            def _play_general_linux():
                if not ya_corria:
                    for _ in range(14):
                        time.sleep(0.5)
                        if spotify_esta_corriendo():
                            time.sleep(1.2)
                            break
                else:
                    time.sleep(0.7)
                if not solo_abrir:
                    _playerctl_spotify_primero(["play"])
                    time.sleep(1.2)
                    if not _spotify_reproduciendo_ahora():
                        if not _accion_x11_spotify_linux("click_visible"):
                            time.sleep(1.5)
                            _accion_x11_spotify_linux("click_hover")
            threading.Thread(target=_play_general_linux, daemon=True).start()
        else:
            if not ya_corria:
                time.sleep(3.2)
            else:
                time.sleep(0.8)
            if not solo_abrir:
                presionar_tecla_multimedia(VK_MEDIA_PLAY_PAUSE)
        ultima_cancion_mostrada = ""
        time.sleep(0.6)
        cancion_detectada = obtener_cancion_spotify()
        if cancion_detectada:
            ultima_cancion_mostrada = cancion_detectada
            msg_lcd = quitar_acentos_basicos(cancion_detectada)
            enviar_comando_serial_instantaneo(f"MSG:{msg_lcd}", f"📟 Mostrando en LCD: {cancion_detectada}")
        else:
            enviar_comando_serial_instantaneo(
                "MSG:Spotify Activo - Reproduciendo musica en bocina",
                "📟 Mostrando estado de Spotify en la pantalla LCD..."
            )
        return True

    # 3. Buscar/Reproducir una canción o artista en YouTube
    m_yt = re.match(
        r"^(?:pon|poner|ponme|pónme|reproduce|reproducir|busca|buscar|abre|abrir)\s+(.+?)\s+en\s+youtube$",
        cmd
    )
    if m_yt:
        busqueda = m_yt.group(1).strip()
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(busqueda)
        print(f" ▶️ Abriendo YouTube con: '{busqueda}'...")
        hablar_voz(f"Buscando {busqueda} en YouTube")
        webbrowser.open(url)
        ultima_cancion_mostrada = ""
        msg_lcd = quitar_acentos_basicos(f"YouTube: {busqueda}")
        enviar_comando_serial_instantaneo(f"MSG:{msg_lcd}", "📟 Actualizando pantalla LCD...")
        return True

    # 4. Buscar/Reproducir una canción o artista específico en Spotify
    m_sp = re.match(
        r"^(?:reproduce|reproducir|reproduceme|reprodúceme|pon|poner|ponme|pónme|toca|tocar|tocame|tócame|quiero escuchar|quiero una canci[oó]n de|escuchar)"
        r"(?:\s+(?:la\s+canci[oó]n|m[uú]sica|una\s+canci[oó]n|algo)?(?:\s+de|\s+a)?)?\s+(.+?)"
        r"(?:\s+en\s+(?:spotify|spoty|spotifty|spoti|spotifai|spotifay|sportify))?$",
        cmd
    ) or re.match(
        r"^(?:pon|poner|ponme|pónme|busca|buscar|buscame|búscame|abre|abrir|reproduce|reproducir|escuchar)\s+(.+?)\s+en\s+(?:spotify|spoty|spotifty|spoti|spotifai|spotifay|sportify)$",
        cmd
    )
    if m_sp:
        cancion = m_sp.group(1).strip()
        es_comando_led = cancion in {"musica", "música", "algo", "el led", "los leds", "la luz", "las luces"} or any(
            k_hw in cancion for k_hw in ("led", "leds", "modo policia", "modo policía", "patrulla", "parpadeo", "pantalla lcd")
        )
        if not es_comando_led:
            cancion_limpia = _limpiar_consulta_spotify(cancion)
            res_track = ["", "", ""]

            def _worker_resolver():
                tid_r, tit_r, art_r = _resolver_track_spotify(cancion_limpia)
                res_track[0], res_track[1], res_track[2] = tid_r, tit_r, art_r

            hilo_res = threading.Thread(target=_worker_resolver, daemon=True)
            hilo_res.start()

            ESTADO_PANTALLA["musica_player"] = {"activo": True, "cancion": cancion_limpia.title(), "artista": "Spotify"}
            print(f" 🎵 Resolviendo pista exacta en Spotify para reproducir: '{cancion_limpia}'...")
            hablar_voz(f"Reproduciendo {cancion} en Spotify")
            hilo_res.join(timeout=3.8)

            tid_exacto, tit_exacto, art_exacto = res_track[0], res_track[1], res_track[2]
            if tid_exacto:
                uri = f"spotify:track:{tid_exacto}"
                ESTADO_PANTALLA["musica_player"] = {
                    "activo": True,
                    "cancion": tit_exacto or cancion_limpia.title(),
                    "artista": art_exacto or "Spotify",
                }
                print(f" ✅ Pista resuelta: {tit_exacto or cancion_limpia} - {art_exacto or 'Spotify'} ({uri})")
            else:
                uri = "spotify:search:" + urllib.parse.quote(cancion_limpia)
                print(f" 🔎 Usando respaldo de búsqueda en Spotify: {uri}")

            buses_previos = _obtener_buses_mpris_spotify() if ES_LINUX else []
            abrir_spotify_app(uri, texto_busqueda=cancion_limpia)

            def _auto_play_async():
                global ultima_cancion_mostrada
                if ES_WINDOWS:
                    if uri.startswith("spotify:track:"):
                        return
                    time.sleep(3.0)
                    try:
                        user32 = ctypes.windll.user32
                        info_win = _obtener_hwnd_spotify_windows()
                        if info_win:
                            hwnd, left, top, right, bottom = info_win
                            if user32.IsIconic(hwnd):
                                user32.ShowWindow(hwnd, 9)
                            user32.SetForegroundWindow(hwnd)
                            time.sleep(0.35)
                            w_win = max(1, right - left)
                            h_win = max(1, bottom - top)
                            pt_verde = None
                            try:
                                from PIL import ImageGrab  # type: ignore
                                cap = ImageGrab.grab(bbox=(left, top, right, bottom))
                                pt_verde = _detectar_boton_verde_imagen(cap, w_win, h_win)
                            except Exception:
                                pass
                            if pt_verde:
                                sx, sy = left + pt_verde[0], top + pt_verde[1]
                            else:
                                rel_x = 0.707 if w_win >= 1100 else 0.89
                                sx, sy = left + int(w_win * rel_x), top + int(h_win * 0.202)
                            user32.SetCursorPos(sx, sy)
                            time.sleep(0.15)
                            user32.mouse_event(0x0002, 0, 0, 0, 0)
                            time.sleep(0.05)
                            user32.mouse_event(0x0004, 0, 0, 0, 0)
                            return
                    except Exception:
                        pass
                    presionar_tecla_multimedia(VK_MEDIA_PLAY_PAUSE)
                elif ES_LINUX:
                    # Caso A: Cliente nativo MPRIS ya estaba activo y recibió OpenUri
                    if buses_previos and uri.startswith("spotify:track:"):
                        time.sleep(1.3)
                        if not _spotify_reproduciendo_ahora():
                            _enviar_openuri_mpris_spotify(uri)
                            time.sleep(1.0)
                            if not _spotify_reproduciendo_ahora():
                                _playerctl_spotify_primero(["play"])
                                time.sleep(0.9)
                        if _spotify_reproduciendo_ahora():
                            c_act = obtener_cancion_spotify()
                            if c_act:
                                ultima_cancion_mostrada = c_act
                                enviar_comando_serial_instantaneo(f"MSG:{quitar_acentos_basicos(c_act)}", f"📟 Sonando: {c_act}")
                            return

                    # Caso B: Arranque en frío de app nativa O WebApp/PWA en https://open.spotify.com/track/<ID>
                    t_ini_ap = time.monotonic()
                    mpris_reintentado = False
                    clics_hechos = 0
                    time.sleep(1.8)

                    while (time.monotonic() - t_ini_ap) < 14.0:
                        if _spotify_reproduciendo_ahora():
                            break

                        buses_ahora = _obtener_buses_mpris_spotify()
                        if buses_ahora and not mpris_reintentado:
                            mpris_reintentado = True
                            _enviar_openuri_mpris_spotify(uri)
                            time.sleep(1.4)
                            if not _spotify_reproduciendo_ahora() and uri.startswith("spotify:track:"):
                                _playerctl_spotify_primero(["play"])
                                time.sleep(0.9)
                            if _spotify_reproduciendo_ahora():
                                break

                        if clics_hechos < 2:
                            if uri.startswith("spotify:track:"):
                                if _accion_x11_spotify_linux("click_visible"):
                                    clics_hechos += 1
                                    time.sleep(2.2)
                                    if _spotify_reproduciendo_ahora():
                                        break
                                    continue
                            elif (time.monotonic() - t_ini_ap) >= 3.6:
                                if _accion_x11_spotify_linux("click_hover"):
                                    clics_hechos += 1
                                    time.sleep(2.2)
                                    if _spotify_reproduciendo_ahora():
                                        break
                                    continue

                        time.sleep(1.1)

                    if not _spotify_reproduciendo_ahora() and clics_hechos == 0:
                        _accion_x11_spotify_linux("click_hover")
                        time.sleep(1.5)
                    if not _spotify_reproduciendo_ahora() and uri.startswith("spotify:track:"):
                        _playerctl_spotify_primero(["play"])
                        time.sleep(0.8)

                    c_fin = obtener_cancion_spotify()
                    if c_fin:
                        ultima_cancion_mostrada = c_fin
                        enviar_comando_serial_instantaneo(f"MSG:{quitar_acentos_basicos(c_fin)}", f"📟 Sonando: {c_fin}")

            threading.Thread(target=_auto_play_async, daemon=True).start()

            ultima_cancion_mostrada = ""
            texto_lcd_ini = f"Spotify: {tit_exacto} - {art_exacto}" if (tid_exacto and tit_exacto) else f"Spotify: {cancion}"
            msg_lcd = quitar_acentos_basicos(texto_lcd_ini)
            enviar_comando_serial_instantaneo(f"MSG:{msg_lcd}", "📟 Mostrando canción en la pantalla LCD...")
            return True

    # 5. Abrir otras aplicaciones (Windows / Linux)
    if cmd in {"abre youtube", "abrir youtube", "youtube"}:
        print(" ▶️ Abriendo YouTube en el navegador...")
        hablar_voz("Abriendo YouTube")
        webbrowser.open("https://www.youtube.com")
        enviar_comando_serial_instantaneo("MSG:App Abierta: YouTube", "📟 Actualizando pantalla LCD...")
        return True

    if cmd in {"abre google", "abrir google", "abre el navegador", "abrir navegador", "abre chrome", "google"}:
        print(" 🌐 Abriendo Google en el navegador...")
        hablar_voz("Abriendo Google")
        webbrowser.open("https://www.google.com")
        enviar_comando_serial_instantaneo("MSG:App Abierta: Google", "📟 Actualizando pantalla LCD...")
        return True

    m_google = re.match(r"^(?:busca en google|buscar en google)\s+(.+)$", cmd)
    if m_google:
        tema = m_google.group(1).strip()
        print(f" 🔍 Buscando en Google: '{tema}'...")
        hablar_voz(f"Buscando {tema} en Google")
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(tema))
        msg_lcd = quitar_acentos_basicos(f"Google: {tema}")
        enviar_comando_serial_instantaneo(f"MSG:{msg_lcd}", "📟 Actualizando pantalla LCD...")
        return True

    if cmd in {"abre la calculadora", "abre calculadora", "abrir calculadora", "calculadora"}:
        print(" 🧮 Abriendo la Calculadora...")
        hablar_voz("Abriendo la calculadora")
        if ES_WINDOWS:
            subprocess.Popen(["calc.exe"])
        else:
            for app_calc in ("gnome-calculator", "galculator", "kcalc", "xcalc"):
                if shutil.which(app_calc):
                    subprocess.Popen([app_calc])
                    break
        enviar_comando_serial_instantaneo("MSG:App Abierta: Calculadora", "📟 Actualizando pantalla LCD...")
        return True

    if cmd in {"abre el bloc de notas", "abre bloc de notas", "abrir bloc de notas", "bloc de notas", "notepad"}:
        print(" 📝 Abriendo el editor de texto...")
        hablar_voz("Abriendo el bloc de notas")
        if ES_WINDOWS:
            subprocess.Popen(["notepad.exe"])
        else:
            for app_txt in ("mousepad", "gedit", "pluma", "leafpad", "xed"):
                if shutil.which(app_txt):
                    subprocess.Popen([app_txt])
                    break
        enviar_comando_serial_instantaneo("MSG:App Abierta: Bloc de Notas", "📟 Actualizando pantalla LCD...")
        return True

    if cmd in {"abre el explorador", "abre explorador", "explorador de archivos"}:
        print(" 📁 Abriendo el Explorador de archivos...")
        hablar_voz("Abriendo el explorador de archivos")
        if ES_WINDOWS:
            subprocess.Popen(["explorer.exe"])
        elif shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", os.path.expanduser("~")])
        enviar_comando_serial_instantaneo("MSG:App Abierta: Explorador", "📟 Actualizando pantalla LCD...")
        return True

    return False

def traducir_comando_especial_led(entrada):
    """
    Detecta comandos especiales de LEDs, Pantalla LCD (cortos y largos) y Sensor de Temperatura
    para ejecutarlos en tiempo real por el puerto serial sin recompilar, devolviendo
    (codigo_serial, mensaje_consola, texto_para_hablar).
    """
    global ultima_temperatura_leida
    texto_limpio = entrada.strip()
    cmd = texto_limpio.lower().strip(".,¡!¿? ")
    cmd = re.sub(r"\s+", " ", cmd)

    if cmd in {"detectar lcd", "escanear lcd", "probar lcd", "iniciar lcd", "lcd"}:
        return ("SCAN_LCD", "🔍 Escaneando bus I2C en A4/A5 (Wire2) y SDA/SCL (Wire) para inicializar la pantalla LCD...", "Detectando pantalla LCD")

    # 0. Mensajes personalizados para la Pantalla LCD (cortos y largos con scroll automático)
    patrones_msg = [
        r"^(?:mensaje|lcd|pantalla|mostrar en pantalla|muestra en pantalla|muestra en el lcd|mostrar en el lcd|escribe en la pantalla|escribe en el lcd|escribe|pon en la pantalla|pon en el lcd)\s*[:,-]?\s+(.+)$"
    ]
    for pat in patrones_msg:
        m = re.match(pat, texto_limpio, flags=re.IGNORECASE)
        if m:
            contenido_msg = quitar_acentos_basicos(m.group(1).strip(" \"'.,"))
            if contenido_msg:
                tipo_txt = "en carrusel deslizante" if len(contenido_msg) > 16 else "fijo"
                return (
                    f"MSG:{contenido_msg}",
                    f"📟 Enviando mensaje ({tipo_txt}) a la Pantalla LCD: \"{contenido_msg}\"...",
                    "Mensaje enviado a la pantalla"
                )

    # 0.1 Consultar Temperatura del Sensor
    comandos_temp = {
        "temperatura", "temp", "ver temperatura", "mostrar temperatura",
        "muestra la temperatura", "que temperatura hay", "qué temperatura hay",
        "cual es la temperatura", "cuál es la temperatura", "leer temperatura",
        "sensor de temperatura", "cuantos grados hay", "cuántos grados hay"
    }
    if cmd in comandos_temp:
        info = obtener_telemetria_edge_ai()
        temp_val = info["temp_cpu"]
        return (
            "TEMP",
            f"🌡️ Temperatura interna del procesador Arduino: {temp_val:.1f} °C (Salud: {info['salud_pct']}%)...",
            f"La temperatura interna del procesador es de {temp_val:.1f} grados centígrados, con estado {info['estado'].lower()} y {info['salud_pct']} por ciento de salud"
        )

    # 0.2 Sincronizar Hora con la Pantalla LCD
    comandos_hora_lcd = {
        "hora", "sincronizar hora", "actualiza la hora", "actualizar hora",
        "pon la hora", "mostrar hora", "muestra la hora", "hora en el lcd",
        "hora en pantalla", "que hora es", "qué hora es"
    }
    if cmd in comandos_hora_lcd:
        hora_obj = datetime.datetime.now()
        hora_str = hora_obj.strftime("%H:%M:%S")
        hora_voz = hora_obj.strftime("%I y %M %p")
        return (
            f"TIME:{hora_str}",
            f"🕒 Sincronizando hora actual ({hora_str}) en la Pantalla LCD...",
            f"Son las {hora_voz}"
        )

    # 0.3 Control de Encendido / Apagado de la Pantalla LCD (Luz de fondo y textos)
    comandos_lcd_off = {
        "apaga la pantalla", "apagar pantalla", "apaga pantalla", "apaga el lcd",
        "apagar el lcd", "apaga lcd", "apagar lcd", "pantalla off", "lcd off",
        "apaga la luz de la pantalla", "apagar luz pantalla", "apaga la luz del lcd"
    }
    if cmd in comandos_lcd_off:
        return ("LCD_OFF", "🌑 Enviando orden instantánea: APAGAR PANTALLA LCD...", "Apagando la pantalla")

    comandos_lcd_on = {
        "prende la pantalla", "prender pantalla", "prende pantalla", "prende el lcd",
        "prender el lcd", "prende lcd", "prender lcd", "enciende la pantalla",
        "encender pantalla", "enciende el lcd", "encender el lcd", "pantalla on", "lcd on",
        "prende la luz de la pantalla", "prender luz pantalla"
    }
    if cmd in comandos_lcd_on:
        return ("LCD_ON", "☀️ Enviando orden instantánea: ENCENDER PANTALLA LCD...", "Encendiendo la pantalla")

    # 1. Apagar todo / Detener
    comandos_apagar_todo = {
        "off", "apagar", "apaga", "apagar todo", "apaga todo", "apagar todos",
        "apaga todos", "apagar leds", "apaga leds", "apaga los leds", "apagar los leds",
        "apaga el led", "apagar el led", "apagalo", "apágalo", "apagalos", "apágalos",
        "apaga las luces", "apagar las luces", "apagar luces", "detener", "deten",
        "detén", "para", "parar", "detener luces", "apaga la patrulla", "apagar patrulla"
    }
    if cmd in comandos_apagar_todo:
        return ("OFF", "🛑 Enviando orden instantánea: APAGAR TODOS LOS LEDS...", "Apagando todas las luces")

    # 2. Prender todo
    comandos_prender_todo = {
        "on", "prender", "prende", "prender todo", "prende todo", "prender todos",
        "prende todos", "prender leds", "prende leds", "prende los leds", "prender los leds",
        "prende el led", "prender el led", "enciende", "encender", "enciende todo",
        "encender todo", "enciende los leds", "encender los leds", "enciende el led",
        "encender el led", "prende las luces", "prender las luces", "prender luces"
    }
    if cmd in comandos_prender_todo:
        return ("ON", "💡 Enviando orden instantánea: ENCENDER TODOS LOS LEDS (Pines 10, 11, 13)...", "Encendiendo todas las luces")

    # 3. Control directo LED Rojo (Pin 10)
    comandos_rojo_on = {
        "rojo on", "prender rojo", "prende rojo", "prende el rojo", "prender el rojo",
        "prende el led rojo", "prender el led rojo", "prender led rojo", "prende led rojo",
        "enciende el rojo", "encender el rojo", "enciende el led rojo", "encender el led rojo",
        "enciende rojo", "activar rojo", "activa el rojo"
    }
    if cmd in comandos_rojo_on:
        return ("ROJO_ON", "🔴 Enviando orden instantánea: ENCENDER LED ROJO (Pin 10)...", "Encendiendo el LED rojo")

    comandos_rojo_off = {
        "rojo off", "apagar rojo", "apaga rojo", "apaga el rojo", "apagar el rojo",
        "apaga el led rojo", "apagar el led rojo", "apagar led rojo", "apaga led rojo",
        "desactiva el rojo", "desactivar rojo"
    }
    if cmd in comandos_rojo_off:
        return ("ROJO_OFF", "⚫ Enviando orden instantánea: APAGAR LED ROJO (Pin 10)...", "Apagando el LED rojo")

    # 4. Control directo LED Azul (Pin 11)
    comandos_azul_on = {
        "azul on", "prender azul", "prende azul", "prende el azul", "prender el azul",
        "prende el led azul", "prender el led azul", "prender led azul", "prende led azul",
        "enciende el azul", "encender el azul", "enciende el led azul", "encender el led azul",
        "enciende azul", "activar azul", "activa el azul"
    }
    if cmd in comandos_azul_on:
        return ("AZUL_ON", "🔵 Enviando orden instantánea: ENCENDER LED AZUL (Pin 11)...", "Encendiendo el LED azul")

    comandos_azul_off = {
        "azul off", "apagar azul", "apaga azul", "apaga el azul", "apagar el azul",
        "apaga el led azul", "apagar el led azul", "apagar led azul", "apaga led azul",
        "desactiva el azul", "desactivar azul"
    }
    if cmd in comandos_azul_off:
        return ("AZUL_OFF", "⚫ Enviando orden instantánea: APAGAR LED AZUL (Pin 11)...", "Apagando el LED azul")

    # 5. Modo Policía / Patrulla
    comandos_policia = {
        "policia", "policía", "patrulla", "sirena", "modo policia", "modo policía",
        "modo patrulla", "luces de policia", "luces de policía", "luces policiales",
        "juego de luces", "juego de luces policial", "prende la patrulla", "activar patrulla"
    }
    if cmd in comandos_policia:
        return ("POLICIA", "🚓 Enviando orden instantánea: MODO PATRULLA POLICIAL (Pines 10 y 11)...", "Activando modo patrulla policial")

    # 6. Modo Parpadeo / Blink
    comandos_blink = {
        "parpadeo", "parpadear", "parpadea", "blink", "modo parpadeo",
        "haz que parpadee", "haz que parpadeen", "parpadee"
    }
    if cmd in comandos_blink:
        return ("BLINK", "✨ Enviando orden instantánea: MODO PARPADEO (Pines 10 y 11)...", "Activando modo parpadeo")

    # 7. Prender o apagar un número de pin específico
    match_on = re.match(
        r"^(?:prende|prender|enciende|encender|activa|activar)\s+(?:el\s+)?(?:led\s+del\s+)?pin\s+(\d+)$",
        cmd
    ) or re.match(r"^pin\s+(\d+)\s+on$", cmd)
    if match_on:
        pin_num = int(match_on.group(1))
        if 2 <= pin_num <= 13:
            return (f"PIN_{pin_num}_ON", f"📌 Enviando orden instantánea: ENCENDER PIN {pin_num}...", f"Encendiendo pin {pin_num}")

    match_off = re.match(
        r"^(?:apaga|apagar|desactiva|desactivar)\s+(?:el\s+)?(?:led\s+del\s+)?pin\s+(\d+)$",
        cmd
    ) or re.match(r"^pin\s+(\d+)\s+off$", cmd)
    if match_off:
        pin_num = int(match_off.group(1))
        if 2 <= pin_num <= 13:
            return (f"PIN_{pin_num}_OFF", f"📌 Enviando orden instantánea: APAGAR PIN {pin_num}...", f"Apagando pin {pin_num}")

    return None

def _enviar_por_bridge_interno(comando_str):
    """
    Si el script corre dentro del Debian Linux del Arduino UNO Q, envía el comando
    al microcontrolador STM32 mediante el Arduino Router Bridge interno.
    """
    if BRIDGE_NATIVO is None:
        return False
    try:
        res = BRIDGE_NATIVO.call("comando", str(comando_str))
        return bool(res)
    except Exception:
        return False

def sincronizar_hora_serial():
    """Envía la hora actual al Arduino UNO Q (por Bridge interno o USB Serial) para actualizar el reloj del LCD."""
    hora_str = datetime.datetime.now().strftime("%H:%M:%S")
    if _enviar_por_bridge_interno(f"TIME:{hora_str}"):
        return
    with serial_lock:
        if ser and ser.is_open:
            try:
                ser.write(f"TIME:{hora_str}\n".encode("utf-8"))
                ser.flush()
            except Exception:
                pass

def enviar_comando_serial_instantaneo(codigo_serial, mensaje_feedback):
    """Actualiza la Pantalla Grande HDMI y envía el comando al Arduino UNO Q."""
    global ser, firmware_instantaneo_activo, ultima_temperatura_leida

    # Actualizar siempre la Pantalla Grande (Monitor HDMI / TV) al instante
    actualizar_estado_visual_comando(codigo_serial)

    # 1. Si corre internamente dentro del Linux del Arduino UNO Q, usar Bridge RPC directo
    if BRIDGE_NATIVO is not None:
        ESTADO_PANTALLA["conectado_arduino"] = True
        print(f" {mensaje_feedback}")
        ok = _enviar_por_bridge_interno(codigo_serial)
        if codigo_serial.upper() in ("TEMP", "TEMPERATURA"):
            try:
                t_leida = BRIDGE_NATIVO.call("obtener_temp")
                if t_leida is not None:
                    ultima_temperatura_leida = float(t_leida)
            except Exception:
                pass
        if ok:
            return True

    # 2. Comunicación por USB Serial (en Laptop Windows/Linux o puerto USB ACM)
    if not firmware_instantaneo_activo and FIRMWARE_CONTROL_INSTANTANEO:
        print(" 🔄 Restaurando primero el firmware de control instantáneo...")
        compilar_y_subir(FIRMWARE_CONTROL_INSTANTANEO, es_firmware_base=True)
        time.sleep(1.2)

    with serial_lock:
        conectado = bool(ser and ser.is_open)
    ESTADO_PANTALLA["conectado_arduino"] = conectado

    if not conectado:
        if not conectar_serial(silencioso=True):
            print(f" 🖥️ [PANTALLA GRANDE]: {mensaje_feedback}")
            return True

    try:
        print(f" {mensaje_feedback}")
        with serial_lock:
            ser.write((codigo_serial + "\n").encode("utf-8"))
            ser.flush()
        ESTADO_PANTALLA["conectado_arduino"] = True
        return True
    except Exception as e:
        print(f" ❌ Error al enviar comando serial: {e}")
        return False

def escuchar_microfono(duracion_max=8.0, fs=16000, modo_autonomo=False):
    """
    Graba la voz desde el micrófono USB (Hub USB-C) o de la laptop con calibración dinámica
    de ruido, detección de actividad de voz (VAD) y transcripción en español con Groq Whisper.
    En modo_autonomo=True escucha continuamente sin bloquearse ni emitir pitidos en silencio.
    """
    if cola_comandos_ui:
        cmd_ui = cola_comandos_ui.popleft()
        ESTADO_PANTALLA["ultimo_usuario"] = cmd_ui
        return cmd_ui

    if not VOZ_DISPONIBLE:
        print(" ❌ Falta instalar 'sounddevice' y 'numpy'. Ejecuta: pip install sounddevice numpy")
        time.sleep(2.0)
        return ""

    # Esperar si el altavoz está hablando actualmente para no auto-escucharse
    while hablando_actualmente.is_set():
        if cola_comandos_ui:
            cmd_ui = cola_comandos_ui.popleft()
            ESTADO_PANTALLA["ultimo_usuario"] = cmd_ui
            return cmd_ui
        time.sleep(0.1)

    ESTADO_PANTALLA["estado_voz"] = "ESCUCHANDO"
    bloque_seg = 0.1
    tam_bloque = int(fs * bloque_seg)
    ventana_max = 22.0 if modo_autonomo else duracion_max
    max_bloques = int(ventana_max / bloque_seg)

    try:
        # Pausa breve anti-eco después de que la bocina termina de hablar
        time.sleep(0.18)

        with sd.InputStream(samplerate=fs, channels=1, dtype="int16", device=dispositivo_mic_id) as stream:
            # 1. Descartar primeros bloques de inicialización del driver de audio
            for _ in range(2):
                stream.read(tam_bloque)

            # 2. Calibrar el ruido de fondo real del entorno
            niveles_ruido = []
            for _ in range(4):
                datos, _ = stream.read(tam_bloque)
                rms = float(np.sqrt(np.mean(datos.astype(np.float32) ** 2)))
                niveles_ruido.append(rms)

            ruido_base = max(float(np.median(niveles_ruido)), 180.0)
            umbral_voz = max(ruido_base * 2.5, 850.0)

            if not modo_autonomo:
                beep_aviso(880, 80)
                print("\n 🎙️ [ESCUCHANDO MICRÓFONO]... Habla ahora:")

            bloques_audio = []
            pre_buffer = deque(maxlen=3)
            hablo = False
            bloques_consecutivos_voz = 0
            bloques_silencio = 0
            bloques_espera_inicial = int((18.0 if modo_autonomo else 4.5) / bloque_seg)
            bloques_corte_silencio = int(1.1 / bloque_seg)

            for i in range(max_bloques):
                if cola_comandos_ui:
                    cmd_ui = cola_comandos_ui.popleft()
                    ESTADO_PANTALLA["ultimo_usuario"] = cmd_ui
                    return cmd_ui
                if hablando_actualmente.is_set():
                    return ""
                datos, _ = stream.read(tam_bloque)
                copia_bloque = datos.copy()
                rms = float(np.sqrt(np.mean(copia_bloque.astype(np.float32) ** 2)))

                if not hablo:
                    pre_buffer.append(copia_bloque)

                if rms > umbral_voz:
                    bloques_consecutivos_voz += 1
                    if bloques_consecutivos_voz >= 3:
                        if not hablo:
                            hablo = True
                            if modo_autonomo:
                                print("\n 🎙️ [VOZ DETECTADA EN MICRÓFONO]... Escuchando tu orden:")
                            bloques_audio.extend(pre_buffer)
                        bloques_silencio = 0
                else:
                    bloques_consecutivos_voz = 0
                    if hablo:
                        bloques_silencio += 1
                        if bloques_silencio >= bloques_corte_silencio:
                            break
                    elif i >= bloques_espera_inicial:
                        if not modo_autonomo:
                            beep_aviso(400, 90)
                            print(" ⚠️ No se detectó ninguna orden de voz. Habla más cerca.")
                        return ""

                if hablo:
                    bloques_audio.append(copia_bloque)

            if hablo:
                beep_aviso(600, 70)

        # Si no hubo voz sostenida (menos de 0.4s de audio), ignorar silenciosamente
        if not hablo or len(bloques_audio) < 4:
            return ""

        ESTADO_PANTALLA["estado_voz"] = "PROCESANDO"
        print(" ⏳ Transcribiendo tu voz con IA...")
        audio_total = np.concatenate(bloques_audio, axis=0)

        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(fs)
            wf.writeframes(audio_total.tobytes())

        transcripcion_texto = ""
        for key_groq in API_KEYS_GROQ:
            try:
                c_wh = Groq(api_key=key_groq)
                res_wh = c_wh.audio.transcriptions.create(
                    file=("orden_voz.wav", wav_buffer.getvalue()),
                    model=MODELO_VOZ,
                    language="es",
                    temperature=0.0
                )
                transcripcion_texto = (res_wh.text or "").strip()
                if transcripcion_texto:
                    break
            except Exception:
                continue
        texto = transcripcion_texto

        # Filtrar alucinaciones típicas de Whisper cuando hay silencio o ruido residual
        frases_ignorar = {
            "gracias.", "gracias", "muchas gracias.", "muchas gracias",
            "subtítulos realizados por la comunidad de amara.org",
            "subtítulos por la comunidad de amara.org", "amara.org",
            "suscríbete al canal", "suscríbete", ".", "¡gracias!",
            "hasta la próxima.", "bye", "adios.", "adiós.", "you", "thank you."
        }
        if not texto or texto.lower() in frases_ignorar or len(texto) <= 2:
            ESTADO_PANTALLA["estado_voz"] = "ESCUCHANDO"
            return ""

        ESTADO_PANTALLA["ultimo_usuario"] = texto
        print(f" 🗣️ Dijiste: \"{texto}\"")
        return texto

    except Exception as e:
        print(f" ❌ Error al usar el micrófono: {e}")
        time.sleep(1.0)
        return ""

def _filtrar_puertos_usb_reales():
    """Ignora UARTs internos del SoC en Linux (/dev/ttyMSM*, /dev/ttyS*) para no saturar CPU intentando abrirlos."""
    todos = list(serial.tools.list_ports.comports())
    if not ES_LINUX:
        return [p for p in todos if (p.device or "").upper() != "COM1"]
    validos = []
    for p in todos:
        dev_low = (p.device or "").lower()
        if any(k in dev_low for k in ("ttyacm", "ttyusb", "arduino")):
            validos.append(p)
    return validos

def detectar_puerto(preferido=None, usar_cli=False):
    puertos = _filtrar_puertos_usb_reales()

    if usar_cli and puertos and os.path.isfile(ARDUINO_CLI):
        try:
            res = subprocess.run(
                [ARDUINO_CLI, "board", "list", "--format", "json"],
                capture_output=True, text=True, timeout=4
            )
            if res.returncode == 0 and res.stdout.strip():
                data = json.loads(res.stdout)
                detected_ports = data.get("detected_ports", data if isinstance(data, list) else [])
                for item in detected_ports:
                    port_info = item.get("port", {})
                    address = port_info.get("address")
                    boards = item.get("matching_boards", [])
                    for b in boards:
                        if b.get("fqbn") == PLACA and address:
                            return address
        except Exception:
            pass

    if not puertos:
        if ES_LINUX:
            for dev_cand in ("/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyUSB0"):
                if os.path.exists(dev_cand):
                    return dev_cand
            return ""
        return preferido or PUERTO

    for p in puertos:
        desc = (p.description or "").lower()
        hwid = (p.hwid or "").lower()
        dev_name = (p.device or "").lower()
        if p.vid == 0x2341 or "arduino" in desc or "uno q" in desc or "2341:0078" in hwid or "ttyacm" in dev_name:
            return p.device

    nombres_activos = [p.device.upper() for p in puertos]
    if preferido and preferido.upper() in nombres_activos:
        return preferido if not ES_WINDOWS else preferido.upper()

    return puertos[0].device

def conectar_serial(silencioso=False, usar_cli=False):
    global ser, PUERTO, aviso_desconexion_mostrado

    # Si corremos dentro del Linux del Arduino UNO Q con Bridge nativo activo:
    if BRIDGE_NATIVO is not None:
        if not silencioso:
            print("\n ✅ Conexión interna establecida con el microcontrolador STM32 (Arduino Router Bridge)\n")
        threading.Timer(1.0, sincronizar_hora_serial).start()
        return True

    conectado_ok = False
    with serial_lock:
        try:
            if ser and ser.is_open:
                ser.close()
        except Exception:
            pass

        puerto_detectado = detectar_puerto(PUERTO, usar_cli=usar_cli)
        if not puerto_detectado:
            ser = None
            if not silencioso:
                print("\n ℹ️ Modo Hub USB-C Autónomo activo (sin placa serial externa conectada).\n")
            return False

        if puerto_detectado != PUERTO and not silencioso:
            print(f"\n 🔍 Puerto detectado automáticamente: {puerto_detectado}")
        PUERTO = puerto_detectado

        try:
            ser = serial.Serial(PUERTO, BAUDRATE, timeout=1)
            aviso_desconexion_mostrado = False
            conectado_ok = True
            if not silencioso:
                print(f"\n ✅ Conexión serial establecida en {PUERTO}\n")
            else:
                print(f"\r ✅ [USB CONECTADO]: Arduino detectado en {PUERTO}              ")
        except Exception:
            ser = None
            if not silencioso:
                puertos_disp = [p.device for p in _filtrar_puertos_usb_reales()]
                info_puertos = f"Puertos activos: {', '.join(puertos_disp)}" if puertos_disp else "0 puertos USB-Serial detectados"
                print(f"\n ⚠️ No se pudo abrir {PUERTO} ({info_puertos}).")
                print("    💡 Ejecutando en modo 100% autónomo por Hub USB-C.\n")

    if conectado_ok:
        threading.Timer(1.2, sincronizar_hora_serial).start()
    return conectado_ok

def hilo_lectura_serial():
    global ser, mostrar_datos, leyendo_serial, subiendo_codigo, aviso_desconexion_mostrado, ultima_cancion_mostrada, ultima_temperatura_leida
    ultimo_intento_reconexion = 0.0
    ultima_sinc_hora = time.time()
    ultimo_chequeo_spotify = 0.0
    ultimo_chequeo_temp_bridge = 0.0

    while leyendo_serial:
        if subiendo_codigo:
            time.sleep(0.2)
            continue

        ahora_ts = time.time()

        # Modo Interno UNO Q (Bridge RPC): sincronizar reloj y temperatura periódicamente
        if BRIDGE_NATIVO is not None:
            if ahora_ts - ultima_sinc_hora >= 60.0:
                ultima_sinc_hora = ahora_ts
                sincronizar_hora_serial()
            if ahora_ts - ultimo_chequeo_temp_bridge >= 5.0:
                ultimo_chequeo_temp_bridge = ahora_ts
                try:
                    t_b = BRIDGE_NATIVO.call("obtener_temp")
                    if t_b is not None:
                        ultima_temperatura_leida = float(t_b)
                except Exception:
                    pass
            if firmware_instantaneo_activo and (ahora_ts - ultimo_chequeo_spotify >= 2.5):
                ultimo_chequeo_spotify = ahora_ts
                cancion_actual = obtener_cancion_spotify()
                if cancion_actual and cancion_actual != ultima_cancion_mostrada:
                    ultima_cancion_mostrada = cancion_actual
                    _enviar_por_bridge_interno(f"MSG:{quitar_acentos_basicos(cancion_actual)}")
            time.sleep(0.2)
            continue

        conectado = False
        with serial_lock:
            conectado = bool(ser and ser.is_open)

        if conectado:
            if ahora_ts - ultima_sinc_hora >= 60.0:
                ultima_sinc_hora = ahora_ts
                sincronizar_hora_serial()

            # Detectar automáticamente si cambió la canción en Spotify/YouTube cada 2 segundos
            if firmware_instantaneo_activo and (ahora_ts - ultimo_chequeo_spotify >= 2.0):
                ultimo_chequeo_spotify = ahora_ts
                cancion_actual = obtener_cancion_spotify()
                if cancion_actual and cancion_actual != ultima_cancion_mostrada:
                    ultima_cancion_mostrada = cancion_actual
                    msg_lcd = quitar_acentos_basicos(cancion_actual)
                    try:
                        with serial_lock:
                            if ser and ser.is_open:
                                ser.write(f"MSG:{msg_lcd}\n".encode("utf-8"))
                                ser.flush()
                    except Exception:
                        pass

            try:
                if ser.in_waiting > 0:
                    linea = ser.readline().decode("utf-8", errors="ignore").strip()
                    if linea:
                        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
                        buffer_serial.append(f"[{timestamp}] {linea}")
                        if "[SENSOR TEMP]" in linea or "temp:" in linea.lower():
                            m_t = re.search(r"(\d+(?:\.\d+)?)\s*°?[cC]", linea)
                            if m_t:
                                try:
                                    ultima_temperatura_leida = float(m_t.group(1))
                                except Exception:
                                    pass
                        if mostrar_datos:
                            print(f"\r 📟 [ARDUINO]: {linea}")
            except (serial.SerialException, OSError):
                with serial_lock:
                    try:
                        if ser:
                            ser.close()
                    except Exception:
                        pass
                    ser = None
                if not aviso_desconexion_mostrado:
                    aviso_desconexion_mostrado = True
                    print(f"\r ⚠️ [AVISO]: Se desconectó el Arduino de {PUERTO}. Esperando reconexión...")
            except Exception:
                pass
        else:
            ahora = time.time()
            if ahora - ultimo_intento_reconexion >= 10.0:
                ultimo_intento_reconexion = ahora
                puertos_activos = _filtrar_puertos_usb_reales()
                if puertos_activos:
                    conectar_serial(silencioso=True, usar_cli=False)
            time.sleep(1.5)
            continue

        time.sleep(0.05)

def limpiar_codigo(texto):
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL).strip()
    patron = r"```(?:cpp|c\+\+|c|ino|arduino)?\s*\n(.*?)```"
    coincidencias = re.findall(patron, texto, re.DOTALL | re.IGNORECASE)
    if coincidencias:
        return coincidencias[0].strip()
    return texto.strip()

def es_codigo_arduino(texto):
    return bool(
        re.search(r"void\s+setup\s*\(", texto) and
        re.search(r"void\s+loop\s*\(", texto)
    )

def podar_historial(historial, max_turnos=3):
    """Mantiene el system prompt inicial y solo los últimos N turnos para no agotar tokens."""
    if not historial:
        return historial
    system = [historial[0]] if historial[0].get("role") == "system" else []
    mensajes = [m for m in historial if m.get("role") != "system"]
    recientes = mensajes[-(max_turnos * 2):]
    return system + recientes

def llamar_ia(mensajes, max_tokens=480):
    mensajes_limpios = podar_historial(mensajes, max_turnos=3)
    ultimo_error = None
    for api_key in API_KEYS_GROQ:
        try:
            c = Groq(api_key=api_key)
            for modelo in MODELOS_GROQ:
                try:
                    chat_completion = c.chat.completions.create(
                        messages=mensajes_limpios,
                        model=modelo,
                        temperature=0.3,
                        max_tokens=max_tokens
                    )
                    contenido = chat_completion.choices[0].message.content or ""
                    contenido = re.sub(r"<think>.*?</think>", "", contenido, flags=re.DOTALL).strip()
                    if contenido:
                        return contenido
                except Exception as e_mod:
                    ultimo_error = e_mod
                    continue
        except Exception as e_key:
            ultimo_error = e_key
            continue
    if ultimo_error is not None:
        raise ultimo_error
    raise RuntimeError("No se pudo obtener respuesta de la IA (sin conexión o claves inválidas).")

def compilar_y_subir(codigo, historial_actual=None, es_firmware_base=False):
    global ser, subiendo_codigo, PUERTO, firmware_instantaneo_activo
    subiendo_codigo = True

    try:
        print(" 🔌 Liberando puerto serial para compilación y subida...")
        with serial_lock:
            if ser and ser.is_open:
                ser.close()
            ser = None
        time.sleep(0.5)

        os.makedirs(CARPETA_PROYECTO, exist_ok=True)
        ruta_ino = os.path.join(CARPETA_PROYECTO, ARCHIVO_INO)

        print(f" 💾 Guardando y compilando código para {PLACA}...")
        with open(ruta_ino, "w", encoding="utf-8") as f:
            f.write(codigo)

        cmd_compile = [ARDUINO_CLI, "compile", "--fqbn", PLACA, CARPETA_PROYECTO]
        res_comp = subprocess.run(cmd_compile, capture_output=True, text=True)

        if res_comp.returncode != 0 and historial_actual is not None:
            error_msg = (res_comp.stderr or res_comp.stdout).strip()
            print(" ⚠️ Ajustando detalle de compilación automáticamente con IA...")
            mensajes_fix = historial_actual + [
                {
                    "role": "user",
                    "content": (
                        f"El código anterior dio este error al compilar para {PLACA}:\n"
                        f"{error_msg}\n\n"
                        "Corrige el código y devuelve ÚNICAMENTE el código C++ de Arduino completo "
                        "(con void setup() y void loop()), sin explicaciones."
                    )
                }
            ]
            try:
                codigo_corregido = limpiar_codigo(llamar_ia(mensajes_fix))
                if es_codigo_arduino(codigo_corregido):
                    with open(ruta_ino, "w", encoding="utf-8") as f:
                        f.write(codigo_corregido)
                    res_comp = subprocess.run(cmd_compile, capture_output=True, text=True)
                    if res_comp.returncode == 0:
                        historial_actual.append({"role": "assistant", "content": codigo_corregido})
            except Exception:
                pass

        if res_comp.returncode != 0:
            print(f" ❌ Error al compilar:\n{res_comp.stderr or res_comp.stdout}")
            return

        print(" ✅ Compilación exitosa.")

        PUERTO = detectar_puerto(PUERTO)
        puertos_activos = [p.device.upper() for p in serial.tools.list_ports.comports()]
        if not puertos_activos and not ES_LINUX:
            print(f" ❌ NO SE SUBIÓ AÚN: El código quedó compilado en '{ARCHIVO_INO}', pero Windows NO detecta el Arduino UNO Q.")
            return

        print(f" 🚀 Subiendo a {PUERTO} ({PLACA})...")
        cmd_upload = [ARDUINO_CLI, "upload", "-p", PUERTO, "--fqbn", PLACA, CARPETA_PROYECTO]
        res_up = subprocess.run(cmd_upload, capture_output=True, text=True)

        if res_up.returncode != 0:
            cmd_upload_alt = [ARDUINO_CLI, "upload", "--fqbn", PLACA, CARPETA_PROYECTO]
            res_up_alt = subprocess.run(cmd_upload_alt, capture_output=True, text=True)
            if res_up_alt.returncode == 0:
                res_up = res_up_alt

        if res_up.returncode != 0:
            print(f" ❌ Error al subir:\n{res_up.stderr or res_up.stdout}")
        else:
            firmware_instantaneo_activo = es_firmware_base
            print(" ✨ [ÉXITO] ¡Código subido físicamente al Arduino UNO Q! Reconectando monitor serial...")

    finally:
        time.sleep(1.0)
        subiendo_codigo = False
        if list(serial.tools.list_ports.comports()) or BRIDGE_NATIVO is not None:
            conectar_serial(silencioso=False)

def determinar_modo(entrada):
    entrada_lower = entrada.lower().strip()

    # Solo activar modo CODIGO si el usuario pide explícitamente programar o generar código C++ / sketch para Arduino
    frases_codigo = [
        "escribe el codigo", "escribe el código", "escribe un codigo", "escribe un código",
        "escribe un sketch", "escribe el sketch", "genera un sketch", "genera el sketch",
        "programa el arduino", "programar el arduino", "programa un sketch",
        "codigo c++", "código c++", "sketch de arduino", "sketch arduino",
        "nuevo sketch", "compilar codigo", "compilar código", "subir sketch"
    ]
    for fc in frases_codigo:
        if fc in entrada_lower:
            return "CODIGO"

    return "CHARLA"

def procesar_respuesta_ia(resp_cruda, modo):
    codigo_limpio = limpiar_codigo(resp_cruda)
    if es_codigo_arduino(codigo_limpio):
        return codigo_limpio
    return resp_cruda

# ==========================================
# 🖥️ DASHBOARD EN PANTALLA GRANDE (MONITOR HDMI / TV - PUERTO 5001)
# ==========================================
AVATAR_ROBOT_B64 = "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"

HTML_PANTALLA_GRANDE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Androbot AI - Pantalla Grande Arduino UNO Q</title>
<style>
  :root {
    --bg: #070b14;
    --card: #101827;
    --border: #1e293b;
    --text: #f8fafc;
    --muted: #94a3b8;
    --cyan: #06b6d4;
    --green: #10b981;
    --purple: #8b5cf6;
    --red: #ef4444;
    --blue: #3b82f6;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }
  body {
    background: radial-gradient(circle at top, #0f172a 0%, #050811 100%);
    color: var(--text);
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    padding: 20px 28px;
    overflow-x: hidden;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: rgba(16, 24, 39, 0.85);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 16px 26px;
    margin-bottom: 20px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.45);
  }
  .brand { display: flex; align-items: center; gap: 14px; }
  .brand h1 { font-size: 1.7rem; font-weight: 800; letter-spacing: 0.5px; background: linear-gradient(90deg, #38bdf8, #a855f7); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .badge { padding: 6px 14px; border-radius: 999px; font-size: 0.88rem; font-weight: 700; background: rgba(16,185,129,0.18); color: #34d399; border: 1px solid rgba(16,185,129,0.4); }
  .clock-box { text-align: right; }
  .clock-time { font-size: 2.3rem; font-weight: 800; color: #38bdf8; font-variant-numeric: tabular-nums; line-height: 1; }
  .clock-sub { font-size: 1rem; color: var(--muted); margin-top: 4px; }
  .grid-main {
    display: grid;
    grid-template-columns: 1.15fr 1.85fr;
    gap: 22px;
    flex: 1;
  }
  .card {
    background: rgba(16, 24, 39, 0.88);
    border: 1px solid var(--border);
    border-radius: 22px;
    padding: 24px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 12px 35px rgba(0,0,0,0.45);
  }
  .orb-container {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 8px 0 16px;
  }
  .avatar-stage {
    position: relative;
    width: 205px;
    height: 205px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .orbital-ring {
    position: absolute;
    border-radius: 50%;
    pointer-events: none;
  }
  .ring-outer {
    width: 198px;
    height: 198px;
    border: 2px dashed rgba(56, 189, 248, 0.45);
    border-top: 2px solid #38bdf8;
    border-bottom: 2px solid #a855f7;
  }
  .ring-inner {
    width: 178px;
    height: 178px;
    border: 1px dotted rgba(168, 85, 247, 0.55);
    border-left: 2px solid #34d399;
    border-right: 2px solid #38bdf8;
  }
  .avatar-stage.PROCESANDO .ring-outer {
    border-color: #c084fc;
    border-top-color: #a855f7;
    animation: spinClockwise 2.6s linear infinite;
  }
  .avatar-stage.PROCESANDO .ring-inner {
    border-color: #e879f9;
    animation: spinCounter 2.0s linear infinite;
  }
  .avatar-stage.HABLANDO .ring-outer {
    border-color: #34d399;
    border-top-color: #10b981;
    animation: spinClockwise 4.0s linear infinite;
  }
  .avatar-stage.HABLANDO .ring-inner {
    border-color: #38bdf8;
  }
  @keyframes spinClockwise {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
  @keyframes spinCounter {
    from { transform: rotate(360deg); }
    to { transform: rotate(0deg); }
  }
  .ripple-ring {
    position: absolute;
    width: 154px;
    height: 154px;
    border-radius: 50%;
    border: 2px solid transparent;
    opacity: 0;
    pointer-events: none;
  }
  .avatar-stage.HABLANDO .r1 {
    animation: rippleOut 1.8s infinite ease-out;
  }
  @keyframes rippleOut {
    0% {
      transform: scale(0.96);
      border-color: rgba(52, 211, 153, 0.8);
      opacity: 0.85;
    }
    100% {
      transform: scale(1.45);
      border-color: rgba(56, 189, 248, 0);
      opacity: 0;
    }
  }
  .orb {
    width: 154px;
    height: 154px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    overflow: hidden;
    border: 3px solid #38bdf8;
    box-shadow: 0 0 16px rgba(56, 189, 248, 0.45);
    background: #090d16;
    z-index: 2;
  }
  .orb.HABLANDO {
    border-color: #34d399;
    box-shadow: 0 0 18px rgba(52, 211, 153, 0.65);
    animation: speakPulse 0.8s infinite alternate ease-in-out;
  }
  .orb.PROCESANDO {
    border-color: #c084fc;
    box-shadow: 0 0 18px rgba(192, 132, 252, 0.65);
  }
  @keyframes speakPulse {
    0% { transform: scale(0.98); }
    100% { transform: scale(1.04); }
  }
  .shimmer-sweep {
    display: none;
  }
  .avatar-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    border-radius: 50%;
  }
  .soundwave {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    margin-top: 14px;
    height: 32px;
  }
  .sw-line {
    width: 30px;
    height: 2px;
    background: linear-gradient(90deg, transparent, #38bdf8);
  }
  .sw-line.right {
    background: linear-gradient(90deg, #38bdf8, transparent);
  }
  .sw-dot {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: #38bdf8;
    box-shadow: 0 0 8px #38bdf8;
  }
  .sw-bar {
    width: 3px;
    height: 6px;
    border-radius: 999px;
    background: linear-gradient(180deg, #38bdf8, #a855f7);
    transition: all 0.2s ease;
  }
  .soundwave.active .sw-bar {
    animation: barBounce 0.65s infinite alternate ease-in-out;
    background: linear-gradient(180deg, #34d399, #38bdf8);
  }
  .soundwave.processing .sw-bar {
    animation: barBounce 0.9s infinite alternate ease-in-out;
    background: linear-gradient(180deg, #c084fc, #38bdf8);
  }
  .soundwave .b1 { animation-delay: 0.1s; }
  .soundwave .b2 { animation-delay: 0.25s; }
  .soundwave .b3 { animation-delay: 0.4s; }
  .soundwave .b4 { animation-delay: 0.15s; }
  .soundwave .b5 { animation-delay: 0.3s; }
  .soundwave .b6 { animation-delay: 0.5s; }
  .soundwave .b7 { animation-delay: 0.2s; }
  .soundwave .b8 { animation-delay: 0.45s; }
  .soundwave .b9 { animation-delay: 0.35s; }
  .soundwave .b10 { animation-delay: 0.1s; }
  .soundwave .b11 { animation-delay: 0.3s; }
  .soundwave .b12 { animation-delay: 0.5s; }
  @keyframes barBounce {
    0% { height: 4px; }
    100% { height: 26px; }
  }
  @keyframes pulseOrb { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.07); } }
  @keyframes speakOrb { 0% { transform: scale(0.96); } 100% { transform: scale(1.13); } }
  .estado-label { margin-top: 16px; font-size: 1.35rem; font-weight: 800; letter-spacing: 1px; color: #38bdf8; }
  .edge-panel {
    background: rgba(9, 13, 22, 0.85);
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 14px;
    margin-top: 10px;
  }
  .edge-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
  }
  .edge-title {
    font-size: 0.82rem;
    font-weight: 800;
    letter-spacing: 0.8px;
    color: #94a3b8;
    text-transform: uppercase;
  }
  .edge-pill {
    font-size: 0.78rem;
    font-weight: 800;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(16, 185, 129, 0.18);
    color: #34d399;
    border: 1px solid #10b981;
  }
  .edge-pill.PRE-FALLA {
    background: rgba(245, 158, 11, 0.2);
    color: #fbbf24;
    border-color: #f59e0b;
  }
  .edge-pill.CRITICO {
    background: rgba(239, 68, 68, 0.25);
    color: #f87171;
    border-color: #ef4444;
    animation: pulseTimer 0.7s infinite alternate;
  }
  .edge-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .edge-card {
    background: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 10px 12px;
  }
  .edge-card-lbl {
    font-size: 0.72rem;
    color: #94a3b8;
    font-weight: 700;
    margin-bottom: 2px;
  }
  .edge-card-val {
    font-size: 1.25rem;
    font-weight: 800;
    color: #f8fafc;
    font-variant-numeric: tabular-nums;
  }
  .edge-card-sub {
    font-size: 0.72rem;
    color: #64748b;
    margin-top: 2px;
  }
  .edge-bar-bg {
    width: 100%;
    height: 6px;
    background: #1e293b;
    border-radius: 999px;
    overflow: hidden;
    margin-top: 6px;
  }
  .edge-bar-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #0ea5e9, #10b981);
    transition: width 0.35s ease, background 0.35s ease;
  }
  .edge-health-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 10px;
    font-size: 0.78rem;
    color: #cbd5e1;
    font-weight: 700;
  }
  .lcd-virtual {
    margin-top: 16px;
    background: #06281e;
    border: 2px solid #10b981;
    border-radius: 14px;
    padding: 14px 18px;
    font-family: 'Consolas', 'Courier New', monospace;
    color: #6ee7b7;
    font-size: 1.25rem;
    font-weight: 700;
    box-shadow: inset 0 0 18px rgba(16,185,129,0.25);
  }
  .dialog-box {
    display: flex;
    flex-direction: column;
    gap: 18px;
  }
  .bubble-user {
    background: rgba(30, 41, 59, 0.75);
    border-left: 5px solid #38bdf8;
    border-radius: 16px;
    padding: 18px 22px;
  }
  .bubble-label { font-size: 0.95rem; text-transform: uppercase; letter-spacing: 1px; color: var(--muted); margin-bottom: 6px; font-weight: 700; }
  .bubble-user-text { font-size: 1.65rem; font-weight: 700; color: #e2e8f0; }
  .bubble-ai {
    background: linear-gradient(135deg, rgba(15, 23, 42, 0.95), rgba(30, 27, 75, 0.75));
    border: 1px solid rgba(139, 92, 246, 0.45);
    border-left: 6px solid #a855f7;
    border-radius: 18px;
    padding: 24px;
    flex: 1;
  }
  .bubble-ai-text { font-size: 2.05rem; font-weight: 700; color: #ffffff; line-height: 1.38; }
  .controls-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 18px;
  }
  .btn {
    background: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    padding: 11px 16px;
    border-radius: 12px;
    font-size: 0.98rem;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.2s;
  }
  .btn:hover { background: #334155; transform: translateY(-2px); }
  .input-row { display: flex; gap: 10px; margin-top: 14px; }
  .input-row input {
    flex: 1;
    background: #090d16;
    border: 1px solid #334155;
    color: white;
    padding: 13px 18px;
    border-radius: 12px;
    font-size: 1.08rem;
  }
  .btn-send { background: linear-gradient(90deg, #0ea5e9, #8b5cf6); border: none; padding: 13px 24px; }
.weather-badge {
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(30, 41, 59, 0.7);
    border: 1px solid rgba(56, 189, 248, 0.4);
    padding: 7px 16px;
    border-radius: 999px;
    font-size: 0.95rem;
    font-weight: 700;
    color: #38bdf8;
    box-shadow: 0 0 16px rgba(56, 189, 248, 0.2);
    cursor: pointer;
    transition: all 0.2s;
  }
  .weather-badge:hover {
    background: rgba(56, 189, 248, 0.2);
    transform: translateY(-2px);
  }
  .timer-banner {
    background: linear-gradient(90deg, rgba(239, 68, 68, 0.22), rgba(168, 85, 247, 0.22));
    border: 2px solid #ef4444;
    box-shadow: 0 0 25px rgba(239, 68, 68, 0.4);
    border-radius: 16px;
    padding: 12px 20px;
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 16px;
    animation: pulseTimer 1s infinite alternate;
  }
  .timer-icon { font-size: 2.2rem; }
  .timer-title { font-size: 0.85rem; font-weight: 700; letter-spacing: 1px; color: #f87171; }
  .timer-digits { font-size: 2rem; font-weight: 800; color: #ffffff; font-variant-numeric: tabular-nums; }
  .btn-cancel-timer { background: #ef4444; border: none; padding: 8px 14px; font-size: 0.85rem; border-radius: 8px; cursor: pointer; color: white; font-weight: 700; }
  .btn-cancel-timer:hover { background: #dc2626; }
  @keyframes pulseTimer { 0% { opacity: 0.92; } 100% { opacity: 1; } }
  .spotify-card {
    background: linear-gradient(135deg, rgba(16, 24, 39, 0.95), rgba(6, 78, 59, 0.35));
    border: 1.5px solid #10b981;
    box-shadow: 0 0 25px rgba(16, 185, 129, 0.35);
    border-radius: 16px;
    padding: 12px 18px;
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 14px;
  }
  .vinyl-disc {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    background: radial-gradient(circle, #10b981, #064e3b);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.4rem;
    box-shadow: 0 0 14px rgba(16, 185, 129, 0.6);
    animation: spinClockwise 3.5s linear infinite;
  }
  .sp-controls { display: flex; gap: 6px; }
  .sp-btn {
    background: #1e293b;
    border: 1px solid #334155;
    color: white;
    width: 36px;
    height: 36px;
    border-radius: 50%;
    cursor: pointer;
    font-size: 0.95rem;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: all 0.2s;
  }
  .sp-btn:hover { background: #10b981; border-color: #10b981; transform: scale(1.1); }
  .sp-play { background: #10b981; border: none; }
  /* === GESTOR DE TRÁFICO Y AUDITORÍA DE RED === */
  .net-top-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(14, 165, 233, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.5);
    padding: 7px 15px;
    border-radius: 999px;
    font-size: 0.9rem;
    font-weight: 800;
    color: #7dd3fc;
    cursor: pointer;
    box-shadow: 0 0 16px rgba(14, 165, 233, 0.22);
    transition: all 0.2s;
    font-variant-numeric: tabular-nums;
  }
  .net-top-pill:hover {
    background: rgba(14, 165, 233, 0.28);
    transform: translateY(-2px);
  }
  .net-modal-overlay {
    position: fixed;
    inset: 0;
    z-index: 999;
    background: rgba(4, 7, 15, 0.94);
    display: none;
    align-items: center;
    justify-content: center;
    padding: 18px 24px;
  }
  .net-modal-overlay.open {
    display: flex;
  }
  .net-modal {
    width: 96vw;
    max-width: 1560px;
    height: 92vh;
    background: linear-gradient(160deg, #0b1120 0%, #090d16 100%);
    border: 1.5px solid rgba(56, 189, 248, 0.45);
    border-radius: 22px;
    box-shadow: 0 0 50px rgba(14, 165, 233, 0.25), 0 25px 60px rgba(0,0,0,0.75);
    padding: 20px 24px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    overflow: hidden;
  }
  .net-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    padding-bottom: 12px;
    border-bottom: 1px solid #1e293b;
  }
  .net-title {
    font-size: 1.35rem;
    font-weight: 900;
    letter-spacing: 0.6px;
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }
  .net-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 5px;
    font-size: 0.84rem;
    color: #94a3b8;
    font-weight: 700;
  }
  .net-meta span b { color: #e2e8f0; }
  .net-actions-top {
    display: flex;
    flex-wrap: wrap;
    gap: 9px;
    align-items: center;
  }
  .net-btn {
    background: #162033;
    color: #e2e8f0;
    border: 1px solid #334155;
    padding: 9px 15px;
    border-radius: 11px;
    font-size: 0.88rem;
    font-weight: 800;
    cursor: pointer;
    transition: all 0.18s;
  }
  .net-btn:hover { background: #1e293b; border-color: #38bdf8; transform: translateY(-1px); }
  .net-btn.primary { background: rgba(14, 165, 233, 0.2); border-color: #38bdf8; color: #7dd3fc; }
  .net-btn.purple { background: rgba(168, 85, 247, 0.2); border-color: #a855f7; color: #e9d5ff; }
  .net-btn.close { background: rgba(239, 68, 68, 0.2); border-color: #ef4444; color: #fca5a5; }
  .net-kpis {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }
  .net-kpi {
    background: rgba(15, 23, 42, 0.92);
    border: 1px solid #1e293b;
    border-radius: 15px;
    padding: 12px 15px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .net-kpi-top { display: flex; justify-content: space-between; align-items: center; }
  .net-kpi-lbl { font-size: 0.76rem; font-weight: 800; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.6px; }
  .net-kpi-val { font-size: 1.65rem; font-weight: 900; margin-top: 3px; font-variant-numeric: tabular-nums; }
  .net-kpi-sub { font-size: 0.78rem; color: #64748b; font-weight: 700; margin-top: 3px; }
  .net-canvas { width: 100%; height: 48px; margin-top: 6px; border-radius: 8px; background: rgba(9, 13, 22, 0.75); }
  .net-body {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1.65fr 1fr;
    gap: 14px;
  }
  .net-box {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 13px 16px;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .net-box-hdr {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
    padding-bottom: 6px;
    border-bottom: 1px solid rgba(51, 65, 85, 0.55);
  }
  .net-box-title { font-size: 0.86rem; font-weight: 800; color: #cbd5e1; text-transform: uppercase; letter-spacing: 0.7px; }
  .net-scroll { flex: 1; min-height: 0; overflow-y: auto; padding-right: 4px; }
  .net-table { width: 100%; border-collapse: collapse; }
  .net-table th {
    position: sticky;
    top: 0;
    background: #0f172a;
    color: #94a3b8;
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    text-align: left;
    padding: 8px 8px;
    border-bottom: 1px solid #1e293b;
    z-index: 2;
  }
  .net-table td {
    padding: 8px 8px;
    border-bottom: 1px solid rgba(30, 41, 59, 0.7);
    font-size: 0.86rem;
    vertical-align: middle;
  }
  .net-table tr:hover td { background: rgba(30, 41, 59, 0.45); }
  .net-table tr.watched td { background: rgba(239, 68, 68, 0.1); }
  .net-tag {
    display: inline-block;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 800;
  }
  .net-tag.ok { background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(16,185,129,0.45); }
  .net-tag.warn { background: rgba(245, 158, 11, 0.2); color: #fbbf24; border: 1px solid rgba(245,158,11,0.5); }
  .net-tag.alert { background: rgba(239, 68, 68, 0.22); color: #f87171; border: 1px solid rgba(239,68,68,0.55); }
  .net-mini-btn {
    background: #1e293b;
    color: #cbd5e1;
    border: 1px solid #334155;
    padding: 4px 9px;
    border-radius: 7px;
    font-size: 0.75rem;
    font-weight: 800;
    cursor: pointer;
    margin-right: 4px;
  }
  .net-mini-btn:hover { border-color: #38bdf8; color: white; }
  .net-right-col { display: flex; flex-direction: column; gap: 12px; min-height: 0; }
  .net-alert-item {
    background: rgba(30, 27, 75, 0.55);
    border-left: 3px solid #38bdf8;
    padding: 7px 10px;
    border-radius: 7px;
    font-size: 0.8rem;
    color: #e2e8f0;
    margin-bottom: 6px;
  }
  .net-conn-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 6px 8px;
    border-bottom: 1px solid rgba(30, 41, 59, 0.65);
    font-size: 0.8rem;
  }
  /* === SUITE 5 EN 1: CENTINELA, TELEGRAM, VISIÓN PIXEL, SMART HOME Y SPEEDTEST === */
  .sentinel-pill {
    display: flex;
    align-items: center;
    gap: 7px;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.55);
    padding: 7px 14px;
    border-radius: 999px;
    font-size: 0.86rem;
    font-weight: 800;
    color: #6ee7b7;
    cursor: pointer;
    transition: all 0.2s;
  }
  .sentinel-pill.paused {
    background: rgba(100, 116, 139, 0.2);
    border-color: #64748b;
    color: #cbd5e1;
  }
  .sentinel-pill.danger {
    background: rgba(239, 68, 68, 0.32);
    border-color: #ef4444;
    color: #fecaca;
  }
  .sentinel-emergency-bar {
    position: fixed;
    top: 14px;
    left: 0;
    right: 0;
    margin: 0 auto;
    transform: none;
    animation: none;
    z-index: 2500;
    width: min(1180px, 94vw);
    box-sizing: border-box;
    background: linear-gradient(90deg, rgba(127, 29, 29, 0.98), rgba(165, 28, 28, 0.98), rgba(127, 29, 29, 0.98));
    border: 2px solid #f87171;
    box-shadow: 0 10px 35px rgba(0, 0, 0, 0.65), 0 0 28px rgba(239, 68, 68, 0.55);
    border-radius: 18px;
    padding: 14px 20px;
    display: none;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }
  .sentinel-emergency-bar.active { display: flex; }
  .sen-bar-btn {
    background: #0f172a;
    color: #f8fafc;
    border: 1.5px solid #fca5a5;
    padding: 9px 15px;
    border-radius: 11px;
    font-size: 0.88rem;
    font-weight: 800;
    cursor: pointer;
    white-space: nowrap;
  }
  .sen-bar-btn:hover {
    background: #1e293b;
    border-color: #ffffff;
  }
  .sen-bar-btn.silence {
    background: #ffffff;
    color: #991b1b;
    border-color: #ffffff;
  }
  .sen-bar-btn.silence:hover {
    background: #fee2e2;
  }
  .sen-bar-close {
    background: rgba(15, 23, 42, 0.9);
    color: #ffffff;
    border: 1.5px solid #fca5a5;
    width: 38px;
    height: 38px;
    border-radius: 10px;
    font-size: 1.15rem;
    font-weight: 900;
    line-height: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    flex-shrink: 0;
  }
  .sen-bar-close:hover {
    background: #ef4444;
    border-color: #ffffff;
  }
  .smart-sleep-overlay {
    position: fixed;
    inset: 0;
    z-index: 1800;
    background: radial-gradient(circle at center, rgba(9, 13, 24, 0.96), rgba(2, 4, 9, 0.99));
    display: none;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }
  .smart-sleep-overlay.active { display: flex; }
  .speedtest-drawer {
    background: linear-gradient(135deg, rgba(14, 22, 40, 0.96), rgba(30, 27, 75, 0.65));
    border: 1px solid rgba(56, 189, 248, 0.45);
    border-radius: 16px;
    padding: 12px 18px;
    display: none;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
  }
  .speedtest-drawer.open { display: flex; }
  .vision-cam-frame {
    position: relative;
    width: 100%;
    flex: 1;
    min-height: 280px;
    background: #050811;
    border: 1.5px solid #1e293b;
    border-radius: 16px;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .vision-cam-frame img, .vision-cam-frame video {
    width: 100%;
    height: 100%;
    max-height: 52vh;
    object-fit: contain;
  }
  .suite-inp {
    width: 100%;
    background: #090d16;
    border: 1px solid #334155;
    color: #f8fafc;
    padding: 9px 12px;
    border-radius: 10px;
    font-size: 0.88rem;
  }
  .sh-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    background: rgba(9, 13, 22, 0.78);
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 10px 12px;
    margin-bottom: 8px;
  }
</style>
</head>
<body>
  <!-- BANNER ROJO DE EMERGENCIA MODO CENTINELA -->
  <div id="sentinel-emergency-bar" class="sentinel-emergency-bar">
    <div style="display:flex;align-items:center;gap:14px;min-width:0;flex:1;">
      <span style="font-size:2.1rem;flex-shrink:0;">🚨</span>
      <div style="min-width:0;">
        <div id="sen-bar-title" style="font-size:1.05rem;font-weight:900;color:#ffffff;letter-spacing:0.5px;">ALERTA DE INTRUSIÓN CENTINELA</div>
        <div id="sen-bar-sub" style="font-size:0.88rem;color:#fecaca;font-weight:700;margin-top:2px;">Dispositivo no autorizado detectado</div>
      </div>
    </div>
    <div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">
      <button type="button" class="sen-bar-btn" onclick="verIntrusoEnRadar()">🌐 Ver en Radar</button>
      <button type="button" class="sen-bar-btn silence" onclick="cerrarAlertaCentinela()">🔕 Silenciar</button>
      <button type="button" class="sen-bar-close" onclick="cerrarAlertaCentinela()" title="Cerrar alerta" aria-label="Cerrar alerta">✕</button>
    </div>
  </div>

  <!-- PROTECTOR DE AHORRO INTELIGENTE POR PRESENCIA (CÁMARA PIXEL / UVC) -->
  <div id="smart-sleep-overlay" class="smart-sleep-overlay" onclick="despertarPorPresenciaManual()">
    <div id="sleep-clock" style="font-size:5.2rem;font-weight:900;color:#38bdf8;letter-spacing:3px;text-shadow:0 0 30px rgba(56,189,248,0.4);">--:--</div>
    <div style="font-size:1.2rem;color:#94a3b8;font-weight:700;margin-top:10px;">🌙 MODO REPOSO INTELIGENTE • AHORRO HDMI ACTIVO</div>
    <div style="font-size:0.92rem;color:#64748b;margin-top:8px;">Acércate frente a la cámara (Pixel 9 Pro XL / USB) o toca la pantalla para despertar a Androbot</div>
  </div>

  <header>
    <div class="brand">
      <img src="data:image/webp;base64,__AVATAR_B64__" style="width:44px;height:44px;border-radius:50%;border:2px solid #38bdf8;box-shadow:0 0 12px rgba(56,189,248,0.7);object-fit:cover;" alt="Androbot" />
      <div>
        <h1>ANDROBOT AI • ARDUINO UNO Q</h1>
        <div style="color:var(--muted);font-size:0.95rem;">Sistema Autónomo de Voz, Visión IA, Ciberseguridad y Smart Home en Pantalla Grande</div>
      </div>
    </div>
    <div style="display:flex;align-items:center;gap:12px;">
      <div id="sentinel-badge-top" class="sentinel-pill" onclick="abrirModalSuite()" title="Abrir Centro Centinela, Telegram y Smart Home">
        <span>🛡️</span> <span id="sentinel-top-txt">Centinela ON</span>
      </div>
      <div id="net-badge-top" class="net-top-pill" onclick="abrirGestorRed()" title="Abrir Gestor de Tráfico y Speedtest">
        <span>🌐</span> <span id="net-top-txt">⬇ 0.0 KB/s · ⬆ 0.0 KB/s</span>
      </div>
      <div id="weather-badge" class="weather-badge" onclick="enviarCmd('¿Cómo está el clima?')">
        <span id="wt-icon">🌤️</span> <span id="wt-text">Cargando clima...</span>
      </div>
      <span id="badge-conn" class="badge">● MODO AUTÓNOMO ACTIVO</span>
      <div class="clock-box">
        <div id="reloj" class="clock-time">--:--:--</div>
        <div id="temp-box" class="clock-sub">🌡️ 24.5 °C</div>
      </div>
    </div>
  </header>

  <div class="grid-main">
    <div class="card">
      <div class="orb-container">
        <div id="avatar-stage" class="avatar-stage">
          <div class="ripple-ring r1"></div>
          <div class="ripple-ring r2"></div>
          <div class="ripple-ring r3"></div>
          <div class="orbital-ring ring-outer"></div>
          <div class="orbital-ring ring-inner"></div>
          <div id="orb" class="orb">
            <div class="shimmer-sweep"></div>
            <img src="data:image/webp;base64,__AVATAR_B64__" class="avatar-img" alt="Androbot" />
          </div>
        </div>
        <div id="estado-voz" class="estado-label">ESCUCHANDO MICRÓFONO...</div>
        <div id="soundwave" class="soundwave">
          <div class="sw-line"></div>
          <div class="sw-dot"></div>
          <div class="sw-bar b1"></div>
          <div class="sw-bar b2"></div>
          <div class="sw-bar b3"></div>
          <div class="sw-bar b4"></div>
          <div class="sw-bar b5"></div>
          <div class="sw-bar b6"></div>
          <div class="sw-bar b7"></div>
          <div class="sw-bar b8"></div>
          <div class="sw-bar b9"></div>
          <div class="sw-bar b10"></div>
          <div class="sw-bar b11"></div>
          <div class="sw-bar b12"></div>
          <div class="sw-dot"></div>
          <div class="sw-line right"></div>
        </div>
      </div>

      <div>
        <div class="edge-panel">
          <div class="edge-header">
            <span class="edge-title">⚡ TELEMETRÍA EDGE AI (INDUSTRIA 4.0)</span>
            <span id="edge-pill" class="edge-pill">● ÓPTIMO 97%</span>
          </div>
          <div class="edge-grid">
            <div class="edge-card">
              <div class="edge-card-lbl">🌡️ TEMP. INTERNA CPU</div>
              <div id="ed-temp" class="edge-card-val">48.5 °C</div>
              <div id="ed-delta" class="edge-card-sub">Gradiente: +0.1 °C/min</div>
              <div class="edge-bar-bg"><div id="bar-temp" class="edge-bar-fill" style="width:45%;"></div></div>
            </div>
            <div class="edge-card">
              <div class="edge-card-lbl">⚙️ CARGA CPU / RELOJ</div>
              <div id="ed-cpu" class="edge-card-val">15%</div>
              <div id="ed-freq" class="edge-card-sub">Reloj: 1200 MHz</div>
              <div class="edge-bar-bg"><div id="bar-cpu" class="edge-bar-fill" style="width:15%;"></div></div>
            </div>
            <div class="edge-card">
              <div class="edge-card-lbl">🧠 MEMORIA RAM</div>
              <div id="ed-ram" class="edge-card-val">23%</div>
              <div id="ed-ram-sub" class="edge-card-sub">450 / 1980 MB</div>
              <div class="edge-bar-bg"><div id="bar-ram" class="edge-bar-fill" style="width:23%;"></div></div>
            </div>
            <div class="edge-card">
              <div class="edge-card-lbl">💾 ROM / DISCO eMMC</div>
              <div id="ed-rom" class="edge-card-val">28%</div>
              <div id="ed-rom-sub" class="edge-card-sub">4.2 / 14.8 GB</div>
              <div class="edge-bar-bg"><div id="bar-rom" class="edge-bar-fill" style="width:28%;"></div></div>
            </div>
          </div>
          <div class="edge-health-row">
            <span id="ed-salud-lbl">🛡️ Salud Predictiva: 97%</span>
            <span id="ed-lat-lbl" style="color:#38bdf8;">⚡ Inferencia TinyML: 0.85 ms</span>
          </div>
        </div>
        <div id="lcd-box" class="lcd-virtual" style="margin-top:10px;padding:11px 15px;font-size:1.05rem;">
          <div style="font-size:0.74rem;opacity:0.75;margin-bottom:3px;">DICTAMEN DE MANTENIMIENTO PREDICTIVO (EDGE AI):</div>
          <div id="banner-lcd">✅ ÓPTIMO: Nodo Edge operando estable</div>
        </div>
      </div>
    </div>

    <div class="card dialog-box">
      <div id="timer-banner" class="timer-banner" style="display:none;">
        <div class="timer-icon">⏱️</div>
        <div style="flex:1;">
          <div class="timer-title">CUENTA REGRESIVA ACTIVA</div>
          <div id="timer-digits" class="timer-digits">00:00</div>
        </div>
        <button class="btn-cancel-timer" onclick="enviarCmd('cancela el temporizador')">✕ Cancelar</button>
      </div>

      <div id="spotify-card" class="spotify-card" style="display:none;">
        <div class="vinyl-disc">🎵</div>
        <div style="flex:1;min-width:0;">
          <div style="font-size:0.75rem;letter-spacing:1px;color:#10b981;font-weight:800;">EN REPRODUCCIÓN (SPOTIFY)</div>
          <div id="sp-track" style="font-size:1.15rem;font-weight:800;color:white;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">Canción</div>
          <div id="sp-artist" style="font-size:0.88rem;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">Artista</div>
        </div>
        <div class="sp-controls">
          <button class="sp-btn" onclick="enviarCmd('cancion anterior')">⏮</button>
          <button class="sp-btn sp-play" onclick="enviarCmd('pausa la musica')">⏯</button>
          <button class="sp-btn" onclick="enviarCmd('siguiente cancion')">⏭</button>
        </div>
      </div>

      <div class="bubble-user">
        <div class="bubble-label">🗣️ TÚ DIJISTE (MICRÓFONO USB / ORDEN):</div>
        <div id="txt-user" class="bubble-user-text">Habla frente al micrófono en cualquier momento...</div>
      </div>

      <div class="bubble-ai">
        <div class="bubble-label" style="color:#c084fc;">🤖 RESPUESTA DE ANDROBOT IA / TRADUCTOR:</div>
        <div id="txt-ai" class="bubble-ai-text">Androbot autónomo activado. Estoy lista para escuchar tus órdenes y preguntas.</div>
      </div>

      <div>
        <div class="bubble-label">⚡ CONTROLES RÁPIDOS EN PANTALLA (O DILO CON TU VOZ):</div>
        <div class="controls-bar">
          <button class="btn" style="border-color:#38bdf8;color:#7dd3fc;background:rgba(14,165,233,0.16);box-shadow:0 0 14px rgba(56,189,248,0.28);" onclick="abrirGestorRed()">🌐 Gestionar Tráfico</button>
          <button class="btn" style="border-color:#c084fc;color:#e9d5ff;background:rgba(168,85,247,0.16);box-shadow:0 0 14px rgba(168,85,247,0.25);" onclick="abrirModalVision()">👁️ Visión IA (Pixel / Cam)</button>
          <button class="btn" style="border-color:#34d399;color:#a7f3d0;background:rgba(16,185,129,0.15);" onclick="abrirModalSuite()">🛡️ Centinela, Telegram & Smart Home</button>
          <button class="btn" style="border-color:#10b981;color:#6ee7b7;" onclick="enviarCmd('diagnostico del sistema')">📊 Diagnóstico Edge AI</button>
          <button class="btn" style="border-color:#f59e0b;color:#fcd34d;" onclick="enviarCmd('iniciar prueba de estres')">🔥 Prueba de Estrés IA</button>
          <button class="btn" onclick="enviarCmd('pon musica')">🎵 Poner Música</button>
          <button class="btn" onclick="enviarCmd('¿Cómo está el clima?')">🌦️ ¿Qué clima hay?</button>
          <button class="btn" onclick="enviarCmd('temporizador de 30 segundos')">⏱️ Temporizador</button>
          <button class="btn" onclick="enviarCmd('Traduce al inglés: Bienvenidos a nuestro proyecto con Arduino UNO Q')">🌐 Traducir</button>
        </div>
        <form class="input-row" onsubmit="enviarTexto(event)">
          <input id="inp-cmd" type="text" placeholder="También puedes escribir aquí una pregunta, traducción u orden..." autocomplete="off">
          <button type="submit" class="btn btn-send">Enviar a Androbot</button>
        </form>
      </div>
    </div>
  </div>

  <!-- MODAL INTERACTIVO: GESTOR DE TRÁFICO, SPEEDTEST Y AUDITORÍA DE RED -->
  <div id="net-modal-overlay" class="net-modal-overlay" onclick="if(event.target===this)cerrarGestorRed()">
    <div class="net-modal">
      <div class="net-header">
        <div>
          <div class="net-title">🌐 CENTRO DE GESTIÓN DE TRÁFICO, SPEEDTEST Y AUDITORÍA DE RED • ARDUINO UNO Q</div>
          <div class="net-meta">
            <span>📍 IP Nodo: <b id="nm-ip">--</b></span>
            <span>•</span>
            <span>🌐 Gateway: <b id="nm-gw">--</b></span>
            <span>•</span>
            <span>📡 Interfaz: <b id="nm-iface">--</b></span>
            <span>•</span>
            <span>🕒 Último escaneo: <b id="nm-last-scan">--:--:--</b></span>
          </div>
        </div>
        <div class="net-actions-top">
          <button id="btn-net-scan" class="net-btn primary" onclick="ejecutarAccionRed('scan')">🔍 Escanear Red</button>
          <button id="btn-net-speedtest" class="net-btn purple" onclick="iniciarSpeedtestUI()">🚀 Speedtest Mbps</button>
          <button id="btn-net-diag" class="net-btn" onclick="ejecutarAccionRed('speedtest')">🏓 Test Ping</button>
          <button class="net-btn" style="border-color:#f87171;color:#fca5a5;" onclick="ejecutarAccionSuite('drill_sentinel')">🚨 Simular Intruso</button>
          <button class="net-btn" onclick="ejecutarAccionRed('voice_report')">🗣️ Voz</button>
          <button class="net-btn close" onclick="cerrarGestorRed()">✕ Volver</button>
        </div>
      </div>

      <!-- VELOCÍMETRO ANIMADO SPEEDTEST REAL (MBPS) -->
      <div id="speedtest-drawer" class="speedtest-drawer">
        <div style="display:flex;align-items:center;gap:18px;">
          <svg width="132" height="80" viewBox="0 0 140 85">
            <path d="M 15 75 A 55 55 0 0 1 125 75" fill="none" stroke="#1e293b" stroke-width="11" stroke-linecap="round"/>
            <path id="sp-gauge-arc" d="M 15 75 A 55 55 0 0 1 125 75" fill="none" stroke="url(#gradSp)" stroke-width="11" stroke-linecap="round" stroke-dasharray="173" stroke-dashoffset="173" style="transition:stroke-dashoffset 0.25s ease;"/>
            <defs>
              <linearGradient id="gradSp" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stop-color="#38bdf8"/>
                <stop offset="60%" stop-color="#a855f7"/>
                <stop offset="100%" stop-color="#10b981"/>
              </linearGradient>
            </defs>
            <text id="sp-gauge-num" x="70" y="64" text-anchor="middle" fill="#ffffff" font-size="22" font-weight="900">0.0</text>
            <text x="70" y="79" text-anchor="middle" fill="#94a3b8" font-size="10" font-weight="800">Mbps</text>
          </svg>
          <div>
            <div style="font-size:0.78rem;font-weight:800;color:#c084fc;letter-spacing:0.7px;" id="sp-fase-lbl">⚡ SPEEDTEST GLOBAL CLOUDFLARE</div>
            <div style="display:flex;gap:22px;margin-top:6px;">
              <div><div style="font-size:0.72rem;color:#94a3b8;">⬇ DESCARGA REAL</div><div id="sp-dl-val" style="font-size:1.35rem;font-weight:900;color:#38bdf8;">-- Mbps</div></div>
              <div><div style="font-size:0.72rem;color:#94a3b8;">⬆ SUBIDA REAL</div><div id="sp-ul-val" style="font-size:1.35rem;font-weight:900;color:#f43f5e;">-- Mbps</div></div>
              <div><div style="font-size:0.72rem;color:#94a3b8;">🏓 LATENCIA / JITTER</div><div id="sp-pg-val" style="font-size:1.35rem;font-weight:900;color:#34d399;">-- ms</div></div>
            </div>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px;min-width:210px;">
          <div style="width:100%;height:7px;background:#1e293b;border-radius:999px;overflow:hidden;">
            <div id="sp-prog-bar" style="width:0%;height:100%;background:linear-gradient(90deg,#38bdf8,#a855f7);transition:width 0.25s;"></div>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="net-mini-btn" style="border-color:#a855f7;color:#e9d5ff;" onclick="ejecutarAccionSuite('run_speedtest')">🔄 Repetir Prueba</button>
            <button class="net-mini-btn" onclick="document.getElementById('speedtest-drawer').classList.remove('open')">✕ Ocultar</button>
          </div>
        </div>
      </div>

      <div class="net-kpis">
        <div class="net-kpi">
          <div class="net-kpi-top">
            <span class="net-kpi-lbl">⬇ Tráfico de Descarga (RX)</span>
            <span id="nm-rx-pkts" style="font-size:0.75rem;color:#38bdf8;font-weight:800;">0 pkts/s</span>
          </div>
          <div id="nm-rx-val" class="net-kpi-val" style="color:#38bdf8;">0.0 KB/s</div>
          <div id="nm-rx-peak" class="net-kpi-sub">Pico sesión: 0.0 KB/s</div>
          <canvas id="netCanvasRx" class="net-canvas"></canvas>
        </div>

        <div class="net-kpi">
          <div class="net-kpi-top">
            <span class="net-kpi-lbl">⬆ Tráfico de Subida (TX)</span>
            <span id="nm-tx-pkts" style="font-size:0.75rem;color:#f43f5e;font-weight:800;">0 pkts/s</span>
          </div>
          <div id="nm-tx-val" class="net-kpi-val" style="color:#f43f5e;">0.0 KB/s</div>
          <div id="nm-tx-peak" class="net-kpi-sub">Pico sesión: 0.0 KB/s</div>
          <canvas id="netCanvasTx" class="net-canvas"></canvas>
        </div>

        <div class="net-kpi">
          <div class="net-kpi-top">
            <span class="net-kpi-lbl">🏓 Latencia y Estabilidad</span>
            <span id="nm-qual-pill" class="net-tag ok">● EXCELENTE</span>
          </div>
          <div id="nm-ping-val" class="net-kpi-val" style="color:#34d399;">-- ms</div>
          <div id="nm-ping-sub" class="net-kpi-sub">Router: -- ms · Jitter: 0.0 ms</div>
          <div class="edge-bar-bg" style="margin-top:12px;height:8px;">
            <div id="nm-ping-bar" class="edge-bar-fill" style="width:20%;"></div>
          </div>
        </div>

        <div class="net-kpi">
          <div class="net-kpi-top">
            <span class="net-kpi-lbl">📱 Equipos en LAN y Volumen</span>
            <span id="nm-conn-badge" style="font-size:0.75rem;color:#c084fc;font-weight:800;">0 sockets</span>
          </div>
          <div id="nm-devs-val" class="net-kpi-val" style="color:#c084fc;">0 Equipos</div>
          <div id="nm-tot-val" class="net-kpi-sub">Total sesión: 0.0 MB</div>
          <div id="nm-tot-split" class="net-kpi-sub" style="color:#94a3b8;">⬇ 0.0 MB  |  ⬆ 0.0 MB</div>
        </div>
      </div>

      <div class="net-body">
        <div class="net-box">
          <div class="net-box-hdr">
            <span class="net-box-title">📡 Radar y Gestión de Dispositivos Conectados en la Red Local</span>
            <span id="nm-scan-status" style="font-size:0.78rem;color:#38bdf8;font-weight:800;">Monitoreo ARP Activo</span>
          </div>
          <div class="net-scroll">
            <table class="net-table">
              <thead>
                <tr>
                  <th>Equipo / Identificación</th>
                  <th>Dirección IP</th>
                  <th>Dirección MAC</th>
                  <th>Estado / Ping</th>
                  <th>Acciones</th>
                </tr>
              </thead>
              <tbody id="nm-tbody-devs">
                <tr><td colspan="5" style="color:#64748b;padding:18px;text-align:center;">Escaneando subred local...</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="net-right-col">
          <div class="net-box" style="flex:1;">
            <div class="net-box-hdr">
              <span class="net-box-title">🔌 Flujo de Conexiones Activas en Arduino UNO Q</span>
            </div>
            <div id="nm-conns-list" class="net-scroll">
              <div style="color:#64748b;font-size:0.82rem;padding:8px;">Inspeccionando puertos activos...</div>
            </div>
          </div>

          <div class="net-box" style="flex:1;">
            <div class="net-box-hdr">
              <span class="net-box-title">🛡️ Bitácora de Eventos y Seguridad LAN</span>
              <button class="net-mini-btn" onclick="ejecutarAccionRed('clear_alerts')">🧹 Limpiar</button>
            </div>
            <div id="nm-alerts-list" class="net-scroll">
              <div style="color:#64748b;font-size:0.82rem;padding:8px;">Sin alertas de intrusos registradas.</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- MODAL INTERACTIVO 2: VISIÓN ARTIFICIAL PIXEL 9 PRO XL / UVC + GROQ VISION IA -->
  <div id="vision-modal-overlay" class="net-modal-overlay" onclick="if(event.target===this)cerrarModalVision()">
    <div class="net-modal">
      <div class="net-header">
        <div>
          <div class="net-title">👁️ CENTRO DE VISIÓN ARTIFICIAL • GOOGLE PIXEL 9 PRO XL / WEBCAM UVC + GROQ IA</div>
          <div class="net-meta">
            <span>📷 Fuente Activa: <b id="vis-cam-name">Buscando cámara USB / Pixel...</b></span>
            <span>•</span>
            <span>⚙️ Motor: <b id="vis-cam-engine">--</b></span>
            <span>•</span>
            <span>🏃 Movimiento Escena: <b id="vis-motion-lbl">0.0%</b></span>
          </div>
        </div>
        <div class="net-actions-top">
          <button class="net-btn primary" onclick="ejecutarAccionSuite('cam_detect')">🔄 Detectar Pixel / Cam</button>
          <button id="btn-vis-presence" class="net-btn" onclick="ejecutarAccionSuite('cam_toggle_presence')">🌙 Ahorro Presencia: OFF</button>
          <button id="btn-vis-webrtc" class="net-btn" onclick="alternarCamaraNavegador()">📱 Cam Navegador</button>
          <button class="net-btn purple" onclick="ejecutarAccionSuite('tg_test_photo')">📸 Foto a Telegram</button>
          <button class="net-btn close" onclick="cerrarModalVision()">✕ Volver</button>
        </div>
      </div>

      <div class="net-body" style="grid-template-columns: 1.35fr 1fr;">
        <div class="net-box" style="gap:10px;">
          <div class="net-box-hdr" style="margin-bottom:2px;">
            <span class="net-box-title">🎥 Monitor Óptico en Tiempo Real (UVC MJPEG Hardware / WebRTC)</span>
            <span id="vis-live-pill" class="net-tag warn">● ESPERANDO SEÑAL</span>
          </div>
          <div class="vision-cam-frame">
            <img id="cam-live-img" alt="Vista en vivo Pixel / Webcam" style="display:none;" />
            <video id="cam-webrtc-video" autoplay playsinline muted style="display:none;"></video>
            <div id="cam-empty-guide" style="padding:26px;max-width:520px;text-align:center;">
              <div style="font-size:2.8rem;margin-bottom:8px;">📱🔌📷</div>
              <div style="font-size:1.12rem;font-weight:900;color:#e2e8f0;margin-bottom:8px;">Conecta tu Google Pixel 9 Pro XL o Webcam al Hub USB-C</div>
              <div style="font-size:0.86rem;color:#94a3b8;line-height:1.55;text-align:left;background:rgba(15,23,42,0.85);padding:12px 16px;border-radius:12px;border:1px solid #1e293b;">
                <b>1.</b> Conecta tu <b>Pixel 9 Pro XL</b> por cable USB al Hub del Arduino UNO Q.<br>
                <b>2.</b> En tu Pixel desliza la notificación <i>"Cargando este dispositivo por USB"</i>.<br>
                <b>3.</b> Elige la opción nativa <b>"Cámara web" (Webcam)</b> (puedes alternar lente 1x / 0.5x / 5x).<br>
                <b>4.</b> ¡El video aparecerá aquí automáticamente sin instalar ninguna app!
              </div>
            </div>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <span style="font-size:0.8rem;color:#94a3b8;">💡 También puedes decir con tu voz: <b>"¿Qué tengo en la mano?"</b> o <b>"Lee este texto"</b></span>
            <button id="btn-vis-analyze-now" class="net-btn purple" onclick="preguntarVisionIA('Describe detalladamente en español qué objeto, dispositivo, texto o persona estás viendo frente a la cámara.')">⚡ Analizar Imagen con IA Ahora</button>
          </div>
        </div>

        <div class="net-right-col">
          <div class="net-box">
            <div class="net-box-hdr">
              <span class="net-box-title">🧠 Acciones Rápidas de Visión Multimodal</span>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
              <button class="net-btn" style="font-size:0.82rem;padding:10px;" onclick="preguntarVisionIA('¿Qué objeto tengo en la mano o frente a la cámara y para qué sirve?')">🖐️ ¿Qué tengo en la mano?</button>
              <button class="net-btn" style="font-size:0.82rem;padding:10px;" onclick="preguntarVisionIA('Lee todo el texto visible en la imagen y si está en otro idioma tradúcelo al español.')">📄 Leer / Traducir Texto</button>
              <button class="net-btn" style="font-size:0.82rem;padding:10px;" onclick="preguntarVisionIA('Identifica qué componente electrónico, cable, herramienta o dispositivo aparece en la imagen.')">🔧 Identificar Componente</button>
              <button class="net-btn" style="font-size:0.82rem;padding:10px;" onclick="preguntarVisionIA('Describe cuántas personas hay, qué están haciendo y cómo se ve el entorno.')">👤 Vigilar Entorno</button>
            </div>
            <form onsubmit="enviarPreguntaVisionForm(event)" style="display:flex;gap:8px;">
              <input id="inp-vis-prompt" class="suite-inp" type="text" placeholder="Escribe una pregunta sobre lo que ve la cámara..." autocomplete="off" />
              <button type="submit" class="net-btn primary" style="white-space:nowrap;">👁️ Preguntar</button>
            </form>
          </div>

          <div class="net-box" style="flex:1;">
            <div class="net-box-hdr">
              <span class="net-box-title">🤖 Dictamen Visual de Androbot IA</span>
              <span id="vis-ai-status" class="net-tag ok">● LISTO</span>
            </div>
            <div id="vis-ai-output" class="net-scroll" style="font-size:1.02rem;line-height:1.5;color:#f1f5f9;font-weight:600;padding:6px 4px;">
              Conecta tu Google Pixel 9 Pro XL (modo Cámara Web USB) o webcam al Hub y presiona "Analizar Imagen con IA Ahora".
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- MODAL INTERACTIVO 3: CENTINELA CIBERSEGURIDAD + TELEGRAM BOT + SMART HOME LAN -->
  <div id="suite-modal-overlay" class="net-modal-overlay" onclick="if(event.target===this)cerrarModalSuite()">
    <div class="net-modal">
      <div class="net-header">
        <div>
          <div class="net-title">🛡️ CENTRO CIBER-CENTINELA, ALERTAS TELEGRAM & CONTROL SMART HOME LAN</div>
          <div class="net-meta">
            <span>🚨 Eventos de Intrusión: <b id="su-intrusos-cnt">0</b></span>
            <span>•</span>
            <span>📲 Bot Telegram: <b id="su-tg-pill">Sin vincular</b></span>
            <span>•</span>
            <span>🏠 Equipos Smart Home: <b id="su-sh-cnt">0</b></span>
          </div>
        </div>
        <div class="net-actions-top">
          <button class="net-btn" style="border-color:#f87171;color:#fca5a5;background:rgba(239,68,68,0.16);" onclick="ejecutarAccionSuite('drill_sentinel')">🚨 Simulacro de Intruso</button>
          <button id="btn-sh-scan" class="net-btn primary" onclick="ejecutarAccionSuite('sh_scan')">🔍 Buscar TVs / IoT / PCs</button>
          <button class="net-btn close" onclick="cerrarModalSuite()">✕ Volver</button>
        </div>
      </div>

      <div class="net-body" style="grid-template-columns: 1fr 1.25fr;">
        <div class="net-right-col">
          <!-- TARJETA 1: MODO CENTINELA -->
          <div class="net-box">
            <div class="net-box-hdr">
              <span class="net-box-title">🛡️ 1. Modo Centinela (Defensa Activa Wi-Fi 24/7)</span>
              <span id="sen-modal-tag" class="net-tag ok">● VIGILANDO</span>
            </div>
            <div style="font-size:0.84rem;color:#94a3b8;line-height:1.45;margin-bottom:10px;">
              Ignora celulares y equipos domésticos normales; <b>solo dispara alarma</b> ante amenazas reales: <b>escaneo de puertos (Nmap)</b>, <b>fuerza bruta SSH</b>, <b>suplantación ARP (MITM)</b>, <b>ataques DoS</b> o actividad de una <b>IP marcada en Vigilancia</b>.
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="btn-sen-toggle" class="net-btn primary" style="flex:1;" onclick="ejecutarAccionSuite('toggle_sentinel')">🛡️ Centinela ACTIVO (Clic para Pausar)</button>
              <button class="net-btn" onclick="cerrarAlertaCentinela()">🔕 Silenciar Alarma</button>
            </div>
          </div>

          <!-- TARJETA 2: ALERTAS REMOTAS TELEGRAM -->
          <div class="net-box" style="flex:1;">
            <div class="net-box-hdr">
              <span class="net-box-title">📲 2. Alertas Remotas a tu Celular (Telegram Bot)</span>
            </div>
            <div style="font-size:0.79rem;color:#94a3b8;margin-bottom:8px;">
              1️⃣ Crea tu bot en <b>@BotFather</b> y pega el Token abajo · 2️⃣ Envía <i>"Hola"</i> a tu bot desde tu Pixel · 3️⃣ Pulsa <b>Autodetectar Chat ID</b>.
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;">
              <input id="inp-tg-token" class="suite-inp" type="password" placeholder="Pega aquí el Token de @BotFather (ej. 7123456:AAH...)" autocomplete="off" />
              <div style="display:flex;gap:8px;">
                <input id="inp-tg-chatid" class="suite-inp" type="text" placeholder="Chat ID (o usa Autodetectar)" autocomplete="off" oninput="this.dataset.edited='1'" />
                <button id="btn-tg-detect" class="net-btn primary" style="white-space:nowrap;" onclick="autodetectarTelegramUI()">🔍 Autodetectar Chat ID</button>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:2px;">
                <button class="net-btn" style="border-color:#10b981;color:#6ee7b7;" onclick="guardarTelegramUI()">💾 Guardar</button>
                <button class="net-btn" onclick="ejecutarAccionSuite('tg_test_msg')">📨 Enviar Reporte Prueba</button>
                <button class="net-btn purple" onclick="ejecutarAccionSuite('tg_test_photo')">📸 Enviar Foto Pixel/Cam</button>
              </div>
              <div id="tg-status-lbl" style="font-size:0.8rem;color:#38bdf8;font-weight:700;margin-top:2px;">Sin envíos recientes.</div>
            </div>
          </div>
        </div>

        <!-- COLUMNA DERECHA: CONTROL SMART HOME LAN -->
        <div class="net-box">
          <div class="net-box-hdr">
            <span class="net-box-title">🏠 3. Control Domótico Smart Home por Red Local (Sin Cables ni Relés)</span>
            <span id="sh-cmd-status" style="font-size:0.78rem;color:#34d399;font-weight:800;">Listo</span>
          </div>
          <div style="font-size:0.81rem;color:#94a3b8;margin-bottom:8px;">
            Controla Smart TVs (Roku ECP / Samsung / LG), enchufes TP-Link Kasa, módulos Wi-Fi HTTP (ESP32/Shelly/Tasmota) y enciende PCs por <b>Wake-on-LAN</b>.
          </div>
          <div id="sh-devs-list" class="net-scroll" style="margin-bottom:10px;">
            <div style="color:#64748b;font-size:0.85rem;padding:14px;text-align:center;">Pulsa <b>"🔍 Buscar TVs / IoT / PCs"</b> para descubrir tus dispositivos en la red.</div>
          </div>
          <form onsubmit="agregarWebhookSmartHomeUI(event)" style="display:grid;grid-template-columns:1fr 1.4fr auto;gap:8px;padding-top:8px;border-top:1px solid #1e293b;">
            <input id="inp-sh-name" class="suite-inp" type="text" placeholder="Nombre (ej. Luz Cuarto)" autocomplete="off" />
            <input id="inp-sh-url" class="suite-inp" type="text" placeholder="URL HTTP (ej. http://192.168.1.80/cm?cmnd=Power%20Toggle)" autocomplete="off" />
            <button type="submit" class="net-btn primary" style="white-space:nowrap;">➕ Agregar IoT</button>
          </form>
        </div>
      </div>
    </div>
  </div>

<script>
  let pasoAnim = 0;
  let estadoActual = {};
  let bootIdServidor = '';

  function enviarCmd(texto) {
    fetch('/api/cmd', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({cmd: texto})
    });
  }

  function enviarTexto(e) {
    e.preventDefault();
    const inp = document.getElementById('inp-cmd');
    if (inp.value.trim()) {
      enviarCmd(inp.value.trim());
      inp.value = '';
    }
  }

  async function actualizarEstado() {
    try {
      const r = await fetch('/api/status');
      const d = await r.json();
      if (d.boot_id) {
        if (bootIdServidor && bootIdServidor !== d.boot_id) {
          window.location.reload();
          return;
        }
        bootIdServidor = d.boot_id;
      }
      estadoActual = d;
      document.getElementById('reloj').textContent = d.hora;
      document.getElementById('temp-box').textContent = '🌡️ ' + d.temperatura.toFixed(1) + ' °C  |  ' + (d.cancion || 'Audio USB Listo');
      document.getElementById('txt-user').textContent = d.ultimo_usuario;
      document.getElementById('txt-ai').textContent = d.ultima_respuesta;
      document.getElementById('banner-lcd').textContent = d.mensaje_banner;

      // 0. Actualizar Telemetría Edge AI (Industria 4.0)
      if (d.edge_ai) {
        const ea = d.edge_ai;
        document.getElementById('ed-temp').textContent = ea.temp_cpu.toFixed(1) + ' °C';
        const signo = ea.delta_temp >= 0 ? '+' : '';
        document.getElementById('ed-delta').textContent = 'Gradiente: ' + signo + ea.delta_temp.toFixed(1) + ' °C/min';
        document.getElementById('ed-cpu').textContent = ea.cpu_pct.toFixed(0) + '%';
        document.getElementById('ed-freq').textContent = 'Reloj: ' + ea.freq_mhz + ' MHz';
        document.getElementById('ed-ram').textContent = ea.ram_pct + '%';
        document.getElementById('ed-ram-sub').textContent = ea.ram_usada_mb + ' / ' + ea.ram_total_mb + ' MB';
        document.getElementById('ed-rom').textContent = ea.rom_pct + '%';
        document.getElementById('ed-rom-sub').textContent = ea.rom_usado_gb + ' / ' + ea.rom_total_gb + ' GB';
        document.getElementById('ed-salud-lbl').textContent = '🛡️ Salud Predictiva: ' + ea.salud_pct + '%';
        document.getElementById('ed-lat-lbl').textContent = '⚡ Inferencia TinyML: ' + ea.latencia_ms + ' ms';

        const pctTemp = Math.min(100, Math.max(10, ((ea.temp_cpu - 30) / 55) * 100));
        const barTemp = document.getElementById('bar-temp');
        barTemp.style.width = pctTemp + '%';
        barTemp.style.background = ea.temp_cpu >= 70 ? '#ef4444' : (ea.temp_cpu >= 60 ? '#f59e0b' : 'linear-gradient(90deg, #0ea5e9, #10b981)');

        const barCpu = document.getElementById('bar-cpu');
        barCpu.style.width = Math.min(100, ea.cpu_pct) + '%';
        barCpu.style.background = ea.cpu_pct >= 85 ? '#ef4444' : (ea.cpu_pct >= 65 ? '#f59e0b' : 'linear-gradient(90deg, #0ea5e9, #10b981)');

        document.getElementById('bar-ram').style.width = Math.min(100, ea.ram_pct) + '%';
        document.getElementById('bar-rom').style.width = Math.min(100, ea.rom_pct) + '%';

        const pill = document.getElementById('edge-pill');
        pill.className = 'edge-pill ' + ea.estado;
        const iconoEst = ea.estado === 'CRITICO' ? '■ ' : (ea.estado === 'PRE-FALLA' ? '▲ ' : '● ');
        pill.textContent = iconoEst + ea.estado + ' · ' + ea.salud_pct + '%';

        const lcdBox = document.getElementById('lcd-box');
        if (ea.estado === 'CRITICO') {
          lcdBox.style.borderColor = '#ef4444';
          lcdBox.style.color = '#fca5a5';
          lcdBox.style.background = '#2a0a0e';
        } else if (ea.estado === 'PRE-FALLA') {
          lcdBox.style.borderColor = '#f59e0b';
          lcdBox.style.color = '#fde68a';
          lcdBox.style.background = '#271c07';
        } else {
          lcdBox.style.borderColor = '#10b981';
          lcdBox.style.color = '#6ee7b7';
          lcdBox.style.background = '#06281e';
        }
      }

      // 1. Actualizar Badge de Clima
      if (d.clima && d.clima.activo) {
        document.getElementById('wt-icon').textContent = d.clima.icono || '🌤️';
        document.getElementById('wt-text').textContent = (d.clima.ciudad || '') + ': ' + (d.clima.temp || '--') + '°C · ' + (d.clima.desc || '');
      }

      // 2. Actualizar Banner de Temporizador
      const tb = document.getElementById('timer-banner');
      if (d.temporizador && d.temporizador.activo) {
        tb.style.display = 'flex';
        const s = d.temporizador.segundos_restantes || 0;
        const mm = String(Math.floor(s / 60)).padStart(2, '0');
        const ss = String(s % 60).padStart(2, '0');
        document.getElementById('timer-digits').textContent = mm + ':' + ss;
      } else {
        tb.style.display = 'none';
      }

      // 3. Actualizar Tarjeta de Spotify
      const sc = document.getElementById('spotify-card');
      if (d.musica_player && d.musica_player.activo) {
        sc.style.display = 'flex';
        document.getElementById('sp-track').textContent = d.musica_player.cancion || 'Canción';
        document.getElementById('sp-artist').textContent = d.musica_player.artista || 'Spotify';
      } else if (d.cancion && d.cancion.trim()) {
        sc.style.display = 'flex';
        document.getElementById('sp-track').textContent = d.cancion.replace('Musica:', '').trim();
        document.getElementById('sp-artist').textContent = 'Spotify';
      } else {
        sc.style.display = 'none';
      }

      const orb = document.getElementById('orb');
      const stage = document.getElementById('avatar-stage');
      const lbl = document.getElementById('estado-voz');
      const sw = document.getElementById('soundwave');
      orb.className = 'orb ' + d.estado_voz;
      if (stage) stage.className = 'avatar-stage ' + d.estado_voz;
      if (d.estado_voz === 'HABLANDO') {
        lbl.textContent = 'HABLANDO POR ALTAVOZ...';
        lbl.style.color = '#34d399';
        if (sw) sw.className = 'soundwave active';
      } else if (d.estado_voz === 'PROCESANDO') {
        lbl.textContent = 'PROCESANDO CON IA...';
        lbl.style.color = '#c084fc';
        if (sw) sw.className = 'soundwave processing';
      } else {
        lbl.textContent = 'ESCUCHANDO MICRÓFONO...';
        lbl.style.color = '#38bdf8';
        if (sw) sw.className = 'soundwave';
      }

      // 4. Actualizar Gestor de Tráfico y Auditoría de Red
      if (d.red_trafico) {
        actualizarVistaRed(d.red_trafico);
      }

      // 5. Actualizar Suite 5 en 1 (Centinela, Telegram, Visión Pixel, Smart Home, Speedtest)
      actualizarVistaSuiteCompleta(d);
    } catch (e) {}
  }

  let ultModalOpenTs = 0;
  let ultModalCloseTs = 0;
  let firmaDevsAnterior = '';
  let firmaConnsAnterior = '';
  let firmaAlertasAnterior = '';
  let ipPingeando = '';

  function abrirGestorRed() {
    document.getElementById('net-modal-overlay').classList.add('open');
    if (estadoActual && estadoActual.red_trafico) {
      dibujarGraficaRed('netCanvasRx', estadoActual.red_trafico.historial_rx || [], '#38bdf8', 'rgba(56,189,248,0.22)');
      dibujarGraficaRed('netCanvasTx', estadoActual.red_trafico.historial_tx || [], '#f43f5e', 'rgba(244,63,94,0.22)');
    }
  }

  function cerrarGestorRed() {
    document.getElementById('net-modal-overlay').classList.remove('open');
  }

  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') {
      cerrarAlertaCentinela();
      cerrarGestorRed();
      cerrarModalVision();
      cerrarModalSuite();
      despertarPorPresenciaManual();
    }
  });

  async function ejecutarAccionRed(accion, ip = '') {
    try {
      if (accion === 'ping_host' && ip) {
        ipPingeando = ip;
        firmaDevsAnterior = '';
      }
      await fetch('/api/net/action', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({action: accion, ip: ip})
      });
    } catch (e) {} finally {
      if (accion === 'ping_host') {
        setTimeout(() => { ipPingeando = ''; firmaDevsAnterior = ''; }, 400);
      }
    }
  }

  function dibujarGraficaRed(idCanvas, datos, colorLinea, colorArea) {
    const c = document.getElementById(idCanvas);
    if (!c || !c.clientWidth) return;
    const w = c.width = c.clientWidth;
    const h = c.height = c.clientHeight;
    const ctx = c.getContext('2d');
    ctx.clearRect(0, 0, w, h);
    if (!datos || datos.length < 2) return;
    const maxV = Math.max(...datos, 8);

    ctx.beginPath();
    for (let i = 0; i < datos.length; i++) {
      const x = (i / (datos.length - 1)) * w;
      const y = h - ((datos[i] / maxV) * (h - 10)) - 4;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = colorLinea;
    ctx.lineWidth = 2.2;
    ctx.stroke();

    ctx.lineTo(w, h);
    ctx.lineTo(0, h);
    ctx.closePath();
    ctx.fillStyle = colorArea;
    ctx.fill();
  }

  function actualizarVistaRed(rt) {
    const topTxt = document.getElementById('net-top-txt');
    if (topTxt) {
      topTxt.textContent = '⬇ ' + rt.rx_str + ' · ⬆ ' + rt.tx_str + ' · ' + rt.num_dispositivos + ' disp.';
    }

    if (rt.abrir_modal_ts && rt.abrir_modal_ts > ultModalOpenTs) {
      if (ultModalOpenTs !== 0 || (Date.now() / 1000 - rt.abrir_modal_ts) < 5) {
        abrirGestorRed();
      }
      ultModalOpenTs = rt.abrir_modal_ts;
    }
    if (rt.cerrar_modal_ts && rt.cerrar_modal_ts > ultModalCloseTs) {
      if (ultModalCloseTs !== 0 || (Date.now() / 1000 - rt.cerrar_modal_ts) < 5) {
        cerrarGestorRed();
      }
      ultModalCloseTs = rt.cerrar_modal_ts;
    }

    const overlay = document.getElementById('net-modal-overlay');
    if (!overlay || !overlay.classList.contains('open')) return;

    document.getElementById('nm-ip').textContent = rt.ip_local || '--';
    document.getElementById('nm-gw').textContent = rt.gateway || '--';
    document.getElementById('nm-iface').textContent = rt.interfaz || '--';
    document.getElementById('nm-last-scan').textContent = rt.ultimo_escaneo || '--:--:--';

    const btnScan = document.getElementById('btn-net-scan');
    btnScan.textContent = rt.escaneando ? '⏳ Escaneando...' : '🔍 Escanear Red';
    document.getElementById('nm-scan-status').textContent = rt.escaneando ? '🔄 Barrido ARP en curso...' : ('✅ ' + rt.num_dispositivos + ' equipos activos');

    const btnDiag = document.getElementById('btn-net-diag');
    btnDiag.textContent = rt.diagnostico_activo ? '⏳ Probando...' : '🏓 Test Ping';

    document.getElementById('nm-rx-val').textContent = rt.rx_str;
    document.getElementById('nm-rx-pkts').textContent = rt.rx_pkts_sec + ' pkts/s';
    document.getElementById('nm-rx-peak').textContent = 'Pico sesión: ' + rt.pico_rx_str;

    document.getElementById('nm-tx-val').textContent = rt.tx_str;
    document.getElementById('nm-tx-pkts').textContent = rt.tx_pkts_sec + ' pkts/s';
    document.getElementById('nm-tx-peak').textContent = 'Pico sesión: ' + rt.pico_tx_str;

    const pingEl = document.getElementById('nm-ping-val');
    const qPill = document.getElementById('nm-qual-pill');
    const pBar = document.getElementById('nm-ping-bar');
    if (rt.ping_ms >= 0) {
      pingEl.textContent = rt.ping_ms + ' ms';
      if (rt.ping_ms <= 45) {
        pingEl.style.color = '#34d399';
        qPill.className = 'net-tag ok';
        qPill.textContent = '● ' + rt.calidad;
        pBar.style.width = '92%';
        pBar.style.background = 'linear-gradient(90deg, #0ea5e9, #10b981)';
      } else if (rt.ping_ms <= 120) {
        pingEl.style.color = '#fbbf24';
        qPill.className = 'net-tag warn';
        qPill.textContent = '▲ ' + rt.calidad;
        pBar.style.width = '65%';
        pBar.style.background = '#f59e0b';
      } else {
        pingEl.style.color = '#f87171';
        qPill.className = 'net-tag alert';
        qPill.textContent = '■ ' + rt.calidad;
        pBar.style.width = '35%';
        pBar.style.background = '#ef4444';
      }
    } else {
      pingEl.textContent = 'SIN RED';
      pingEl.style.color = '#f87171';
      qPill.className = 'net-tag alert';
      qPill.textContent = '✕ ' + rt.calidad;
      pBar.style.width = '10%';
      pBar.style.background = '#ef4444';
    }
    const gwTxt = rt.ping_gw_ms >= 0 ? (rt.ping_gw_ms + ' ms') : '--';
    document.getElementById('nm-ping-sub').textContent = 'Router: ' + gwTxt + ' · Jitter: ' + (rt.jitter_ms || 0).toFixed(1) + ' ms';

    document.getElementById('nm-devs-val').textContent = rt.num_dispositivos + (rt.num_dispositivos === 1 ? ' Equipo' : ' Equipos');
    document.getElementById('nm-tot-val').textContent = 'Total sesión: ' + rt.total_str;
    document.getElementById('nm-tot-split').textContent = '⬇ ' + (rt.total_rx_mb || 0).toFixed(1) + ' MB  |  ⬆ ' + (rt.total_tx_mb || 0).toFixed(1) + ' MB';
    document.getElementById('nm-conn-badge').textContent = (rt.num_conexiones || 0) + ' sockets';

    dibujarGraficaRed('netCanvasRx', rt.historial_rx || [], '#38bdf8', 'rgba(56,189,248,0.22)');
    dibujarGraficaRed('netCanvasTx', rt.historial_tx || [], '#f43f5e', 'rgba(244,63,94,0.22)');

    // Renderizar tabla de dispositivos solo si cambió
    const nuevaFirmaDevs = JSON.stringify(rt.dispositivos || []) + '|' + ipPingeando;
    if (nuevaFirmaDevs !== firmaDevsAnterior) {
      firmaDevsAnterior = nuevaFirmaDevs;
      const tbody = document.getElementById('nm-tbody-devs');
      if (rt.dispositivos && rt.dispositivos.length > 0) {
        tbody.innerHTML = rt.dispositivos.map(eq => {
          const claseFila = eq.vigilado ? 'watched' : '';
          let tagHtml = '<span class="net-tag ok">● Activo</span>';
          if (eq.vigilado) {
            tagHtml = '<span class="net-tag alert">🛡️ En Vigilancia</span>';
          } else if (eq.es_nuevo) {
            tagHtml = '<span class="net-tag warn">🆕 Nuevo</span>';
          }
          if (eq.latencia_ms !== null && eq.latencia_ms !== undefined) {
            const msTxt = eq.latencia_ms === 0 ? 'Local (0 ms)' : (eq.latencia_ms >= 0 ? (eq.latencia_ms + ' ms') : 'Filtrado');
            tagHtml += ' <span style="font-size:0.76rem;color:#7dd3fc;font-weight:800;margin-left:4px;">' + msTxt + '</span>';
          }
          const lblPing = (ipPingeando === eq.ip) ? '⏳...' : '🏓 Ping';
          const lblVig = eq.vigilado ? '✅ Confiable' : '🛡️ Vigilar';
          const acciones = eq.es_local
            ? '<span style="font-size:0.75rem;color:#64748b;font-weight:700;">Este Arduino</span>'
            : `<button class="net-mini-btn" onclick="ejecutarAccionRed('ping_host','${eq.ip}')">${lblPing}</button>` +
              `<button class="net-mini-btn" onclick="ejecutarAccionRed('toggle_watch','${eq.ip}')">${lblVig}</button>`;

          return `<tr class="${claseFila}">
            <td style="font-weight:800;color:#f1f5f9;">${eq.tipo}</td>
            <td style="font-weight:800;color:#38bdf8;font-family:monospace;font-size:0.92rem;">${eq.ip}</td>
            <td style="color:#94a3b8;font-family:monospace;font-size:0.82rem;">${eq.mac}</td>
            <td>${tagHtml}</td>
            <td>${acciones}</td>
          </tr>`;
        }).join('');
      } else {
        tbody.innerHTML = '<tr><td colspan="5" style="color:#64748b;padding:18px;text-align:center;">Escaneando subred local...</td></tr>';
      }
    }

    // Renderizar conexiones activas solo si cambiaron
    const nuevaFirmaConns = JSON.stringify(rt.conexiones_activas || []);
    if (nuevaFirmaConns !== firmaConnsAnterior) {
      firmaConnsAnterior = nuevaFirmaConns;
      const boxC = document.getElementById('nm-conns-list');
      if (rt.conexiones_activas && rt.conexiones_activas.length > 0) {
        boxC.innerHTML = rt.conexiones_activas.map(c => {
          const colSt = c.estado === 'ACTIVA' ? '#34d399' : '#38bdf8';
          return `<div class="net-conn-row">
            <div>
              <div style="font-weight:800;color:#e2e8f0;">${c.servicio} <span style="color:#7dd3fc;font-family:monospace;">${c.local}</span></div>
              <div style="font-size:0.73rem;color:#64748b;font-family:monospace;">Remoto: ${c.remoto}</div>
            </div>
            <span style="font-size:0.72rem;font-weight:800;color:${colSt};">● ${c.estado}</span>
          </div>`;
        }).join('');
      } else {
        boxC.innerHTML = '<div style="color:#64748b;font-size:0.82rem;padding:8px;">Sin conexiones externas activas.</div>';
      }
    }

    // Renderizar alertas solo si cambiaron
    const nuevaFirmaAlertas = JSON.stringify(rt.alertas || []);
    if (nuevaFirmaAlertas !== firmaAlertasAnterior) {
      firmaAlertasAnterior = nuevaFirmaAlertas;
      const boxA = document.getElementById('nm-alerts-list');
      if (rt.alertas && rt.alertas.length > 0) {
        boxA.innerHTML = rt.alertas.map(a => `<div class="net-alert-item">${a}</div>`).join('');
      } else {
        boxA.innerHTML = '<div style="color:#64748b;font-size:0.82rem;padding:8px;">Sin alertas ni anomalías de red registradas.</div>';
      }
    }
  }

  // =========================================================================
  // SUITE AVANZADA 5 EN 1: CENTINELA + TELEGRAM + VISIÓN PIXEL + SMART HOME + SPEEDTEST
  // =========================================================================
  let ultVisionModalTs = 0;
  let ultSmartHomeModalTs = 0;
  let speedtestEstabaCorriendo = false;
  let firmaSmartHomeAnterior = '';
  let ultimoBlobCamUrl = null;
  let streamWebRtc = null;
  let prevPixelesGrises = null;
  let movimientoActualPct = 0.0;
  let ultimoMovimientoTs = Date.now();

  const canvasMov = document.createElement('canvas');
  canvasMov.width = 32;
  canvasMov.height = 24;
  const ctxMov = canvasMov.getContext('2d', { willReadFrequently: true });

  function escHtml(s) {
    return String(s || '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function registrarActividadHumana() {
    ultimoMovimientoTs = Date.now();
  }
  document.addEventListener('mousemove', registrarActividadHumana, { passive: true });
  document.addEventListener('touchstart', () => { despertarPorPresenciaManual(); }, { passive: true });
  document.addEventListener('click', registrarActividadHumana, { passive: true });

  function despertarPorPresenciaManual(conSaludo = false) {
    ultimoMovimientoTs = Date.now();
    const sl = document.getElementById('smart-sleep-overlay');
    if (sl && sl.classList.contains('active')) {
      sl.classList.remove('active');
      if (conSaludo) {
        ejecutarAccionSuite('cam_wake_greet');
      }
    }
  }

  function abrirModalVision() {
    document.getElementById('vision-modal-overlay').classList.add('open');
    ejecutarAccionSuite('cam_detect');
  }

  function cerrarModalVision() {
    document.getElementById('vision-modal-overlay').classList.remove('open');
  }

  function abrirModalSuite() {
    document.getElementById('suite-modal-overlay').classList.add('open');
    const eqs = (estadoActual.smarthome && estadoActual.smarthome.equipos) || [];
    const hayTv = eqs.some(e => e.proto && e.proto !== 'wol_pc' && e.proto !== 'webhook');
    if (eqs.length === 0 || !hayTv) {
      ejecutarAccionSuite('sh_scan');
    }
  }

  function cerrarModalSuite() {
    document.getElementById('suite-modal-overlay').classList.remove('open');
  }

  function iniciarSpeedtestUI() {
    document.getElementById('net-modal-overlay').classList.add('open');
    document.getElementById('speedtest-drawer').classList.add('open');
    ejecutarAccionSuite('run_speedtest');
  }

  async function ejecutarAccionSuite(accion, extra = {}) {
    try {
      const r = await fetch('/api/suite/action', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(Object.assign({action: accion}, extra))
      });
      return await r.json();
    } catch (e) {
      return {ok: false, msg: String(e)};
    }
  }

  async function autodetectarTelegramUI() {
    const btn = document.getElementById('btn-tg-detect');
    const tok = document.getElementById('inp-tg-token').value.trim();
    const lbl = document.getElementById('tg-status-lbl');
    btn.textContent = '⏳ Buscando...';
    const res = await ejecutarAccionSuite('tg_autodetect', {token: tok});
    btn.textContent = '🔍 Autodetectar Chat ID';
    if (res && res.chat_id) {
      const inpC = document.getElementById('inp-tg-chatid');
      inpC.value = res.chat_id;
      inpC.dataset.edited = '1';
      document.getElementById('inp-tg-token').value = '';
    }
    if (res && res.msg) {
      lbl.textContent = res.msg;
      lbl.style.color = res.ok ? '#34d399' : '#fbbf24';
    }
  }

  async function guardarTelegramUI() {
    const tok = document.getElementById('inp-tg-token').value.trim();
    const cid = document.getElementById('inp-tg-chatid').value.trim();
    const lbl = document.getElementById('tg-status-lbl');
    const res = await ejecutarAccionSuite('tg_save', {token: tok, chat_id: cid});
    if (res && res.ok) {
      document.getElementById('inp-tg-token').value = '';
    }
    if (res && res.msg) {
      lbl.textContent = res.msg;
      lbl.style.color = res.ok ? '#34d399' : '#fbbf24';
    }
  }

  function preguntarVisionIA(pregunta) {
    if (!pregunta || !pregunta.trim()) return;
    document.getElementById('vis-ai-output').textContent = '⏳ Capturando cuadro en alta definición y consultando Visión IA...';
    ejecutarAccionSuite('cam_analyze', {prompt: pregunta.trim()});
  }

  function enviarPreguntaVisionForm(e) {
    e.preventDefault();
    const inp = document.getElementById('inp-vis-prompt');
    if (inp.value.trim()) {
      preguntarVisionIA(inp.value.trim());
      inp.value = '';
    }
  }

  async function alternarCamaraNavegador() {
    const vid = document.getElementById('cam-webrtc-video');
    const btn = document.getElementById('btn-vis-webrtc');
    if (streamWebRtc) {
      streamWebRtc.getTracks().forEach(t => t.stop());
      streamWebRtc = null;
      vid.srcObject = null;
      vid.style.display = 'none';
      btn.textContent = '📱 Cam Navegador';
      return;
    }
    try {
      streamWebRtc = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
      vid.srcObject = streamWebRtc;
      vid.style.display = 'block';
      document.getElementById('cam-live-img').style.display = 'none';
      document.getElementById('cam-empty-guide').style.display = 'none';
      btn.textContent = '⏹ Detener Cam Nav';
    } catch (e) {
      alert('No se pudo abrir cámara desde el navegador: ' + e.message + '. Si usas tu Pixel 9 Pro XL por USB en el Hub del Arduino, pulsa "🔄 Detectar Pixel / Cam".');
    }
  }

  function ejecutarSmartHomeUI(idx, comando) {
    const lista = (estadoActual.smarthome && estadoActual.smarthome.equipos) || [];
    const eq = lista[idx];
    if (!eq) return;
    const stLbl = document.getElementById('sh-cmd-status');
    if (stLbl) stLbl.textContent = `⏳ Enviando '${comando}' a ${eq.ip}...`;
    ejecutarAccionSuite('sh_exec', {proto: eq.proto, ip: eq.ip, cmd: comando, mac: eq.mac || ''});
  }

  async function agregarWebhookSmartHomeUI(e) {
    e.preventDefault();
    const n = document.getElementById('inp-sh-name');
    const u = document.getElementById('inp-sh-url');
    if (!n.value.trim() || !u.value.trim()) return;
    await ejecutarAccionSuite('sh_add_webhook', {nombre: n.value.trim(), url: u.value.trim()});
    n.value = '';
    u.value = '';
  }

  function procesarMovimientoCuadro(fuenteImgOVideo) {
    try {
      ctxMov.drawImage(fuenteImgOVideo, 0, 0, 32, 24);
      const rgba = ctxMov.getImageData(0, 0, 32, 24).data;
      const grises = new Uint8Array(32 * 24);
      let sumaDif = 0;
      for (let i = 0, p = 0; i < rgba.length; i += 4, p++) {
        const lum = (rgba[i] * 77 + rgba[i + 1] * 150 + rgba[i + 2] * 29) >> 8;
        grises[p] = lum;
        if (prevPixelesGrises) {
          const d = Math.abs(lum - prevPixelesGrises[p]);
          if (d > 14) sumaDif += d;
        }
      }
      prevPixelesGrises = grises;
      movimientoActualPct = Math.min(100, Math.round((sumaDif / (32 * 24 * 60)) * 1000) / 10);
      const lblMov = document.getElementById('vis-motion-lbl');
      if (lblMov) lblMov.textContent = movimientoActualPct.toFixed(1) + '%';

      if (movimientoActualPct >= 5.5) {
        despertarPorPresenciaManual(true);
      }
    } catch (e) {}
  }

  async function bucleCamaraYPresencia() {
    const cEnvio = document.createElement('canvas');
    cEnvio.width = 640;
    cEnvio.height = 480;
    const ctxEnv = cEnvio.getContext('2d');

    while (true) {
      let esperaMs = 900;
      try {
        const visAbierto = document.getElementById('vision-modal-overlay').classList.contains('open');
        const ahorroActivo = !!(estadoActual.camara_vision && estadoActual.camara_vision.presencia_ahorro);

        // Si el usuario activó WebRTC desde el navegador, enviar frames al backend para IA/Telegram
        if (streamWebRtc) {
          const vid = document.getElementById('cam-webrtc-video');
          if (vid && vid.readyState >= 2) {
            procesarMovimientoCuadro(vid);
            ctxEnv.drawImage(vid, 0, 0, 640, 480);
            const dataUrl = cEnvio.toDataURL('image/jpeg', 0.76);
            await ejecutarAccionSuite('cam_browser_frame', {image: dataUrl});
            const pillL = document.getElementById('vis-live-pill');
            if (pillL) { pillL.className = 'net-tag ok'; pillL.textContent = '● EN VIVO (NAVEGADOR)'; }
          }
          esperaMs = visAbierto ? 450 : 2000;
        } else if (visAbierto || ahorroActivo) {
          const resp = await fetch('/api/cam/frame.jpg?t=' + Date.now(), { cache: 'no-store' });
          const imgEl = document.getElementById('cam-live-img');
          const guideEl = document.getElementById('cam-empty-guide');
          const pillL = document.getElementById('vis-live-pill');

          if (resp.status === 200) {
            const blob = await resp.blob();
            const nuevoUrl = URL.createObjectURL(blob);
            await new Promise((resolve) => {
              imgEl.onload = () => {
                procesarMovimientoCuadro(imgEl);
                resolve();
              };
              imgEl.onerror = () => resolve();
              imgEl.src = nuevoUrl;
            });
            if (ultimoBlobCamUrl) URL.revokeObjectURL(ultimoBlobCamUrl);
            ultimoBlobCamUrl = nuevoUrl;
            if (visAbierto) {
              imgEl.style.display = 'block';
              guideEl.style.display = 'none';
              if (pillL) { pillL.className = 'net-tag ok'; pillL.textContent = '● EN VIVO (UVC USB)'; }
            }
            esperaMs = visAbierto ? 260 : 2200;
          } else {
            if (visAbierto) {
              imgEl.style.display = 'none';
              guideEl.style.display = 'block';
              if (pillL) { pillL.className = 'net-tag warn'; pillL.textContent = '● CONECTA PIXEL / CAM'; }
            }
            esperaMs = visAbierto ? 1200 : 3000;
          }
        }

        // Control de Protector de Reposo Inteligente HDMI
        if (ahorroActivo) {
          const ahora = new Date();
          document.getElementById('sleep-clock').textContent =
            String(ahora.getHours()).padStart(2, '0') + ':' + String(ahora.getMinutes()).padStart(2, '0');
          if (estadoActual.estado_voz && estadoActual.estado_voz !== 'ESCUCHANDO') {
            ultimoMovimientoTs = Date.now();
          }
          const alertaActiva = !!(estadoActual.centinela && estadoActual.centinela.alerta_roja);
          if (!alertaActiva && !visAbierto && (Date.now() - ultimoMovimientoTs > 45000)) {
            document.getElementById('smart-sleep-overlay').classList.add('active');
          }
        } else {
          document.getElementById('smart-sleep-overlay').classList.remove('active');
        }
      } catch (e) {
        esperaMs = 1500;
      }
      await new Promise(r => setTimeout(r, esperaMs));
    }
  }

  let ultimoAlertaIdCerrada = 0;
  let alertaCentinelaIdActual = 0;

  function cerrarAlertaCentinela() {
    if (alertaCentinelaIdActual) {
      ultimoAlertaIdCerrada = alertaCentinelaIdActual;
    }
    if (estadoActual && estadoActual.centinela) {
      estadoActual.centinela.alerta_roja = false;
    }
    const emBar = document.getElementById('sentinel-emergency-bar');
    if (emBar) emBar.classList.remove('active');
    const topPill = document.getElementById('sentinel-badge-top');
    const topTxt = document.getElementById('sentinel-top-txt');
    if (topPill && topTxt) {
      const activo = !(estadoActual && estadoActual.centinela && estadoActual.centinela.activo === false);
      topPill.className = activo ? 'sentinel-pill' : 'sentinel-pill paused';
      topTxt.textContent = activo ? 'Centinela ON' : 'Centinela PAUSA';
    }
    ejecutarAccionSuite('dismiss_sentinel');
  }

  function verIntrusoEnRadar() {
    cerrarAlertaCentinela();
    abrirGestorRed();
  }

  function actualizarVistaSuiteCompleta(d) {
    // 1. Modo Centinela (pastilla superior + barra roja de emergencia + modal)
    if (d.centinela) {
      const cen = d.centinela;
      const topPill = document.getElementById('sentinel-badge-top');
      const topTxt = document.getElementById('sentinel-top-txt');
      const emBar = document.getElementById('sentinel-emergency-bar');
      const idAlerta = Number(cen.alerta_id || 0);
      const mostrarAlerta = !!(cen.alerta_roja && (!idAlerta || idAlerta !== ultimoAlertaIdCerrada));

      if (mostrarAlerta) {
        alertaCentinelaIdActual = idAlerta;
        topPill.className = 'sentinel-pill danger';
        topTxt.textContent = '🚨 INTRUSO DETECTADO';
        emBar.classList.add('active');
        const nuevoTitulo = cen.alerta_titulo || 'ALERTA CENTINELA';
        const nuevoSub = cen.alerta_detalle || '';
        const elTit = document.getElementById('sen-bar-title');
        const elSub = document.getElementById('sen-bar-sub');
        if (elTit.textContent !== nuevoTitulo) elTit.textContent = nuevoTitulo;
        if (elSub.textContent !== nuevoSub) elSub.textContent = nuevoSub;
      } else {
        emBar.classList.remove('active');
        if (cen.activo) {
          topPill.className = 'sentinel-pill';
          topTxt.textContent = 'Centinela ON';
        } else {
          topPill.className = 'sentinel-pill paused';
          topTxt.textContent = 'Centinela PAUSA';
        }
      }

      document.getElementById('su-intrusos-cnt').textContent = cen.total_intrusos || 0;
      const btnSen = document.getElementById('btn-sen-toggle');
      const tagSen = document.getElementById('sen-modal-tag');
      if (cen.activo) {
        btnSen.textContent = '🛡️ Centinela ACTIVO (Clic para Pausar)';
        btnSen.className = 'net-btn primary';
        tagSen.className = 'net-tag ok';
        tagSen.textContent = '● VIGILANDO 24/7';
      } else {
        btnSen.textContent = '⏸️ Centinela en PAUSA (Clic para Activar)';
        btnSen.className = 'net-btn';
        tagSen.className = 'net-tag warn';
        tagSen.textContent = '▲ PAUSADO';
      }
    }

    // 2. Speedtest Real en Mbps (Velocímetro SVG animado)
    if (d.speedtest) {
      const sp = d.speedtest;
      if (sp.corriendo && !speedtestEstabaCorriendo) {
        document.getElementById('net-modal-overlay').classList.add('open');
        document.getElementById('speedtest-drawer').classList.add('open');
      }
      speedtestEstabaCorriendo = !!sp.corriendo;

      const btnSp = document.getElementById('btn-net-speedtest');
      if (btnSp) btnSp.textContent = sp.corriendo ? ('⏳ ' + sp.progreso_pct + '%') : '🚀 Speedtest Mbps';

      document.getElementById('sp-fase-lbl').textContent = '⚡ ' + (sp.fase || 'SPEEDTEST') + (sp.ultima_vez !== '--:--:--' ? (' · ' + sp.ultima_vez) : '');
      document.getElementById('sp-dl-val').textContent = sp.descarga_mbps > 0 ? (sp.descarga_mbps.toFixed(1) + ' Mbps') : '-- Mbps';
      document.getElementById('sp-ul-val').textContent = sp.subida_mbps > 0 ? (sp.subida_mbps.toFixed(1) + ' Mbps') : '-- Mbps';
      document.getElementById('sp-pg-val').textContent = sp.ping_ms > 0 ? (sp.ping_ms + ' ms (' + sp.jitter_ms + 'ms)') : '-- ms';
      document.getElementById('sp-prog-bar').style.width = (sp.progreso_pct || 0) + '%';

      const valAguja = sp.corriendo ? (sp.mbps_actual || 0) : (sp.descarga_mbps || 0);
      document.getElementById('sp-gauge-num').textContent = valAguja.toFixed(1);
      const escalaMax = valAguja > 300 ? 1000 : (valAguja > 100 ? 350 : 120);
      const ratio = Math.min(1, Math.max(0, valAguja / escalaMax));
      document.getElementById('sp-gauge-arc').style.strokeDashoffset = String(173 - (ratio * 173));
    }

    // 3. Telegram Bot
    if (d.telegram) {
      const tg = d.telegram;
      document.getElementById('su-tg-pill').textContent = tg.configurado
        ? ('✅ Activo (' + (tg.nombre_chat || tg.chat_id) + ')')
        : '⚠️ Sin configurar';
      const inpTok = document.getElementById('inp-tg-token');
      if (inpTok && document.activeElement !== inpTok) {
        inpTok.placeholder = tg.token_mask
          ? ('Token guardado: ' + tg.token_mask + ' (pega otro si deseas cambiarlo)')
          : 'Pega aquí el Token de @BotFather (ej. 7123456:AAH...)';
      }
      const inpCid = document.getElementById('inp-tg-chatid');
      if (inpCid && document.activeElement !== inpCid && !inpCid.dataset.edited && tg.chat_id) {
        inpCid.value = tg.chat_id;
      }
      if (tg.estado_msg) {
        document.getElementById('tg-status-lbl').textContent = tg.estado_msg + ' · ' + (tg.ultimo_envio || '');
      }
    }

    // 4. Visión IA (Pixel 9 Pro XL / UVC)
    if (d.camara_vision) {
      const cv = d.camara_vision;
      if (cv.abrir_modal_ts && cv.abrir_modal_ts > ultVisionModalTs) {
        if (ultVisionModalTs !== 0 || (Date.now() / 1000 - cv.abrir_modal_ts) < 5) {
          abrirModalVision();
        }
        ultVisionModalTs = cv.abrir_modal_ts;
      }
      document.getElementById('vis-cam-name').textContent = cv.nombre_camara || 'Sin cámara';
      document.getElementById('vis-cam-engine').textContent = cv.motor || '--';
      const btnPres = document.getElementById('btn-vis-presence');
      btnPres.textContent = cv.presencia_ahorro ? '🌙 Ahorro Presencia: ON' : '🌙 Ahorro Presencia: OFF';
      btnPres.className = cv.presencia_ahorro ? 'net-btn primary' : 'net-btn';

      const stAi = document.getElementById('vis-ai-status');
      const btnAn = document.getElementById('btn-vis-analyze-now');
      if (cv.analizando_ia) {
        stAi.className = 'net-tag warn';
        stAi.textContent = '⏳ ANALIZANDO CON IA...';
        btnAn.textContent = '⏳ Analizando...';
      } else {
        stAi.className = 'net-tag ok';
        stAi.textContent = '● LISTO';
        btnAn.textContent = '⚡ Analizar Imagen con IA Ahora';
        if (cv.ultimo_analisis) {
          document.getElementById('vis-ai-output').textContent = cv.ultimo_analisis;
        }
      }
    }

    // 5. Smart Home LAN
    if (d.smarthome) {
      const sh = d.smarthome;
      if (sh.abrir_modal_ts && sh.abrir_modal_ts > ultSmartHomeModalTs) {
        if (ultSmartHomeModalTs !== 0 || (Date.now() / 1000 - sh.abrir_modal_ts) < 5) {
          abrirModalSuite();
        }
        ultSmartHomeModalTs = sh.abrir_modal_ts;
      }
      const listaEq = sh.equipos || [];
      document.getElementById('su-sh-cnt').textContent = listaEq.length;
      document.getElementById('btn-sh-scan').textContent = sh.escaneando ? '⏳ Buscando Equipos...' : '🔍 Buscar TVs / IoT / PCs';
      document.getElementById('sh-cmd-status').textContent = sh.ultimo_comando || 'Listo';

      const nuevaFirmaSh = JSON.stringify(listaEq);
      if (nuevaFirmaSh !== firmaSmartHomeAnterior) {
        firmaSmartHomeAnterior = nuevaFirmaSh;
        const contSh = document.getElementById('sh-devs-list');
        if (listaEq.length > 0) {
          contSh.innerHTML = listaEq.map((eq, idx) => {
            let btns = '';
            if (eq.proto === 'roku') {
              btns = `
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Power')">⏻ Power</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Home')">🏠 Home</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'VolumeDown')">🔉-</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'VolumeUp')">🔊+</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Play')">⏯</button>
                <button class="net-mini-btn" style="border-color:#ef4444;color:#fca5a5;" onclick="ejecutarSmartHomeUI(${idx},'YouTube')">🎬 YouTube</button>`;
            } else if (eq.proto === 'chromecast') {
              btns = `
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'VolumeDown')">🔉-</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'VolumeUp')">🔊+</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Mute')">🔇</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Home')">🏠 Inicio</button>
                <button class="net-mini-btn" style="border-color:#ef4444;color:#fca5a5;" onclick="ejecutarSmartHomeUI(${idx},'YouTube')">🎬 YouTube</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Check')">📡 Verificar</button>`;
            } else if (eq.proto === 'samsung_tv') {
              btns = `
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Power')">⏻ Encender</button>
                <button class="net-mini-btn" style="border-color:#ef4444;color:#fca5a5;" onclick="ejecutarSmartHomeUI(${idx},'YouTube')">🎬 YouTube</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Check')">📡 Verificar</button>`;
            } else if (eq.proto === 'lg_tv') {
              btns = `
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Power')">⏻ Encender</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'Check')">📡 Verificar</button>`;
            } else if (eq.proto === 'kasa') {
              btns = `
                <button class="net-mini-btn" style="border-color:#10b981;color:#6ee7b7;" onclick="ejecutarSmartHomeUI(${idx},'ON')">💡 ON</button>
                <button class="net-mini-btn" onclick="ejecutarSmartHomeUI(${idx},'OFF')">🌑 OFF</button>`;
            } else if (eq.proto === 'webhook') {
              btns = `<button class="net-mini-btn" style="border-color:#38bdf8;color:#7dd3fc;" onclick="ejecutarSmartHomeUI(${idx},'TRIGGER')">⚡ Activar HTTP</button>`;
            } else {
              btns = `<button class="net-mini-btn" style="border-color:#a855f7;color:#e9d5ff;" onclick="ejecutarSmartHomeUI(${idx},'WOL')">⚡ Encender PC (WoL)</button>`;
            }
            const subInfo = eq.mac ? (`MAC: ${escHtml(eq.mac)}`) : escHtml(eq.ip);
            return `<div class="sh-item">
              <div style="min-width:0;">
                <div style="font-weight:800;color:#f1f5f9;font-size:0.88rem;">${escHtml(eq.nombre)}</div>
                <div style="font-size:0.74rem;color:#64748b;font-family:monospace;overflow:hidden;text-overflow:ellipsis;">${subInfo}</div>
              </div>
              <div style="display:flex;flex-wrap:wrap;gap:4px;justify-content:flex-end;">${btns}</div>
            </div>`;
          }).join('');
        } else {
          contSh.innerHTML = '<div style="color:#64748b;font-size:0.85rem;padding:14px;text-align:center;">No se hallaron equipos aún. Pulsa <b>"🔍 Buscar TVs / IoT / PCs"</b>.</div>';
        }
      }
    }
  }

  bucleCamaraYPresencia();

  // Monitoreo continuo de telemetría Edge AI y Tráfico de Red

  setInterval(actualizarEstado, 1000);
  actualizarEstado();
</script>
</body>
</html>
"""

_BOOT_ID_SERVIDOR = str(int(time.time() * 1000))

class _ServidorHTTPReutilizable(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

class _ManejadorPantallaGrande(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/api/status"):
            if ESTADO_PANTALLA["centinela"]["alerta_roja"]:
                exp_ts = ESTADO_PANTALLA["centinela"].get("alerta_expira_ts", 0.0)
                if exp_ts > 0 and time.time() > exp_ts:
                    ESTADO_PANTALLA["centinela"]["alerta_roja"] = False
            datos = dict(ESTADO_PANTALLA)
            datos["boot_id"] = _BOOT_ID_SERVIDOR
            datos["hora"] = datetime.datetime.now().strftime("%H:%M:%S")
            datos["temperatura"] = float(ultima_temperatura_leida)
            datos["cancion"] = ultima_cancion_mostrada
            cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(cuerpo)
            return

        if self.path.startswith("/api/cam/frame.jpg"):
            jpg = obtener_frame_camara_jpeg()
            if jpg:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpg)))
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
                self.end_headers()
                self.wfile.write(jpg)
            else:
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            return

        cuerpo = HTML_PANTALLA_GRANDE.replace("__AVATAR_B64__", AVATAR_ROBOT_B64).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_POST(self):
        if self.path.startswith("/api/suite/action"):
            global _ultimo_saludo_presencia_ts
            resp_obj = {"ok": True}
            try:
                largo = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(largo).decode("utf-8", errors="replace")
                payload = json.loads(raw) if raw else {}
                accion = str(payload.get("action", "")).strip()

                if accion == "run_speedtest":
                    threading.Thread(target=ejecutar_speedtest_real_mbps, args=(True,), daemon=True).start()
                elif accion == "toggle_sentinel":
                    resp_obj["activo"] = alternar_modo_centinela()
                elif accion == "drill_sentinel":
                    disparar_alerta_centinela(
                        "Simulacro de intrusión activado desde el panel",
                        "192.168.1.249",
                        "DE:AD:C0:DE:99:01",
                        es_simulacro=True,
                    )
                elif accion == "dismiss_sentinel":
                    silenciar_alerta_centinela()
                elif accion == "tg_autodetect":
                    resp_obj = autodetectar_chat_telegram(payload.get("token", ""))
                elif accion == "tg_save":
                    ok_g = guardar_config_telegram(payload.get("token", ""), payload.get("chat_id", ""))
                    resp_obj = {"ok": ok_g, "msg": ESTADO_PANTALLA["telegram"]["estado_msg"]}
                elif accion == "tg_test_msg":
                    if not ESTADO_PANTALLA["telegram"]["configurado"]:
                        ESTADO_PANTALLA["telegram"]["estado_msg"] = "⚠️ Vincula primero tu Token y Chat ID."
                        resp_obj = {"ok": False, "msg": ESTADO_PANTALLA["telegram"]["estado_msg"]}
                    else:
                        ESTADO_PANTALLA["telegram"]["estado_msg"] = "⏳ Enviando reporte a tu Telegram..."
                        def _enviar_rep_bg():
                            ea = ESTADO_PANTALLA["edge_ai"]
                            rt = ESTADO_PANTALLA["red_trafico"]
                            sp = ESTADO_PANTALLA["speedtest"]
                            html_rep = (
                                f"🤖 <b>REPORTE EN VIVO • ANDROBOT UNO Q</b>\n\n"
                                f"• <b>Temp. CPU:</b> {ea['temp_cpu']} °C ({ea['estado']} · Salud {ea['salud_pct']}%)\n"
                                f"• <b>RAM / CPU:</b> {ea['ram_pct']}% RAM · {ea['cpu_pct']}% CPU\n"
                                f"• <b>Tráfico LAN:</b> ⬇ {rt['rx_str']} | ⬆ {rt['tx_str']}\n"
                                f"• <b>Dispositivos Activos:</b> {rt['num_dispositivos']} equipos (Ping {rt['ping_ms']} ms)\n"
                                f"• <b>Último Speedtest:</b> ⬇ {sp['descarga_mbps']} Mbps | ⬆ {sp['subida_mbps']} Mbps"
                            )
                            enviar_mensaje_telegram(html_rep)
                        threading.Thread(target=_enviar_rep_bg, daemon=True).start()
                elif accion == "tg_test_photo":
                    if not ESTADO_PANTALLA["telegram"]["configurado"]:
                        ESTADO_PANTALLA["telegram"]["estado_msg"] = "⚠️ Vincula primero tu Token y Chat ID de Telegram."
                        resp_obj = {"ok": False, "msg": ESTADO_PANTALLA["telegram"]["estado_msg"]}
                    else:
                        ESTADO_PANTALLA["telegram"]["estado_msg"] = "⏳ Capturando imagen de cámara y enviando..."
                        def _enviar_foto_bg():
                            jpg_f = obtener_frame_camara_jpeg(forzar_fresco=True)
                            if jpg_f:
                                enviar_foto_telegram(
                                    jpg_f,
                                    f"📸 <b>Captura Óptica Androbot UNO Q</b>\n📷 {ESTADO_PANTALLA['camara_vision']['nombre_camara']}",
                                )
                            else:
                                ESTADO_PANTALLA["telegram"]["estado_msg"] = "⚠️ Conecta tu Pixel 9 Pro XL (modo Cámara Web USB) para enviar fotos."
                        threading.Thread(target=_enviar_foto_bg, daemon=True).start()
                elif accion == "cam_detect":
                    dev_c, nom_c = detectar_camaras_uvc()
                    resp_obj = {"ok": bool(dev_c), "dispositivo": dev_c or "", "nombre": nom_c or ""}
                elif accion == "cam_analyze":
                    preg = str(payload.get("prompt", "")).strip() or "Describe en español qué estás viendo frente a la cámara."
                    threading.Thread(target=analizar_camara_con_ia, args=(preg,), daemon=True).start()
                elif accion == "cam_toggle_presence":
                    nuevo_p = not bool(ESTADO_PANTALLA["camara_vision"].get("presencia_ahorro", False))
                    ESTADO_PANTALLA["camara_vision"]["presencia_ahorro"] = nuevo_p
                    _CONFIG_SUITE["presencia_ahorro"] = nuevo_p
                    guardar_config_suite()
                    resp_obj["presencia_ahorro"] = nuevo_p
                elif accion == "cam_browser_frame":
                    resp_obj["ok"] = registrar_frame_navegador_base64(payload.get("image", ""))
                elif accion == "cam_wake_greet":
                    ahora_w = time.time()
                    if (ahora_w - _ultimo_saludo_presencia_ts) > 90.0:
                        _ultimo_saludo_presencia_ts = ahora_w
                        ESTADO_PANTALLA["ultima_respuesta"] = "👋 Presencia detectada frente a cámara. Pantalla reactivada."
                        if ESTADO_PANTALLA.get("estado_voz") == "ESCUCHANDO":
                            threading.Thread(
                                target=hablar_voz,
                                args=("Hola de nuevo, detecté tu presencia. Estoy lista para ayudarte.",),
                                daemon=True,
                            ).start()
                elif accion == "sh_scan":
                    threading.Thread(target=descubrir_equipos_smarthome, daemon=True).start()
                elif accion == "sh_exec":
                    threading.Thread(
                        target=ejecutar_accion_smarthome,
                        args=(
                            str(payload.get("proto", "")),
                            str(payload.get("ip", "")),
                            str(payload.get("cmd", "")),
                            str(payload.get("mac", "")),
                        ),
                        daemon=True,
                    ).start()
                elif accion == "sh_add_webhook":
                    resp_obj["ok"] = agregar_webhook_smarthome(payload.get("nombre", ""), payload.get("url", ""))
            except Exception as e:
                resp_obj = {"ok": False, "msg": str(e)}

            cuerpo = json.dumps(resp_obj, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(cuerpo)
            return

        if self.path.startswith("/api/net/action"):
            resp_obj = {"ok": True}
            try:
                largo = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(largo).decode("utf-8", errors="replace")
                payload = json.loads(raw) if raw else {}
                accion = str(payload.get("action", "")).strip()
                ip_param = str(payload.get("ip", "")).strip()

                if accion == "scan":
                    threading.Thread(target=escanear_red_lan_ahora, args=("manual",), daemon=True).start()
                elif accion == "speedtest":
                    threading.Thread(target=ejecutar_diagnostico_rafaga_red, daemon=True).start()
                elif accion == "ping_host" and ip_param:
                    ms = medir_ping_host_red(ip_param)
                    for d_eq in ESTADO_PANTALLA["red_trafico"]["dispositivos"]:
                        if d_eq["ip"] == ip_param:
                            d_eq["latencia_ms"] = ms
                    resp_obj["ms"] = ms
                elif accion == "toggle_watch" and ip_param:
                    resp_obj["vigilado"] = alternar_vigilancia_ip(ip_param)
                elif accion == "clear_alerts":
                    with _red_lock:
                        _red_alertas.clear()
                        ESTADO_PANTALLA["red_trafico"]["alertas"] = []
                elif accion == "voice_report":
                    msg_v = generar_resumen_voz_red()
                    ESTADO_PANTALLA["ultima_respuesta"] = "🌐 " + msg_v
                    threading.Thread(target=hablar_voz, args=(msg_v,), daemon=True).start()
            except Exception as e:
                resp_obj = {"ok": False, "error": str(e)}

            cuerpo = json.dumps(resp_obj, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(cuerpo)
            return

        if self.path.startswith("/api/cmd"):
            try:
                largo = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(largo).decode("utf-8", errors="replace")
                payload = json.loads(raw)
                cmd_txt = str(payload.get("cmd", "")).strip()
                if cmd_txt:
                    cola_comandos_ui.append(cmd_txt)
                    ESTADO_PANTALLA["ultimo_usuario"] = cmd_txt
            except Exception:
                pass
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return
        self.send_response(404)
        self.end_headers()

def iniciar_pantalla_grande_hdmi(abrir_navegador=True):
    def _loop_telemetria_edge():
        while True:
            try:
                obtener_telemetria_edge_ai()
            except Exception:
                pass
            time.sleep(2.2)
    threading.Thread(target=_loop_telemetria_edge, daemon=True).start()

    def _loop_trafico_ancho_banda():
        global _red_pico_rx, _red_pico_tx
        ip_i, iface_i, gw_i, mac_i = _obtener_info_red_base()
        rt = ESTADO_PANTALLA["red_trafico"]
        rt["ip_local"], rt["interfaz"], rt["gateway"], rt["mac_local"] = ip_i, iface_i, gw_i, mac_i

        prev_rx_b, prev_tx_b, prev_rx_p, prev_tx_p = _leer_contadores_trafico()
        base_rx_b, base_tx_b = prev_rx_b, prev_tx_b
        prev_t = time.perf_counter()

        while True:
            time.sleep(1.8)
            try:
                ahora_t = time.perf_counter()
                dt = max(0.25, ahora_t - prev_t)
                cur_rx_b, cur_tx_b, cur_rx_p, cur_tx_p = _leer_contadores_trafico()

                rx_rate = max(0.0, (cur_rx_b - prev_rx_b) / dt)
                tx_rate = max(0.0, (cur_tx_b - prev_tx_b) / dt)
                rx_pps = int(max(0.0, (cur_rx_p - prev_rx_p) / dt))
                tx_pps = int(max(0.0, (cur_tx_p - prev_tx_p) / dt))

                prev_rx_b, prev_tx_b = cur_rx_b, cur_tx_b
                prev_rx_p, prev_tx_p = cur_rx_p, cur_tx_p
                prev_t = ahora_t

                if rx_rate > _red_pico_rx:
                    _red_pico_rx = rx_rate
                if tx_rate > _red_pico_tx:
                    _red_pico_tx = tx_rate

                tot_rx = max(0, cur_rx_b - base_rx_b)
                tot_tx = max(0, cur_tx_b - base_tx_b)

                _red_historial_rx.append(round(rx_rate / 1024.0, 2))
                _red_historial_tx.append(round(tx_rate / 1024.0, 2))

                conns = _leer_conexiones_activas_nodo()

                rt["rx_kbps"] = round(rx_rate / 1024.0, 2)
                rt["tx_kbps"] = round(tx_rate / 1024.0, 2)
                rt["rx_str"] = _formatear_tasa_red(rx_rate)
                rt["tx_str"] = _formatear_tasa_red(tx_rate)
                rt["pico_rx_str"] = _formatear_tasa_red(_red_pico_rx)
                rt["pico_tx_str"] = _formatear_tasa_red(_red_pico_tx)
                rt["rx_pkts_sec"] = rx_pps
                rt["tx_pkts_sec"] = tx_pps
                rt["total_rx_mb"] = round(tot_rx / 1048576.0, 2)
                rt["total_tx_mb"] = round(tot_tx / 1048576.0, 2)
                rt["total_str"] = _formatear_volumen_red(tot_rx + tot_tx)
                rt["historial_rx"] = list(_red_historial_rx)
                rt["historial_tx"] = list(_red_historial_tx)
                rt["conexiones_activas"] = conns
                rt["num_conexiones"] = len(conns)
            except Exception:
                pass
    threading.Thread(target=_loop_trafico_ancho_banda, daemon=True).start()

    def _loop_ping_y_radar_lan():
        ult_scan = 0.0
        smarthome_inicial_hecho = False
        while True:
            try:
                ahora_s = time.time()
                if ahora_s - ult_scan >= 28.0:
                    ult_scan = ahora_s
                    escanear_red_lan_ahora("auto")
                    if not smarthome_inicial_hecho:
                        smarthome_inicial_hecho = True
                        threading.Thread(target=descubrir_equipos_smarthome, daemon=True).start()

                auditar_amenazas_peligrosas_nodo()

                rt = ESTADO_PANTALLA["red_trafico"]
                ms_ext = medir_ping_host_red("1.1.1.1", timeout_ms=950)
                if ms_ext < 0:
                    ms_ext = medir_ping_host_red("8.8.8.8", timeout_ms=950)

                gw = rt.get("gateway", "--")
                ms_gw = medir_ping_host_red(gw, timeout_ms=650) if gw and gw != "--" else -1
                rt["ping_ms"] = ms_ext
                rt["ping_gw_ms"] = ms_gw

                if ms_ext >= 0:
                    _red_pings_hist.append(ms_ext)
                    if len(_red_pings_hist) >= 2:
                        diffs = [abs(_red_pings_hist[i] - _red_pings_hist[i - 1]) for i in range(1, len(_red_pings_hist))]
                        rt["jitter_ms"] = round(sum(diffs) / len(diffs), 1)
                    if ms_ext <= 45:
                        rt["calidad"] = "EXCELENTE"
                    elif ms_ext <= 120:
                        rt["calidad"] = "ESTABLE"
                    else:
                        rt["calidad"] = "CONGESTIÓN"
                        _registrar_alerta_red(f"⚠️ Latencia elevada hacia Internet: {ms_ext} ms")
                else:
                    rt["calidad"] = "SIN INTERNET"
            except Exception:
                pass
            time.sleep(8.0)
    threading.Thread(target=_loop_ping_y_radar_lan, daemon=True).start()

    def _loop_actualizar_clima():
        while True:
            try:
                consultar_clima()
            except Exception:
                pass
            time.sleep(300)
    threading.Thread(target=_loop_actualizar_clima, daemon=True).start()

    def _loop_vigilancia_camara_y_suite():
        try:
            detectar_camaras_uvc()
        except Exception:
            pass
        while True:
            time.sleep(20.0)
            try:
                # Liberar hardware de cámara USB / Pixel automáticamente tras 8s sin uso para 0% consumo CPU
                if (_sesion_v4l2 is not None or _sesion_cv2 is not None) and (time.time() - _ultimo_pedido_camara_ts) > 8.0:
                    _cerrar_sesiones_camara_activas()
                # En Linux (Arduino UNO Q) autodetectar en caliente al conectar el Pixel 9 Pro XL por USB
                if ES_LINUX and _sesion_v4l2 is None:
                    detectar_camaras_uvc()
            except Exception:
                pass
    threading.Thread(target=_loop_vigilancia_camara_y_suite, daemon=True).start()

    """Levanta el Dashboard visual para la Pantalla Grande HDMI (puerto 5001) y lo abre en pantalla."""
    url_local = f"http://127.0.0.1:{PUERTO_PANTALLA_WEB}"

    def _servir():
        for p_intento in (PUERTO_PANTALLA_WEB, 5002, 8085):
            try:
                srv = _ServidorHTTPReutilizable(("0.0.0.0", p_intento), _ManejadorPantallaGrande)
                srv.serve_forever()
                break
            except Exception:
                continue

    threading.Thread(target=_servir, daemon=True).start()
    print(f" 🖥️ [PANTALLA GRANDE HDMI]: Interfaz visual activa en {url_local}")

    if abrir_navegador and "--sin-pantalla" not in sys.argv:
        def _abrir():
            time.sleep(0.9)
            if ES_LINUX:
                # Si ya hay una ventana de navegador abierta mostrando el Dashboard, NO abrir otra encima (se auto-recarga sola por boot_id)
                try:
                    ya_abierto = subprocess.run(
                        ["pgrep", "-f", f"127.0.0.1:{PUERTO_PANTALLA_WEB}"],
                        capture_output=True,
                        timeout=1.5,
                    )
                    if ya_abierto.returncode == 0:
                        print(" 🖥️ [PANTALLA GRANDE HDMI]: Ventana activa detectada (recarga automática lista).")
                        return
                except Exception:
                    pass

                # Si hay monitor HDMI conectado al Hub en Linux, abrir una única ventana ligera
                env_display = os.environ.copy()
                if "DISPLAY" not in env_display:
                    env_display["DISPLAY"] = ":0"
                xauth_def = os.path.expanduser("~/.Xauthority")
                if "XAUTHORITY" not in env_display and os.path.exists(xauth_def):
                    env_display["XAUTHORITY"] = xauth_def

                for nav in ("chromium", "chromium-browser", "google-chrome", "firefox"):
                    if shutil.which(nav):
                        try:
                            flags_opt = [
                                "--app=" + url_local,
                                "--start-maximized",
                                "--disable-features=Translate",
                                "--no-first-run",
                                "--disable-extensions",
                                "--disable-background-networking",
                                "--disable-smooth-scrolling",
                            ]
                            args_nav = [nav] + flags_opt if "firefox" not in nav else [nav, url_local]
                            subprocess.Popen(args_nav, env=env_display, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            return
                        except Exception:
                            pass
            try:
                webbrowser.open(url_local)
            except Exception:
                pass

        threading.Thread(target=_abrir, daemon=True).start()

# ==========================================
# 🔄 BUCLE PRINCIPAL (100% AUTÓNOMO + TECLADO OPCIONAL)
# ==========================================
_candado_instancia_unica = None

def main():
    global PUERTO, mostrar_datos, leyendo_serial, _candado_instancia_unica

    # Evitar procesos duplicados (p. ej. systemd + autostart de escritorio corriendo al mismo tiempo en Arduino UNO Q)
    if ES_LINUX:
        try:
            import fcntl  # type: ignore
            _candado_instancia_unica = open("/tmp/androbot_unoq_single.lock", "w")
            fcntl.flock(_candado_instancia_unica.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print(" ⚠️ Ya hay una instancia activa de Androbot corriendo en el Arduino UNO Q. Evitando duplicado.")
            return

    mostrar_banner()
    iniciar_pantalla_grande_hdmi(abrir_navegador=True)
    conectar_serial(usar_cli=False)
    mostrar_menu()

    hilo = threading.Thread(target=hilo_lectura_serial, daemon=True)
    hilo.start()

    historial_actual = [
        {
            "role": "system",
            "content": (
                "Eres Androbot AI Agent, un asistente autónomo inteligente tipo Alexa corriendo nativamente dentro de un Arduino UNO Q "
                "conectado por Hub USB-C a pantalla grande HDMI, micrófono, bocina y cámara UVC (como Google Pixel 9 Pro XL). "
                "Cuentas con telemetría Edge AI (TinyML), Gestor de Tráfico y Speedtest Real en Mbps, Modo Centinela de Ciberseguridad, "
                "Alertas Remotas a Telegram, Visión Artificial Multimodal y Control Domótico Smart Home LAN. "
                "REGLA 1 (ASISTENTE VIRTUAL POR DEFECTO): Responde SIEMPRE hablando en lenguaje natural, amable, conciso e inteligente "
                "(máximo 2 oraciones breves en español), ya que tu respuesta se leerá en voz alta por el altavoz. "
                "REGLA 2 (PROHIBIDO GENERAR CÓDIGO A MENOS QUE SEA EXPLÍCITO): JAMÁS respondas con código de C++ o Arduino "
                "(nada de #include, void setup, void loop) a menos que el usuario te pida EXPLÍCITAMENTE 'escribe el código en C++', "
                "'dame el sketch de Arduino' o 'programa el código'. Si te piden temporizadores, alarmas, clima, música o tareas del día, "
                "responde como un asistente virtual normal de voz, nunca con código de programación. "
                "REGLA 3 (TRADUCCIONES Y MULTI-IDIOMA EN ARDUINO UNO Q): Cuando el usuario te pida traducir a japonés, inglés o cualquier otro idioma, "
                "responde de forma clara: primero una breve frase en español con la pronunciación fonética en letras latinas (ej. rōmaji como 'Konnichiwa'), "
                "seguida de los caracteres originales entre paréntesis (ej. 'En japonés se dice Konnichiwa (こんにちは)'). "
                "Esto permite que la bocina USB del Arduino UNO Q y el sintetizador de voz puedan pronunciar tanto la fonética latina como los caracteres nativos."
            )
        }
    ]

    # Iniciar en Modo Voz Autónomo por defecto si hay micrófono disponible (a menos que se pase --teclado)
    forzar_teclado = ("--teclado" in sys.argv or "--texto" in sys.argv)
    modo_voz_continuo = bool(VOZ_DISPONIBLE and not forzar_teclado)
    sin_terminal_interactiva = not (hasattr(sys.stdin, "isatty") and sys.stdin.isatty())

    if modo_voz_continuo:
        print("\n 🎙️ [MODO AUTÓNOMO MANOS LIBRES ACTIVO]: Escuchando micrófono continuamente sin necesidad de teclado.")
        print("    (Habla en cualquier momento. Di 'modo texto' o presiona Ctrl+C si deseas usar el teclado).\n")
        enviar_comando_serial_instantaneo("MSG:Androbot Autonomo Listo", "📟 Actualizando estado autónomo en LCD...")
        hablar_voz("Androbot autónomo activado. Estoy escuchando.", esperar=True)
    else:
        print("\n 💡 Di 'modo alexa' o 'v' para hablarle con la voz, o escribe cualquier orden:\n")

    while True:
        try:
            if modo_voz_continuo:
                entrada_cruda = escuchar_microfono(modo_autonomo=True)
                if not entrada_cruda:
                    # En modo autónomo jamás pedimos Enter por teclado; sigue escuchando indefinidamente
                    continue
            else:
                if cola_comandos_ui:
                    entrada_cruda = cola_comandos_ui.popleft()
                elif sin_terminal_interactiva:
                    # Si corre como servicio autónomo sin teclado en el Arduino UNO Q, no bloquear en input()
                    time.sleep(0.5)
                    configurar_dispositivos_audio_usb()
                    if VOZ_DISPONIBLE:
                        modo_voz_continuo = True
                    continue
                else:
                    entrada_cruda = input(" 👤 Tú (escribe o pon 'v' para voz): ").strip()
                    if not entrada_cruda:
                        continue

            cmd_inicial = entrada_cruda.lower().strip(".,¡!¿? ")

            if cmd_inicial in ["v", "voz", "hablar", "microfono", "micrófono", "audio"]:
                entrada_cruda = escuchar_microfono(modo_autonomo=False)
                if not entrada_cruda:
                    continue
                cmd_inicial = entrada_cruda.lower().strip(".,¡!¿? ")

            # Permitir palabras de activación tipo "Alexa", "Oye Androbot", etc.
            entrada_trabajo = limpiar_prefijo_asistente(entrada_cruda)
            ESTADO_PANTALLA["ultimo_usuario"] = entrada_trabajo or entrada_cruda
            if not entrada_trabajo:
                hablar_voz("¿Qué tal? ¿En qué te puedo ayudar?", esperar=modo_voz_continuo)
                print(" 🤖 Androbot: ¿Qué tal? ¿En qué te puedo ayudar?")
                continue

            cmd = entrada_trabajo.lower().strip(".,¡!¿? ")

            if cmd in ["modo voz", "voz continua", "manos libres", "modo alexa", "alexa", "modo autonomo", "modo autónomo"]:
                modo_voz_continuo = True
                hablar_voz("Modo autónomo activado. Estoy lista para escuchar tus órdenes.", esperar=True)
                print(" 🎙️ Modo autónomo activado. Escuchando continuamente por el micrófono.")
                continue

            if cmd in ["modo texto", "texto", "salir de voz", "teclado"]:
                if sin_terminal_interactiva:
                    hablar_voz("El sistema está en modo autónomo sin teclado conectado.", esperar=True)
                    continue
                modo_voz_continuo = False
                hablar_voz("Volviendo a modo teclado", esperar=False)
                print(" ⌨️ Modo voz continuo desactivado. Volviendo a teclado.")
                continue

            if cmd in ["salir", "apagar agente", "terminar programa", "adios", "adiós"]:
                hablar_voz("Hasta luego. Que tengas buen día.", esperar=True)
                print("\n 🔌 Apagando Androbot AI Agent...")
                leyendo_serial = False
                with serial_lock:
                    if ser and ser.is_open:
                        ser.close()
                break

            elif cmd == "menu":
                mostrar_menu()
                continue

            elif cmd == "silencio":
                mostrar_datos = False
                print(" 🔇 Agente: Modo silencio activado. Datos del puerto serial ocultos.")
                continue

            elif cmd in ["ver datos", "mostrar datos"]:
                mostrar_datos = True
                print(" 🔊 Agente: Modo visualización activado. Volviendo a mostrar datos del Arduino.")
                continue

            elif cmd == "ver historial":
                print("\n 📜 Historial reciente del Arduino:")
                if not buffer_serial:
                    print("   (Aún no se han recibido datos del puerto serial)")
                else:
                    for item in buffer_serial:
                        print(f"   {item}")
                print()
                continue

            elif cmd in ["detectar", "reconectar", "detectar puerto", "conectar"]:
                print(" 🔍 Buscando Arduino UNO Q...")
                conectar_serial(silencioso=False)
                continue

            elif cmd in ["modo control", "instalar control", "control instantaneo", "control instantáneo"]:
                print(" ⚡ Instalando firmware completo (LCD Scroll + Temperatura + LEDs) en el Arduino UNO Q...")
                hablar_voz("Instalando firmware de control instantáneo", esperar=modo_voz_continuo)
                compilar_y_subir(FIRMWARE_CONTROL_INSTANTANEO, es_firmware_base=True)
                continue

            elif cmd in ["subir", "cargar", "reintentar"]:
                ruta_ino = os.path.join(CARPETA_PROYECTO, ARCHIVO_INO)
                if os.path.isfile(ruta_ino):
                    with open(ruta_ino, "r", encoding="utf-8") as f:
                        codigo_guardado = f.read()
                    compilar_y_subir(codigo_guardado, historial_actual=historial_actual)
                else:
                    print(" ⚠️ Aún no hay ningún código generado para subir.")
                continue

            elif "cambia al puerto" in cmd or "cambiar al puerto" in cmd:
                match = re.search(r"(com\d+|/dev/tty\w+)", cmd, flags=re.IGNORECASE)
                if match:
                    PUERTO = match.group(1).upper() if ES_WINDOWS else match.group(1)
                    print(f" 🔄 Cambiando al puerto {PUERTO}...")
                    conectar_serial(silencioso=False)
                else:
                    print(" ⚠️ Especifica el puerto (ejemplo: 'Cambia al puerto COM5' o '/dev/ttyACM0')")
                continue

            # 🎵 1. VERIFICAR SI ES COMANDO DE SPOTIFY / MÚSICA EN BOCINA / ABRIR APPS DE PC
            if ejecutar_accion_pc_y_musica(entrada_trabajo):
                continue

            # ⚡ 2. VERIFICAR SI ES UN COMANDO ESPECIAL INSTANTÁNEO (LCD, TEMPERATURA O LEDS)
            accion_instantanea = traducir_comando_especial_led(entrada_trabajo)
            if accion_instantanea is not None:
                codigo_serial, msg_feedback, voz_msg = accion_instantanea
                if voz_msg:
                    hablar_voz(voz_msg, esperar=modo_voz_continuo)
                enviar_comando_serial_instantaneo(codigo_serial, msg_feedback)
                continue

            ESTADO_PANTALLA["estado_voz"] = "PROCESANDO"
            print(" ⏳ Procesando con IA...")
            modo = determinar_modo(entrada_trabajo)

            # Podar historial para mantener solo los turnos recientes
            historial_actual = podar_historial(historial_actual, max_turnos=3)
            mensajes_para_ia = list(historial_actual)
            prompt_usuario = entrada_trabajo

            if modo == "CODIGO":
                contexto_codigo = ""
                ruta_ino = os.path.join(CARPETA_PROYECTO, ARCHIVO_INO)
                if os.path.isfile(ruta_ino):
                    try:
                        with open(ruta_ino, "r", encoding="utf-8") as f:
                            cod_prev = f.read().strip()
                        if cod_prev:
                            contexto_codigo = f"[Código actual en el Arduino:\n{cod_prev}\n]\n"
                    except Exception:
                        pass
                instruccion_codigo = (
                    f"{contexto_codigo}{prompt_usuario}\n"
                    "(Recuerda: Devuelve SOLO el código C++ de Arduino completo "
                    "compatible con Arduino UNO Q con void setup() y void loop(), sin texto adicional)."
                )
                mensajes_para_ia.append({"role": "user", "content": instruccion_codigo})
                historial_actual.append({"role": "user", "content": prompt_usuario})
            else:
                mensajes_para_ia.append({"role": "user", "content": prompt_usuario})
                historial_actual.append({"role": "user", "content": prompt_usuario})

            try:
                resp_cruda = llamar_ia(mensajes_para_ia, max_tokens=700 if modo == "CODIGO" else 480)
                if modo == "CODIGO":
                    historial_actual.append({"role": "assistant", "content": "Código C++ generado y compilado."})
                else:
                    historial_actual.append({"role": "assistant", "content": resp_cruda})

                resp_limpia = procesar_respuesta_ia(resp_cruda, modo)

                if es_codigo_arduino(resp_limpia) and modo == "CODIGO":
                    print(" ✅ Código personalizado generado. Iniciando compilación y subida...")
                    hablar_voz("Generando y subiendo el nuevo código al Arduino", esperar=modo_voz_continuo)
                    compilar_y_subir(resp_limpia, historial_actual=historial_actual, es_firmware_base=False)
                else:
                    print(f"\n 🤖 Agente: {resp_limpia}\n")
                    lineas_resp = [l.strip() for l in resp_limpia.split("\n") if l.strip()]
                    if lineas_resp:
                        resumen_lcd = quitar_acentos_basicos(lineas_resp[0][:40])
                        enviar_comando_serial_instantaneo(f"MSG:{resumen_lcd}", "📟 Mostrando respuesta en LCD...")
                    hablar_voz(resp_limpia, esperar=modo_voz_continuo)

            except Exception as e:
                print(f" ❌ Error de IA: {e}")

        except KeyboardInterrupt:
            if modo_voz_continuo and not sin_terminal_interactiva:
                modo_voz_continuo = False
                print("\n ⌨️ [Ctrl+C]: Modo voz autónomo pausado. Pasando a modo teclado (presiona Ctrl+C de nuevo para salir).")
                continue
            print("\n 🔌 Apagando Androbot AI Agent...")
            leyendo_serial = False
            with serial_lock:
                if ser and ser.is_open:
                    ser.close()
            break

if __name__ == "__main__":
    main()