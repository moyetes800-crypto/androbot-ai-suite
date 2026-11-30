# 📖 MANUAL DE USUARIO Y GUÍAS DE OPERACIÓN — ANDROBOT AI SUITE
## Guía de Puesta en Marcha, Uso de Pantalla Grande, Comandos de Voz, Tutoriales y Preguntas Frecuentes

---

**Producto:** Androbot AI Autonomous Suite  
**Dirigido a:** Usuarios Finales, Operadores, Demostradores y Evaluadores  
**Versión:** 2.1 — Guía Oficial de Usuario  

---

## 📑 ÍNDICE DEL MANUAL

1. [¡Bienvenido a Androbot AI Suite!](#1-bienvenido-a-androbot-ai-suite)
2. [Puesta en Marcha Rápida (Primeros 5 Minutos)](#2-puesta-en-marcha-rápida-primeros-5-minutos)
3. [Recorrido Visual por el Dashboard "Pantalla Grande" (HDMI)](#3-recorrido-visual-por-el-dashboard-pantalla-grande-hdmi)
4. [Catálogo de Comandos de Voz por Escenario](#4-catálogo-de-comandos-de-voz-por-escenario)
5. [Tutoriales Paso a Paso (Guías How-To)](#5-tutoriales-paso-a-paso-guías-how-to)
   - Tutorial 1: Cómo controlar tu Smart TV por voz
   - Tutorial 2: Cómo revisar tu red LAN y medir la velocidad de Internet
   - Tutorial 3: Cómo usar Androbot sin conexión a Internet (Modo Offline)
6. [Preguntas Frecuentes del Usuario (FAQ) y Solución Rápida](#6-preguntas-frecuentes-del-usuario-faq-y-solución-rápida)

---

## 1. ¡BIENVENIDO A ANDROBOT AI SUITE!

**Androbot** es tu asistente inteligente autónomo para casa, taller o laboratorio. A diferencia de un asistente comercial cerrado (como Alexa o Google Home), Androbot:

* **No depende de Internet para tu red local:** Puede consultar los parámetros internos de hardware del Arduino (temperatura, CPU, RAM y almacenamiento), controlar tus Smart TVs, inspeccionar tu Wi-Fi y ejecutar temporizadores aunque se caiga el Internet.
* **Habla múltiples idiomas:** Traduce y pronuncia frases en español, inglés, japonés, coreano, ruso, francés y más usando voces nativas.
* **Monitorea tu Arduino y tu red en tiempo real:** Muestra en vivo temperatura CPU, carga, reloj MHz, RAM, disco eMMC, **Gestor de Tráfico**, **Radar LAN** y **Speedtest real** en Mbps.
* **Se conecta a tu monitor o tele:** Incluye una interfaz gráfica llamada *Pantalla Grande* (`:5001`) con telemetría en tiempo real, Spotify, clima, hora, temporizadores y Smart Home LAN.

---

## 2. PUESTA EN MARCHA RÁPIDA (PRIMEROS 5 MINUTOS)

### 🔌 Conexión de Periféricos al Arduino UNO Q
Antes de conectar la energía, asegúrate de tener conectados los siguientes cables:

```text
       [ Monitor o TV HDMI ]
                 | (Cable Micro-HDMI o USB-C Display)
                 v
       +--------------------+
       |   ARDUINO UNO Q    |
       +--------------------+
                 | (Hub USB-C)
                 +----> [ 🎙️ Micrófono USB ]
                 +----> [ 🔊 Bocina con conector USB o Jack 3.5mm ]
                 +----> [ ⚡ Cargador USB-C 5V @ 3A ]
```

1. **Conecta el HDMI** al monitor o pantalla de televisión.
2. **Conecta el Hub USB** con el micrófono y la bocina.
3. **Conecta la alimentación USB-C (5V @ 3A).**
4. **Espera el arranque automático:** Verás aparecer en pantalla el panel de Androbot en `http://127.0.0.1:5001` y la bocina dirá:  
   *"Androbot autónomo activado. Estoy escuchando."*

*(También puedes ejecutarlo en cualquier laptop Windows o Linux usando el micrófono y bocinas integrados con `python agente_androbot.py`.)*

---

## 3. RECORRIDO VISUAL POR EL DASHBOARD "PANTALLA GRANDE" (HDMI)

El sistema proyecta en el monitor HDMI (`http://127.0.0.1:5001`) un panel interactivo que puedes usar con pantalla táctil, mouse o voz:

```text
+-------------------------------------------------------------------------------+
|  🤖 ANDROBOT AI • ARDUINO UNO Q     [🏠 Smart Home LAN] [🌐 Tráfico] [🕒 14:32] |
+-----------------------+-------------------------------------------------------+
| 🎙️ AVATAR Y VOZ       | ⏱️ TEMPORIZADOR / 🎵 REPRODUCTOR SPOTIFY              |
| [ ESCUCHANDO... ]     | 🗣️ TÚ DIJISTE: "..."                                  |
|                       | 🤖 ANDROBOT IA: "..."                                 |
| 📊 TELEMETRÍA ARDUINO |                                                       |
| • Temp CPU:  48.5 °C  | ⚡ CONTROLES RÁPIDOS:                                 |
| • Carga CPU: 15 %     | [🌐 Tráfico & Speedtest] [🏠 Smart Home LAN]          |
| • RAM / ROM: 23%/28%  | [📊 Telemetría Arduino]  [🔥 Prueba de Estrés]        |
| • Salud:     97 %     | [🎵 Poner Música] [🌦️ Clima] [⏱️ Timer] [🌐 Traducir] |
| [✅ ÓPTIMO]           | [ Escribe una orden o pregunta...        ] [Enviar]   |
+-----------------------+-------------------------------------------------------+
```

* **Tarjeta de Voz y Avatar:** Muestra en tiempo real si está escuchando, procesando o hablando.
* **Telemetría del Arduino UNO Q:** Muestra temperatura interna CPU, gradiente térmico, carga CPU, reloj en MHz, memoria RAM, almacenamiento ROM/eMMC y estado de salud.
* **Gestor de Tráfico y Velocímetro:** Mide descarga, subida y latencia en Mbps y lista todos los dispositivos en tu red LAN.
* **Smart Home LAN:** Descubre y controla tus televisores, enchufes Kasa, PCs Wake-on-LAN y webhooks HTTP locales sin depender de la nube.
* **Reproductor Spotify:** Muestra la canción sonando y controles rápidos de reproducción.
* **Clima, Hora y Temporizador:** Muestra pronóstico exterior en vivo, reloj digital y cuenta regresiva con aviso sonoro.

---

## 4. CATÁLOGO DE COMANDOS DE VOZ POR ESCENARIO

> **💡 Consejo de uso:** Habla con naturalidad hacia el micrófono. Puedes anteponer *"Oye Androbot"* o *"Alexa"*, o decir la orden directamente.

### 📊 1. Telemetría del Arduino, Clima, Hora y Temporizadores
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Diagnóstico del sistema"* o *"Parámetros del Arduino"* | Lee temperatura interna CPU, carga, reloj MHz, RAM, ROM/eMMC y estado de salud operativa. |
| *"Inicia prueba de estrés"* | Ejecuta una prueba controlada de 15 s para validar respuesta térmica y carga de CPU en vivo. |
| *"Detener prueba"* | Detiene la prueba de estrés inmediatamente. |
| *"¿Cómo está el clima hoy?"* | Consulta temperatura exterior, humedad y pronóstico en tiempo real. |
| *"¿Qué hora es?"* | Anuncia la hora actual por voz. |
| *"Pon un temporizador de 3 minutos"* | Inicia una cuenta regresiva en pantalla con aviso sonoro al terminar. |
| *"Cancela el temporizador"* | Detiene la cuenta regresiva activa. |

---

### 🎵 2. Música en Spotify y Audio
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Reproduce Lamento Boliviano"* | Resuelve la pista exacta, abre Spotify y la reproduce de inmediato. |
| *"Pon música de Queen"* | Inicia la reproducción de Queen en Spotify. |
| *"Pausa la música"* / *"Reanudar música"* | Pausa o continúa la reproducción activa. |
| *"Siguiente canción"* / *"Canción anterior"* | Cambia de pista. |
| *"¿Qué canción está sonando?"* | Lee el tema y artista actual y te lo dice en voz alta. |
| *"Sube el volumen"* / *"Baja el volumen"* | Ajusta el volumen de la bocina. |

---

### 📡 3. Red Local y Speedtest
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"¿Quién está en mi red?"* o *"Checar tráfico"* | Abre el Monitor de Red / Radar LAN y anuncia cuántos equipos están conectados. |
| *"Estado de la red"* | Reporta la actividad actual RX/TX y los equipos visibles en tu red local. |
| *"Haz una prueba de velocidad"* o *"Speedtest"* | Mide tus Mbps reales de descarga, subida y latencia contra Cloudflare Edge. |
| *"Volver a Androbot"* | Cierra el modal abierto y regresa a la vista principal del Dashboard. |

---

### 📺 4. Smart TV, Domótica Local, Idiomas y Apps
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Smart home"* / *"Prende la tele"* | Abre el panel domótico y controla tu Smart TV (Google Cast, Roku, Samsung, LG). |
| *"Abre YouTube en la tele"* | Lanza YouTube directamente en el televisor. |
| *"Enciende mi computadora"* | Envía un paquete Wake-on-LAN para encender un equipo en la red. |
| *"¿Cómo se dice buenos días en japonés?"* | Traduce y pronuncia español + japonés con voz nativa. |
| *"Abre YouTube"* / *"Abre la calculadora"* | Abre aplicaciones o búsquedas en el equipo. |

---

## 5. TUTORIALES PASO A PASO (GUÍAS HOW-TO)

### 📺 Tutorial 1: Cómo controlar tu Smart TV por voz
1. Asegúrate de que tu Smart TV (Google TV, Chromecast, Roku, Samsung o LG) esté conectada a la **misma red Wi-Fi** que Androbot.
2. Haz clic en **🏠 Smart Home LAN** en el Dashboard.
3. Presiona **🔍 Buscar TVs / IoT / PCs**: Androbot descubrirá los equipos en tu red local.
4. Usa los botones en pantalla o di: *"Oye Androbot, abre YouTube en la tele"*.

---

### 📡 Tutorial 2: Cómo revisar tu red LAN y medir la velocidad de Internet
1. Haz clic en **🌐 Tráfico / Speedtest** en el Dashboard (o di *"¿Quién está en mi red?"*).
2. En el modal verás en tiempo real la gráfica de tráfico RX/TX, la lista de dispositivos conectados en tu LAN con su fabricante y un botón para hacer ping individual a cualquier equipo.
3. Pulsa **🚀 Iniciar Speedtest Real** (o di *"Haz una prueba de velocidad"*) para medir descarga, subida en Mbps, ping y jitter en el velocímetro animado.

---

### 🌐 Tutorial 3: Cómo usar Androbot sin conexión a Internet (Modo Offline)
Si cae el enlace de Internet:
1. **Androbot NO se bloquea:** Sigue funcionando en tu red local.
2. Permanecen activos el **Dashboard `:5001`**, el **Monitor de Tráfico**, el **Radar LAN**, la **Domótica LAN** (Smart TVs, Kasa, Wake-on-LAN), los **temporizadores**, la **hora** y la **síntesis de voz offline (`espeak-ng`)**.
3. Solo las consultas en la nube (Groq LLM/Whisper, clima `wttr.in` y Speedtest) quedan en pausa hasta recuperar Internet.

---

## 6. PREGUNTAS FRECUENTES (FAQ) Y SOLUCIÓN RÁPIDA

### ❓ ¿Por qué no me escucha o tarda en responder?
* **Causa:** Volumen bajo del micrófono USB o ruido ambiente excesivo en el salón.
* **Solución:** Habla entre 30 cm y 1.5 m del micrófono, o arranca en modo teclado (`python3 agente_androbot.py --teclado`) y escribe tus órdenes desde el Dashboard web.

### ❓ ¿Cómo puedo ver el panel de control desde mi celular o laptop?
* **Solución:** Abre el navegador de cualquier equipo en el mismo Wi-Fi y entra a `http://<IP_DE_ANDROBOT>:5001` (por ejemplo `http://192.168.1.68:5001`).

### ❓ ¿Cómo apagar el Arduino UNO Q de forma segura?
* Ejecuta en la terminal `sudo poweroff` y espera a que la pantalla se apague antes de desconectar el cable USB-C.
