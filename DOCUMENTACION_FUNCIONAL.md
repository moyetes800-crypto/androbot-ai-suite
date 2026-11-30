# 📋 DOCUMENTACIÓN FUNCIONAL Y DE ESPECIFICACIONES — ANDROBOT AI SUITE
## Requisitos del Sistema, Reglas de Negocio, Flujos de Trabajo y Casos de Uso

---

**Proyecto:** Androbot AI Autonomous Suite  
**Clasificación:** Asistente Autónomo Multilingüe, Monitor de Red LAN y Domótica Local  
**Destinatarios:** Diseñadores de Producto, Analistas Funcionales, Jurado Evaluador y Clientes  
**Versión del Documento:** 2.1 — Especificación Funcional Actualizada  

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
Los asistentes comerciales convencionales (Amazon Alexa, Google Home) dependen completamente de ecosistemas cerrados en la nube y carecen de visibilidad directa sobre la red local o control directo de dispositivos sin servicios de terceros.

**Androbot AI Suite** resuelve estas limitaciones actuando como una **estación autónoma local** que integra:
1. Interacción natural por voz manos libres y síntesis auditiva multilingüe en tiempo real.
2. Telemetría en tiempo real de los parámetros de hardware del Arduino UNO Q (temperatura CPU, carga, reloj MHz, RAM, ROM/eMMC y prueba de estrés de 15 s).
3. Monitor de tráfico en tiempo real, Radar LAN con identificación de fabricantes (OUI) y Speedtest real contra Cloudflare Edge.
4. Domótica local sin nubes propietarias (Smart TVs, Kasa, Wake-on-LAN y Webhooks IoT).
5. Control multimedia inteligente para Spotify, clima en tiempo real, hora actual, temporizadores y Dashboard HDMI (`:5001`).

---

## 2. MATRIZ DE REQUISITOS FUNCIONALES (RF)

| ID | Módulo | Descripción del Requisito Funcional | Prioridad |
| :--- | :--- | :--- | :---: |
| **RF-01** | Voz / IA | El sistema debe escuchar continuamente el ambiente y detectar el cese de habla mediante detección de actividad de voz (VAD) sin exigir botones físicos. | **Alta** |
| **RF-02** | Voz / IA | El sistema debe transcribir audio a texto con Whisper y razonar la intención del usuario mediante modelos LLM en Groq con failover de API Keys. | **Alta** |
| **RF-03** | Voz / IA | El sistema debe sintetizar respuestas auditivas multilingües (español, inglés, japonés, coreano, ruso, etc.) por altavoz USB/PC con respaldo offline. | **Alta** |
| **RF-04** | Telemetría | El sistema debe monitorear en tiempo real los parámetros del Arduino UNO Q (temperatura CPU, carga, frecuencia MHz, RAM y almacenamiento ROM/eMMC) con prueba de estrés segura de 15 s. | **Alta** |
| **RF-05** | Red LAN | El sistema debe medir en tiempo real el tráfico de red (RX/TX en Mbps, picos, paquetes/s y conexiones TCP activas) con respaldo multiplataforma (`psutil`). | **Alta** |
| **RF-06** | Red LAN | El sistema debe descubrir y catalogar los dispositivos de la red local (`/24`) mostrando IP, dirección MAC, fabricante (IEEE OUI) y ping bajo demanda. | **Alta** |
| **RF-07** | Red LAN | El sistema debe ejecutar pruebas de velocidad (*Speedtest*) reales contra Cloudflare Edge midiendo descarga, subida en Mbps, ping y jitter. | **Media** |
| **RF-08** | Domótica | El sistema debe descubrir y controlar Smart TVs (Google Cast v2, Roku ECP, Samsung/LG), enchufes TP-Link Kasa, PCs vía Wake-on-LAN y Webhooks HTTP en la LAN. | **Media** |
| **RF-09** | Multimedia | El sistema debe resolver canciones a URIs deterministas de Spotify (`spotify:track:<ID>`) y controlar reproducción y volumen en Linux (MPRIS/X11) y Windows. | **Media** |
| **RF-10** | Productividad | El sistema debe ofrecer consulta de clima en tiempo real (`wttr.in`), hora actual, temporizadores con cuenta regresiva y lanzamiento de aplicaciones locales. | **Media** |
| **RF-11** | Pantalla HDMI | El sistema debe servir un Dashboard interactivo en `:5001` con Vanilla JS, gráficas en Canvas/SVG y cola de comandos web (`/api/cmd`). | **Alta** |

