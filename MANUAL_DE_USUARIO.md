# 📖 MANUAL DE USUARIO Y GUÍAS DE OPERACIÓN — ANDROBOT AI SUITE
## Guía de Puesta en Marcha, Uso de Pantalla Grande, Comandos de Voz, Tutoriales y Preguntas Frecuentes

---

**Producto:** Androbot AI Autonomous Suite  
**Dirigido a:** Usuarios Finales, Operadores, Demostradores y Evaluadores  
**Versión:** 2.0 — Guía Oficial de Usuario  

---

## 📑 ÍNDICE DEL MANUAL

1. [¡Bienvenido a Androbot AI Suite!](#1-bienvenido-a-androbot-ai-suite)
2. [Puesta en Marcha Rápida (Primeros 5 Minutos)](#2-puesta-en-marcha-rápida-primeros-5-minutos)
3. [Recorrido Visual por el Dashboard "Pantalla Grande" (HDMI)](#3-recorrido-visual-por-el-dashboard-pantalla-grande-hdmi)
4. [Catálogo de Comandos de Voz por Escenario](#4-catálogo-de-comandos-de-voz-por-escenario)
5. [Tutoriales Paso a Paso (Guías How-To)](#5-tutoriales-paso-a-paso-guías-how-to)
   - Tutorial 1: Cómo controlar tu Smart TV por voz
   - Tutorial 2: Qué hacer ante una Alarma Roja del Modo Centinela
   - Tutorial 3: Cómo usar Androbot sin conexión a Internet (Modo Offline)
6. [Preguntas Frecuentes del Usuario (FAQ) y Solución Rápida](#6-preguntas-frecuentes-del-usuario-faq-y-solución-rápida)

---

## 1. ¡BIENVENIDO A ANDROBOT AI SUITE!

**Androbot** es tu asistente inteligente autónomo para casa, taller o laboratorio. A diferencia de un asistente comercial cerrado (como Alexa o Google Home), Androbot:

* **No depende de Internet para tu red local:** Puede controlar tus Smart TVs, vigilar tu red Wi-Fi, medir telemetría interna y ejecutar temporizadores aunque se caiga el Internet.
* **Habla múltiples idiomas:** Traduce y pronuncia frases en español, inglés, japonés, coreano, ruso, francés y más usando voces nativas.
* **Es un guardián de tu red:** Cuenta con el **Modo Centinela**, un sistema de ciberseguridad que vigila las 24 horas que nadie escanee ni ataque tus dispositivos.
* **Se conecta a tu monitor o tele:** Incluye una interfaz gráfica llamada *Pantalla Grande* (`:5001`) que muestra en vivo la música de Spotify, el clima, el velocímetro de Internet y la salud Edge AI del sistema.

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
|  🤖 ANDROBOT AI • ARDUINO UNO Q     [🛡️ Centinela ON] [🌐 Tráfico] [🕒 14:32] |
+-----------------------+-------------------------------------------------------+
| 🎙️ AVATAR Y VOZ       | ⏱️ TEMPORIZADOR / 🎵 REPRODUCTOR SPOTIFY              |
| [ ESCUCHANDO... ]     | 🗣️ TÚ DIJISTE: "..."                                  |
|                       | 🤖 ANDROBOT IA: "..."                                 |
| ⚡ TELEMETRÍA EDGE AI |                                                       |
| • Temp CPU:  48.2 °C  | ⚡ CONTROLES RÁPIDOS:                                 |
| • Carga CPU: 12 %     | [🌐 Tráfico/Speedtest] [🛡️ Centinela & Smart Home]   |
| • RAM / ROM: 23%/28%  | [📊 Diagnóstico Edge]  [🔥 Prueba de Estrés]         |
| • Salud:     98 %     | [🎵 Poner Música] [🌦️ Clima] [⏱️ Timer] [🌐 Traducir] |
| [✅ ÓPTIMO]           | [ Escribe una orden o pregunta...        ] [Enviar]   |
+-----------------------+-------------------------------------------------------+
```

* **Tarjeta de Voz y Avatar:** Muestra en tiempo real si está escuchando, procesando o hablando.
* **Telemetría Edge AI:** Muestra la temperatura interna del procesador, carga CPU, RAM, disco y dictamen predictivo.
* **Gestor de Tráfico y Velocímetro:** Mide descarga, subida y latencia en Mbps y lista todos los dispositivos en tu red LAN.
* **Centinela & Smart Home:** Controla la vigilancia IDS de red y tus televisores/enchufes/PCs locales.
* **Reproductor Spotify:** Muestra la canción sonando y controles rápidos de reproducción.

---

## 4. CATÁLOGO DE COMANDOS DE VOZ POR ESCENARIO

> **💡 Consejo de uso:** Habla con naturalidad hacia el micrófono. Puedes anteponer *"Oye Androbot"* o *"Alexa"*, o decir la orden directamente.

### 🧠 1. Edge AI, Clima, Hora y Temporizadores
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Diagnóstico del sistema"* | Revisa temperatura interna CPU, carga, RAM, disco y salud predictiva. |
| *"Inicia prueba de estrés"* | Ejecuta una prueba controlada de 15 s para demostrar alerta térmica Edge AI. |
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

### 🛡️ 3. Ciberseguridad y Red Local
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"¿Quién está en mi red?"* o *"Checar tráfico"* | Abre el radar LAN y anuncia cuántos equipos están conectados. |
| *"Haz una prueba de velocidad"* o *"Speedtest"* | Mide tus Mbps reales de descarga, subida y latencia. |
| *"Activar modo centinela"* / *"Pausar centinela"* | Enciende o pausa la vigilancia contra ataques e intrusos. |
| *"Simular intruso"* o *"Probar alarma"* | Activa la sirena de prueba y la barra roja de emergencia. |
| *"Silenciar alarma"* o *"Confirmar alerta"* | Apaga la sirena y limpia la alerta roja. |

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
2. Haz clic en **🛡️ Centinela & Smart Home** en el Dashboard.
3. Presiona **🔍 Buscar TVs / IoT / PCs**: Androbot descubrirá los equipos en tu red local.
4. Usa los botones en pantalla o di: *"Oye Androbot, abre YouTube en la tele"*.

---

### 🚨 Tutorial 2: Qué hacer ante una Alarma Roja del Modo Centinela
1. Si alguien en tu red ejecuta un escaneo de puertos (Nmap), fuerza bruta SSH o inundación DoS, aparecerá la **barra roja de emergencia** en pantalla y sonará la sirena bitonal por la bocina.
2. En el banner verás la **dirección IP atacante**, la dirección MAC y el tipo de amenaza.
3. Para silenciar la alarma:
   * Di en voz alta: *"Silenciar alarma"* o *"Confirmar alerta"*.
   * O haz clic en **🔕 Silenciar** en la barra superior.

---

### 🌐 Tutorial 3: Cómo usar Androbot sin conexión a Internet (Modo Offline)
Si cae el enlace de Internet:
1. **Androbot NO se bloquea:** Sigue funcionando en tu red local.
2. Permanecen activos el **Dashboard `:5001`**, la **Telemetría Edge AI**, el **Radar LAN**, el **Modo Centinela**, la **Domótica LAN** (Smart TVs, Kasa, Wake-on-LAN), los **temporizadores**, la **hora** y la **síntesis de voz offline (`espeak-ng`)**.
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
