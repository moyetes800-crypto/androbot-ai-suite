# 📋 DOCUMENTACIÓN FUNCIONAL Y DE ESPECIFICACIONES — ANDROBOT AI SUITE
## Requisitos del Sistema, Reglas de Negocio, Flujos de Trabajo y Casos de Uso

---

**Proyecto:** Androbot AI Autonomous Suite  
**Clasificación:** Asistente Autónomo Edge AI, Seguridad IDS y Domótica Local  
**Destinatarios:** Diseñadores de Producto, Analistas Funcionales, Jurado Evaluador y Clientes  
**Versión del Documento:** 2.0 — Especificación Funcional Actualizada  

---

## 📑 ÍNDICE FUNCIONAL

1. [Propósito del Sistema y Alcance del Producto](#1-propósito-del-sistema-y-alcance-del-producto)
2. [Matriz de Requisitos Funcionales (RF)](#2-matriz-de-requisitos-funcionales-rf)
3. [Matriz de Requisitos No Funcionales (RNF)](#3-matriz-de-requisitos-no-funcionales-rnf)
4. [Reglas de Negocio del Sistema (RN)](#4-reglas-de-negocio-del-sistema-rn)
5. [Especificación Detallada de Casos de Uso (CU)](#5-especificación-detallada-de-casos-de-uso-cu)
6. [Flujos de Trabajo Principales (Workflows)](#6-flujos-de-trabajo-principales-workflows)
7. [Matriz de Trazabilidad (Requisitos vs Casos de Uso)](#7-matriz-de-trazabilidad-requisitos-vs-casos-de-uso)

---

## 1. PROPÓSITO DEL SISTEMA Y ALCANCE DEL PRODUCTO

### 1.1 Justificación Funcional
Los asistentes comerciales convencionales (Amazon Alexa, Google Home) dependen completamente de la nube y carecen de visibilidad sobre la seguridad o telemetría del entorno de red local.

**Androbot AI Suite** resuelve estas limitaciones actuando como una **estación autónoma Edge AI** que integra:
1. Interacción natural por voz manos libres y síntesis auditiva multilingüe en tiempo real.
2. Telemetría predictiva Edge AI sobre salud térmica, CPU, RAM y almacenamiento del nodo.
3. Auditoría activa, Radar LAN, Speedtest real y detección de intrusiones en red local (Centinela IDS).
4. Domótica local sin nubes propietarias (Smart TVs, Kasa, Wake-on-LAN y Webhooks IoT).
5. Control multimedia inteligente para Spotify, clima en tiempo real, temporizadores y Dashboard HDMI (`:5001`).

---

## 2. MATRIZ DE REQUISITOS FUNCIONALES (RF)

| ID | Módulo | Descripción del Requisito Funcional | Prioridad |
| :--- | :--- | :--- | :---: |
| **RF-01** | Voz / IA | El sistema debe escuchar continuamente el ambiente y detectar el cese de habla mediante detección de actividad de voz (VAD) sin exigir botones físicos. | **Alta** |
| **RF-02** | Voz / IA | El sistema debe transcribir audio a texto con Whisper y razonar la intención del usuario mediante modelos LLM en Groq con failover de API Keys. | **Alta** |
| **RF-03** | Voz / IA | El sistema debe sintetizar respuestas auditivas multilingües (español, inglés, japonés, coreano, ruso, etc.) por altavoz USB/PC con respaldo offline. | **Alta** |
| **RF-04** | Edge AI | El sistema debe monitorear en tiempo real temperatura interna del SoC/CPU, carga CPU, frecuencia, RAM y disco, calculando un índice de salud operativa. | **Alta** |
| **RF-05** | Edge AI | El sistema debe permitir una prueba de estrés térmico controlada de máximo 15 s para demostrar alertas preventivas `PRE-FALLA` / `CRITICO`. | **Media** |
| **RF-06** | Ciberseguridad | El sistema debe inspeccionar pasivamente la red local (`/24`) y catalogar dispositivos mediante IP, MAC, latencia y fabricante (OUI). | **Alta** |
| **RF-07** | Ciberseguridad | El sistema debe detectar escaneos de puertos, ráfagas `TCP OutRsts` (Nmap), fuerza bruta SSH/RDP, ataques `SYN Flood` y conexiones desde IPs en Watchlist. | **Alta** |
| **RF-08** | Ciberseguridad | Ante una intrusión o simulacro, el sistema debe emitir sirena bitonal, alerta verbal y banner rojo de emergencia en el Dashboard hasta ser silenciado. | **Alta** |
| **RF-09** | Red | El sistema debe ejecutar pruebas de velocidad (*Speedtest*) reales contra Cloudflare Edge midiendo descarga, subida en Mbps, ping y jitter. | **Media** |
| **RF-10** | Domótica | El sistema debe descubrir y controlar Smart TVs (Google Cast v2, Roku ECP, Samsung/LG), enchufes TP-Link Kasa, PCs vía Wake-on-LAN y Webhooks HTTP en la LAN. | **Media** |
| **RF-11** | Multimedia | El sistema debe resolver canciones a URIs deterministas de Spotify (`spotify:track:<ID>`) y controlar reproducción y volumen en Linux (MPRIS/X11) y Windows. | **Media** |
| **RF-12** | Productividad | El sistema debe ofrecer consulta de clima en tiempo real (`wttr.in`), hora actual, temporizadores con cuenta regresiva y lanzamiento de aplicaciones locales. | **Media** |
| **RF-13** | Pantalla HDMI | El sistema debe servir un Dashboard interactivo en `:5001` con Vanilla JS, gráficas en Canvas/SVG y cola de comandos web (`/api/cmd`). | **Alta** |

---

## 3. MATRIZ DE REQUISITOS NO FUNCIONALES (RNF)

| ID | Criterio | Especificación del Requisito No Funcional | Métrica de Aceptación |
| :--- | :--- | :--- | :--- |
| **RNF-01** | **Latencia Acústica** | El tiempo entre el silencio final del usuario y la respuesta verbal inicial debe ser mínimo. | Latencia típica $\le 1.5\text{ s}$. |
| **RNF-02** | **Autonomía Local** | Ante caída de Internet, el Dashboard, Edge AI, Radar LAN, Centinela IDS, domótica LAN y TTS offline (`espeak-ng`) deben seguir operando. | $0\%$ bloqueo de funciones locales. |
| **RNF-03** | **Consumo de Memoria** | La interfaz gráfica servida por HTTP no debe requerir frameworks pesados (React, Angular). | RAM del frontend $\le 25\text{ MB}$. |
| **RNF-04** | **Seguridad de Secretos** | Las llaves `GROQ_API_KEY` jamás deben incluirse en el código ni en Git. | Lectura desde `.env` ignorado por `.gitignore`. |
| **RNF-05** | **Persistencia** | El estado del Centinela y los webhooks Smart Home deben conservarse entre reinicios. | Escritura JSON en `config_suite_unoq.json`. |
| **RNF-06** | **Disponibilidad** | En Arduino UNO Q, el servicio debe auto-arrancar y recuperarse ante fallos inesperados. | Unidad `systemd` con `Restart=always` (4 s). |
| **RNF-07** | **Compatibilidad Web** | El panel debe visualizarse correctamente en pantallas HDMI 720p–4K y dispositivos móviles. | CSS Grid / Flexbox responsivo. |

---

## 4. REGLAS DE NEGOCIO DEL SISTEMA (RN)

* **RN-01 (Prioridad Local sin Tokens):** Los comandos operativos locales (Edge AI, red, Speedtest, Centinela, Smart Home, Spotify, clima, hora y temporizadores) se resuelven localmente antes de consultar la API de Groq.
* **RN-02 (Protección Anti-Eco):** El micrófono VAD se pausa mientras `hablando_actualmente` está activo más un margen de `180 ms` para evitar auto-escucharse.
* **RN-03 (Límite Térmico de Prueba de Estrés):** La prueba de estrés computacional no puede exceder los **15 segundos continuos**.
* **RN-04 (Filtrado Anti-Falsos Positivos de Red):** La conexión de celulares o equipos domésticos normales al Wi-Fi no dispara sirena; solo disparan alerta firmas hostiles comprobadas o IPs en Watchlist (con cooldown de 180 s).
* **RN-05 (Exclusión Mutua de Instancia Única):** En Linux se utiliza `fcntl.flock` en `/tmp/androbot_unoq_single.lock` para impedir procesos duplicados.
* **RN-06 (Confirmación de Silenciamiento):** La barra roja de emergencia del Centinela permanece visible hasta que el usuario diga *"silenciar alarma"* o pulse **Silenciar** en pantalla.

---

## 5. ESPECIFICACIÓN DETALLADA DE CASOS DE USO (CU)

```mermaid
graph LR
    User((Usuario))
    Attacker((Atacante de Red))

    User --> CU01[CU-01: Conversación y Traducción Multilingüe por Voz]
    User --> CU03[CU-03: Reproducción Musical en Spotify]
    User --> CU04[CU-04: Auditoría LAN y Speedtest Real]
    User --> CU05[CU-05: Automatización Domótica LAN]
    User --> CU06[CU-06: Diagnóstico Predictivo Edge AI]
    Attacker --> CU02[CU-02: Detección y Alerta de Intrusión Centinela]
```

### CU-01: Conversación y Traducción Multilingüe por Voz
* **Actor:** Usuario.
* **Flujo:** El VAD detecta la voz (16 kHz PCM), corta tras 1.1 s de silencio, transcribe con `whisper-large-v3-turbo`, consulta Groq LLM (`qwen/qwen3.8-27b`) y sintetiza cada segmento de idioma con voz nativa (`SAPI` / `edge-tts` / Google TTS / `espeak-ng`).

### CU-02: Detección y Alerta de Intrusión en Red (Modo Centinela)
* **Actor:** Atacante en red local (o simulacro).
* **Flujo:** `auditar_amenazas_peligrosas_nodo()` detecta escaneo de puertos, ráfaga `TCP OutRsts`, fuerza bruta SSH, `SYN Flood` o IP vigilada; dispara sirena bitonal, alerta verbal y banner rojo en pantalla hasta su confirmación.

### CU-03: Búsqueda y Reproducción Determinista en Spotify
* **Actor:** Usuario.
* **Flujo:** Resuelve el nombre de la canción a `spotify:track:<ID>`, lanza reproducción mediante D-Bus MPRIS / fallback colorimétrico X11 (Linux) o Win32/Pillow (Windows) y muestra la pista en el Dashboard.

### CU-04: Auditoría LAN y Speedtest Real en Mbps
* **Actor:** Usuario.
* **Flujo:** Escanea equipos LAN (`/proc/net/arp` + OUI), mide latencia/jitter y ejecuta descarga/subida concurrente contra `speed.cloudflare.com` actualizando el velocímetro SVG/Canvas en vivo.

### CU-05: Control de Dispositivos Domóticos en Red Local
* **Actor:** Usuario.
* **Flujo:** Descubre equipos por mDNS/SSDP y barrido de subred; controla televisores Google Cast v2 (`:8009`), Roku ECP (`:8060`), Samsung/LG, enchufes TP-Link Kasa (`:9999`), PCs por Wake-on-LAN (`:9`) y Webhooks HTTP.

### CU-06: Monitoreo Predictivo de Salud del Silicio (Edge AI)
* **Actor:** Usuario / Hilo periódico.
* **Flujo:** Extrae temperatura interna de CPU, gradiente térmico $\Delta T/\text{min}$, carga CPU, RAM y disco; computa `salud_pct` y clasifica en `OPTIMO`, `PRE-FALLA` o `CRITICO`.

---

## 6. FLUJOS DE TRABAJO PRINCIPALES (WORKFLOWS)

```mermaid
flowchart TD
    A([🎙️ Audio Ambiental / Web :5001]) --> B{¿Voz > Umbral RMS?}
    B -- No --> A
    B -- Sí --> C[Grabar PCM 16kHz hasta 1.1s silencio]
    C --> D[Whisper STT en Groq LPU]
    D --> E{Router Local}
    E -- Edge AI / Red / Centinela --> F[Ejecutar módulo local y actualizar Dashboard]
    E -- Domótica LAN --> G[Emitir CastV2 / Roku / Kasa / WoL]
    E -- Spotify / Apps --> H[Resolver pista / Lanzar app]
    E -- Pregunta / Traducción --> I[Consultar Groq LLM]
    F --> J[TTS Multilingüe -> Bocina]
    G --> J
    H --> J
    I --> J
    J --> K([✅ Ciclo Completado])
```

---

## 7. MATRIZ DE TRAZABILIDAD (REQUISITOS VS CASOS DE USO)

| Requisito Funcional | Caso de Uso | Componente Responsable | Estado |
| :--- | :---: | :--- | :---: |
| **RF-01, RF-02, RF-03** (Voz e IA) | CU-01 | `escuchar_microfono` + `llamar_ia` + `hablar_voz` | **Comprobado** |
| **RF-04, RF-05** (Telemetría Edge AI) | CU-06 | `obtener_telemetria_edge_ai` + `iniciar_prueba_estres_edge_ai` | **Comprobado** |
| **RF-06** (Radar LAN / OUI) | CU-04 | `escanear_red_lan_ahora` + `/proc/net/arp` | **Comprobado** |
| **RF-07, RF-08** (Centinela IDS) | CU-02 | `auditar_amenazas_peligrosas_nodo` + `disparar_alerta_centinela` | **Comprobado** |
| **RF-09** (Speedtest Mbps) | CU-04 | `ejecutar_speedtest_real_mbps` (Cloudflare Edge) | **Comprobado** |
| **RF-10** (Domótica Smart Home) | CU-05 | `descubrir_equipos_smarthome` + `ejecutar_accion_smarthome` | **Comprobado** |
| **RF-11** (Spotify Desktop) | CU-03 | `_resolver_track_spotify` + MPRIS/X11/Win32 | **Comprobado** |
| **RF-12** (Clima, Hora, Timers) | CU-01 | `consultar_clima` + `iniciar_temporizador` | **Comprobado** |
| **RF-13** (Dashboard HDMI `:5001`) | Todos | `_ServidorHTTPReutilizable` + `HTML_PANTALLA_GRANDE` | **Comprobado** |