---

## 3. MATRIZ DE REQUISITOS NO FUNCIONALES (RNF)

| ID | Criterio | Especificación del Requisito No Funcional | Métrica de Aceptación |
| :--- | :--- | :--- | :--- |
| **RNF-01** | **Latencia Acústica** | El tiempo entre el silencio final del usuario y la respuesta verbal inicial debe ser mínimo. | Latencia típica $\le 1.5\text{ s}$. |
| **RNF-02** | **Autonomía Local** | Ante caída de Internet, el Dashboard, el Monitor de Tráfico, el Radar LAN, la domótica LAN, los temporizadores y el TTS offline (`espeak-ng`) deben seguir operando. | $0\%$ bloqueo de funciones locales. |
| **RNF-03** | **Consumo de Memoria** | La interfaz gráfica servida por HTTP no debe requerir frameworks pesados (React, Angular). | RAM del frontend $\le 25\text{ MB}$. |
| **RNF-04** | **Seguridad de Secretos** | Las llaves `GROQ_API_KEY` jamás deben incluirse en el código ni en Git. | Lectura desde `.env` ignorado por `.gitignore`. |
| **RNF-05** | **Persistencia** | Los webhooks Smart Home personalizados deben conservarse entre reinicios. | Escritura JSON en `config_suite_unoq.json`. |
| **RNF-06** | **Disponibilidad** | En Arduino UNO Q, el servicio debe auto-arrancar y recuperarse ante fallos inesperados. | Unidad `systemd` con `Restart=always` (4 s). |
| **RNF-07** | **Compatibilidad Web** | El panel debe visualizarse correctamente en pantallas HDMI 720p–4K y dispositivos móviles. | CSS Grid / Flexbox responsivo. |

---

## 4. REGLAS DE NEGOCIO DEL SISTEMA (RN)

* **RN-01 (Prioridad Local sin Tokens):** Los comandos operativos locales (Radar LAN, tráfico, Speedtest, Smart Home, Spotify, clima, hora y temporizadores) se resuelven localmente antes de consultar la API de Groq.
* **RN-02 (Protección Anti-Eco):** El micrófono VAD se pausa mientras `hablando_actualmente` está activo más un margen de `180 ms` para evitar auto-escucharse.
* **RN-03 (Failover de Credenciales y Modelos):** Ante errores `HTTP 429` o indisponibilidad de un modelo en Groq, el cliente rota automáticamente la API Key y el modelo configurado.
* **RN-04 (Exclusión Mutua de Instancia Única):** En Linux se utiliza `fcntl.flock` en `/tmp/androbot_unoq_single.lock` para impedir procesos duplicados sobre el puerto `:5001` y el micrófono USB.
* **RN-05 (Descubrimiento LAN Sin Nube):** Todo el descubrimiento y control de dispositivos Smart Home opera estrictamente dentro de la subred local sin registrar cuentas ni servidores externos.

---

## 5. ESPECIFICACIÓN DETALLADA DE CASOS DE USO (CU)

```mermaid
graph LR
    User((Usuario))

    User --> CU01[CU-01: Conversación y Traducción Multilingüe por Voz]
    User --> CU02[CU-02: Reproducción Musical en Spotify]
    User --> CU03[CU-03: Monitor de Tráfico, Radar LAN y Speedtest Real]
    User --> CU04[CU-04: Automatización Domótica LAN]
    User --> CU05[CU-05: Clima, Hora, Temporizadores y Apps Locales]
```

### CU-01: Conversación y Traducción Multilingüe por Voz
* **Actor:** Usuario.
* **Flujo:** El VAD detecta la voz (16 kHz PCM), corta tras 1.1 s de silencio, transcribe con `whisper-large-v3-turbo`, consulta Groq LLM (`qwen/qwen3.8-27b`) y sintetiza cada segmento de idioma con voz nativa (`SAPI` / `edge-tts` / Google TTS / `espeak-ng`).

### CU-02: Búsqueda y Reproducción Determinista en Spotify
* **Actor:** Usuario.
* **Flujo:** Resuelve el nombre de la canción a `spotify:track:<ID>`, lanza reproducción mediante D-Bus MPRIS / fallback colorimétrico X11 (Linux) o teclas multimedia Win32 (Windows) y muestra la pista en el Dashboard.

### CU-03: Monitor de Tráfico, Radar LAN y Speedtest Real en Mbps
* **Actor:** Usuario.
* **Flujo:** Monitorea tráfico RX/TX en tiempo real, escanea equipos LAN (`/proc/net/arp` + OUI), ejecuta ping bajo demanda a hosts locales y corre descarga/subida concurrente contra `speed.cloudflare.com` actualizando el velocímetro SVG/Canvas en vivo.

### CU-04: Control de Dispositivos Domóticos en Red Local
* **Actor:** Usuario.
* **Flujo:** Descubre equipos por mDNS/SSDP y barrido de subred; controla televisores Google Cast v2 (`:8009`), Roku ECP (`:8060`), Samsung/LG, enchufes TP-Link Kasa (`:9999`), PCs por Wake-on-LAN (`:9`) y Webhooks HTTP.

### CU-05: Clima, Hora, Temporizadores y Apps Locales
* **Actor:** Usuario.
* **Flujo:** Consulta el pronóstico meteorológico en `wttr.in`, anuncia la hora local, administra temporizadores digitales con aviso sonoro y abre aplicaciones/búsquedas solicitadas.

---

## 6. FLUJOS DE TRABAJO PRINCIPALES (WORKFLOWS)

```mermaid
flowchart TD
    A([🎙️ Audio Ambiental / Web :5001]) --> B{¿Voz > Umbral RMS?}
    B -- No --> A
    B -- Sí --> C[Grabar PCM 16kHz hasta 1.1s silencio]
    C --> D[Whisper STT en Groq LPU]
    D --> E{Router Local}
    E -- Red LAN / Speedtest --> F[Ejecutar módulo de red y actualizar Dashboard]
    E -- Domótica LAN --> G[Emitir CastV2 / Roku / Kasa / WoL]
    E -- Spotify / Clima / Timer / Apps --> H[Ejecutar acción local]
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
| **RF-04** (Telemetría Hardware) | CU-05 | `obtener_telemetria_edge_ai` + `iniciar_prueba_estres_edge_ai` | **Comprobado** |
| **RF-05** (Monitor de Tráfico) | CU-03 | `_loop_trafico_ancho_banda` + `_leer_contadores_trafico` | **Comprobado** |
| **RF-06** (Radar LAN / OUI) | CU-03 | `escanear_red_lan_ahora` + `/proc/net/arp` | **Comprobado** |
| **RF-07** (Speedtest Mbps) | CU-03 | `ejecutar_speedtest_real_mbps` (Cloudflare Edge) | **Comprobado** |
| **RF-08** (Domótica Smart Home) | CU-04 | `descubrir_equipos_smarthome` + `ejecutar_accion_smarthome` | **Comprobado** |
| **RF-09** (Spotify Desktop) | CU-02 | `_resolver_track_spotify` + MPRIS/X11/Win32 | **Comprobado** |
| **RF-10** (Clima, Hora, Timers, Apps) | CU-05 | `consultar_clima` + `iniciar_temporizador` + `ejecutar_accion_pc_y_musica` | **Comprobado** |
| **RF-11** (Dashboard HDMI `:5001`) | Todos | `_ServidorHTTPReutilizable` + `HTML_PANTALLA_GRANDE` | **Comprobado** |
