# 📖 MANUAL DE USUARIO Y GUÍAS DE OPERACIÓN — ANDROBOT AI SUITE
## Guía de Puesta en Marcha, Uso de Pantalla Grande, Comandos de Voz, Tutoriales y Preguntas Frecuentes

---

**Producto:** Androbot AI Autonomous Suite v5.0  
**Dirigido a:** Usuarios Finales, Operadores, Demostradores y Evaluadores  
**Versión:** 1.0 — Guía Oficial de Usuario  

---

## 📑 ÍNDICE DEL MANUAL

1. [¡Bienvenido a Androbot AI Suite!](#1-bienvenido-a-androbot-ai-suite)
2. [Puesta en Marcha Rápida (Primeros 5 Minutos)](#2-puesta-en-marcha-rápida-primeros-5-minutos)
3. [Recorrido Visual por el Dashboard "Pantalla Grande" (HDMI)](#3-recorrido-visual-por-el-dashboard-pantalla-grande-hdmi)
4. [Catálogo de Comandos de Voz por Escenario](#4-catálogo-de-comandos-de-voz-por-escenario)
5. [Tutoriales Paso a Paso (Guías How-To)](#5-tutoriales-paso-a-paso-guías-how-to)
   - Tutorial 1: Cómo vincular tu Telegram para recibir fotos y alertas en el celular
   - Tutorial 2: Cómo controlar tu Smart TV por voz
   - Tutorial 3: Qué hacer ante una Alarma Roja del Modo Centinela
   - Tutorial 4: Cómo usar Androbot sin conexión a Internet (Modo Offline)
6. [Preguntas Frecuentes del Usuario (FAQ) y Solución Rápida](#6-preguntas-frecuentes-del-usuario-faq-y-solución-rápida)

---

## 1. ¡BIENVENIDO A ANDROBOT AI SUITE!

**Androbot** es tu asistente físico e inteligente para la casa, taller o laboratorio. A diferencia de un asistente común (como Alexa o Google Home), Androbot:

* **No depende de Internet para todo:** Puede prender luces, medir la temperatura, controlar tus pantallas de TV y vigilar tu red aunque se caiga el Internet.
* **Tiene ojos:** Con su cámara USB puede ver lo que tienes en la mano, describir objetos y leer documentos en tiempo real.
* **Es un guardián de tu red:** Cuenta con el **Modo Centinela**, un sistema de ciberseguridad que vigila las 24 horas que nadie espíe tu red Wi-Fi ni intente hackear tus dispositivos.
* **Se conecta a tu monitor o tele:** Incluye una interfaz gráfica llamada *Pantalla Grande* que muestra en vivo la música de Spotify, el clima, velocímetro de Internet y el estado de tus circuitos.

---

## 2. PUESTA EN MARCHA RÁPIDA (PRIMEROS 5 MINUTOS)

### 🔌 Conexión de Periféricos al Arduino UNO Q
Antes de conectar la energía, asegúrate de tener conectados los siguientes cables:

```text
       [ Monitor o TV HDMI ]
                 | (Cable Micro-HDMI o USB-C Display)
                 v
       +--------------------+
       |   ARDUINO UNO Q    | <--- [ Sensor DHT11 / LEDs en pines 10, 11 ]
       +--------------------+
                 | (Hub USB-C)
                 +----> [ 🎙️ Micrófono USB ]
                 +----> [ 🔊 Bocina con conector USB o Jack 3.5mm ]
                 +----> [ 📷 Cámara Web USB ]
                 +----> [ ⚡ Cargador USB-C 5V @ 3A ]
```

1. **Conecta el HDMI** al monitor o pantalla de televisión.
2. **Conecta el Hub USB** con el micrófono, la bocina y la cámara web.
3. **Conecta la alimentación USB-C (5V @ 3A).**
4. **Espera el arranque automático:** En unos 30 segundos verás aparecer en la pantalla el panel con estilo Cyberpunk y la bocina dirá:  
   *"Androbot UNO Q Autónomo listo en Pantalla Grande"*.

---

## 3. RECORRIDO VISUAL POR EL DASHBOARD "PANTALLA GRANDE" (HDMI)

El sistema proyecta en el monitor HDMI (puerto `http://127.0.0.1:5001`) un panel interactivo que puedes tocar en pantallas táctiles o navegar con mouse:

```
+-------------------------------------------------------------------------------+
|  🤖 ANDROBOT AI SUITE                     [ 🟢 Conectado ] [ 🕒 14:32:05 ]   |
+-----------------------+-------------------------------+-----------------------+
| 🎙️ ESTADO DE VOZ     | 💡 CONTROL DE HARDWARE        | 🛡️ MODO CENTINELA     |
| [ ESCUCHANDO... ]     | • LED Rojo:   [ ENCENDER ]    | Estado: ACTIVO        |
| Usuario: "..."        | • LED Azul:   [ APAGAR ]      | Amenazas: 0           |
| Androbot: "..."       | • Modo:       [ PATRULLA ]    | [ PROBAR ALARMA ]     |
+-----------------------+-------------------------------+-----------------------+
| 🚀 VELOCÍMETRO RED    | 📡 RADAR DE EQUIPOS WI-FI     | 🌡️ TELEMETRÍA EDGE AI |
|       ( ( 85 ) )      | • 192.168.1.55 (Smart TV LG)  | Temp CPU:   48.2 °C   |
|         Mbps          | • 192.168.1.72 (Google Pixel) | Carga CPU:  12 %      |
| [ INICIAR SPEEDTEST ] | • 192.168.1.1  (Router Wi-Fi) | Salud Sistema: 98%    |
+-----------------------+-------------------------------+-----------------------+
| 🎵 SPOTIFY DESKTOP    | 🌤️ CLIMA Y AMBIENTE           | 📸 VISTA DE CÁMARA    |
| 🟢 "Lamento Boliviano"| Villa Guerrero: 22°C Soleado  | [ FOTOGRAMA EN VIVO ] |
| [⏮️]  [⏯️]  [⏭️]       | Sensor Local:   23.5°C (DHT11)| [ ENVIAR A TELEGRAM ] |
+-----------------------+-------------------------------+-----------------------+
```

* **Tarjeta de Voz:** Te muestra lo que el micrófono escuchó y la respuesta que está diciendo Androbot.
* **Luces y Circuitos:** Botones para encender y apagar los focos de tu protoboard o activar los estrobos de patrulla.
* **Velocímetro de Red:** Mide en tiempo real la velocidad real de tu internet en megabits por segundo (Mbps).
* **Radar LAN:** Lista todos los teléfonos, televisiones y computadoras que están conectados a tu misma red.
* **Modo Centinela:** Te avisa al instante si alguien intenta hackear o escanear tu red.
* **Reproductor Spotify:** Muestra la canción sonando, carátula y botones de pausa o salto.

---

## 4. CATÁLOGO DE COMANDOS DE VOZ POR ESCENARIO

> **💡 Consejo de uso:** No necesitas gritar ni decir frases robóticas. Simplemente habla con naturalidad hacia el micrófono USB. Androbot sabe cuándo terminas de hablar y responderá al instante.

### 💡 1. Luces y Circuitos Físicos
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Prende el foco rojo"* / *"Apaga el rojo"* | Enciende o apaga el LED del Pin 10 en la protoboard. |
| *"Prende el foco azul"* / *"Apaga el azul"* | Enciende o apaga el LED del Pin 11. |
| *"Prende todas las luces"* / *"Apagar todo"* | Enciende o apaga simultáneamente todos los LEDs. |
| *"Activa modo policía"* o *"Modo patrulla"* | Los focos rojo y azul parpadean alternadamente como sirena. |
| *"Modo parpadeo"* | Todos los focos parpadean al mismo tiempo. |
| *"¿Qué temperatura hay?"* | Lee el sensor DHT11/LM35 y te dice los grados exactos. |
| *"Mensaje en pantalla [tu texto]"* | Escribe tu mensaje en la pantalla LCD pequeña con carrusel. |
| *"Apaga la pantalla LCD"* | Apaga la luz de fondo de la pantalla LCD para no molestar de noche. |

---

### 🎵 2. Música en Spotify y Audio
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Reproduce Lamento Boliviano"* | Busca la canción exacta, abre Spotify y la reproduce de inmediato. |
| *"Pon música de Queen"* | Inicia la reproducción de los éxitos de Queen. |
| *"Pausa la música"* / *"Reanudar música"* | Pausa o continúa la reproducción activa. |
| *"Siguiente canción"* / *"Canción anterior"* | Salta a la siguiente pista de tu lista. |
| *"¿Qué canción está sonando?"* | Lee el nombre del tema y el artista y te lo dice en voz alta. |
| *"Sube el volumen"* / *"Baja el volumen"* | Ajusta el volumen de la bocina USB. |

---

### 🛡️ 3. Ciberseguridad y Red Local
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"¿Quién está en mi red?"* o *"Checar tráfico"* | Abre el radar en pantalla y te dice cuántos equipos están conectados. |
| *"Haz una prueba de velocidad"* o *"Speedtest"* | Mueve la aguja del velocímetro y mide tus Mbps reales de descarga. |
| *"Activar modo centinela"* | Enciende la vigilancia contra ataques e intrusos. |
| *"Simular intruso"* o *"Probar alarma"* | Hace sonar la alarma de demostración y pone la pantalla en rojo. |
| *"Silenciar alarma"* o *"Confirmar alerta"* | Apaga la sirena de intruso y restablece la pantalla. |
| *"Diagnóstico del sistema"* | Revisa la temperatura y salud del procesador de la placa. |
| *"Inicia prueba de estrés"* | Pone la CPU a trabajar al máximo durante 15 segundos para medir su salud. |

---

### 👁️ 4. Visión Artificial y Cámara
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"¿Qué ves?"* o *"¿Qué tengo en la mano?"* | La cámara toma una foto y la inteligencia artificial te describe el objeto. |
| *"Lee este texto"* | Enfoca una hoja o letrero y Androbot te leerá en voz alta lo que dice. |
| *"Manda foto a Telegram"* | Toma una foto con la cámara y te la manda directo al chat de Telegram. |

---

### 📺 5. Smart TV y Domótica en Casa
| Lo que puedes decir | Lo que hace Androbot |
| :--- | :--- |
| *"Prende la tele"* / *"Apaga la tele"* | Enciende o apaga tu Smart TV (Chromecast, Google TV o Roku). |
| *"Abre YouTube en la tele"* | Abre la aplicación de YouTube directamente en la televisión. |
| *"¿Cómo está el clima hoy?"* | Te dice la temperatura exterior y pronóstico del día. |
| *"Pon un temporizador de 3 minutos"* | Inicia una cuenta regresiva con aviso sonoro al terminar. |

---

## 5. TUTORIALES PASO A PASO (GUÍAS HOW-TO)

### 📲 Tutorial 1: Cómo vincular tu bot de Telegram para recibir fotos y alertas
1. En tu teléfono, abre Telegram y busca al bot oficial `@BotFather`.
2. Escribe `/newbot`, dale un nombre a tu bot y copia el **Token** que te entregue (ej. `712345678:AAH...`).
3. Busca tu nuevo bot en Telegram y presiona el botón **Iniciar** o escribe `/start`.
4. En tu monitor HDMI de Androbot, haz clic en el botón **⚙️ Configuración / Telegram** (o entra desde tu laptop a `http://192.168.1.XX:5001`).
5. Pega el Token y presiona **Autodetectar Chat ID**. Androbot detectará tu cuenta automáticamente.
6. Presiona **Guardar**. ¡Listo! A partir de ahora, cada vez que digas *"manda foto a Telegram"* o se detecte un intruso, recibirás la alerta al instante en tu celular.

---

### 📺 Tutorial 2: Cómo controlar tu Smart TV por voz
1. Asegúrate de que tu Smart TV (con Google TV, Chromecast o Roku) esté conectada a la **misma red Wi-Fi** que el Arduino UNO Q.
2. Abre el panel de Androbot en la pantalla y haz clic en **🏠 Smart Home LAN**.
3. Presiona **Escanear Red**: Androbot encontrará la dirección IP de tu pantalla automáticamente.
4. Asígnale el nombre *"tele"* o *"pantalla sala"* y presiona Guardar.
5. ¡Listo! Ya puedes decir: *"Oye Androbot, abre YouTube en la tele"* y el televisor abrirá la aplicación al segundo.

---

### 🚨 Tutorial 3: Qué hacer ante una Alarma Roja del Modo Centinela
1. Si alguien en tu red ejecuta un escaneo hostil de puertos o intenta interceptar tu conexión Wi-Fi, la pantalla de Androbot se tornará **completamente roja**, parpadeará el símbolo de advertencia y sonará una sirena por la bocina.
2. En la pantalla verás la **dirección IP del atacante** y el tipo de amenaza (ejemplo: `ARP Spoofing` o `Escaneo Nmap`).
3. Si tienes Telegram configurado, recibirás de inmediato un mensaje en tu celular con la hora y los datos del intruso.
4. Para silenciar la alarma una vez que viste el mensaje:
   * Di en voz alta: *"Silenciar alarma"* o *"Confirmar alerta"*.
   * O bien, haz clic en el botón verde **Silenciar Alarma** en la pantalla.

---

### 🌐 Tutorial 4: Cómo usar Androbot sin conexión a Internet (Modo Offline)
Si tu proveedor de Internet falla o se corta el cable de red:
1. **Androbot NO se bloquea:** Seguirá funcionando de forma autónoma.
2. Todas estas funciones se mantienen **100% activas**:
   * Prender y apagar focos y circuitos físicos.
   * Modos policía y parpadeo de LEDs.
   * Lectura de sensores de temperatura (DHT11 y LM35).
   * Reloj y carrusel de mensajes en la pantalla LCD.
   * Modo Centinela (seguirá vigilando tu red local y sonando la alarma ante intrusos).
   * Control local de la Smart TV y enchufes Kasa.
3. Lo único que entrará en pausa hasta que regrese el Internet son las consultas de inteligencia artificial en la nube. Androbot te avisará amablemente con su voz local: *"Modo local activo: funciones ciberfísicas operativas"*.

---

## 6. PREGUNTAS FRECUENTES (FAQ) Y SOLUCIÓN RÁPIDA

### ❓ ¿Por qué no me escucha o tarda en responder?
* **Causa:** El micrófono USB puede tener el volumen de captura muy bajo o hay ruido ambiental excesivo.
* **Solución:** Habla a una distancia de entre 30 cm y 1.5 metros del micrófono. Si conectaste el micrófono después de encender la placa, reinicia el sistema diciendo *"reiniciar sistema"* o ejecuta `sudo systemctl restart androbot.service`.

### ❓ ¿Por qué la pantalla LCD 16x2 muestra cuadros negros o está en blanco?
* **Causa:** El potenciómetro de contraste del módulo I2C posterior necesita ajuste.
* **Solución:** Con un desarmador pequeño, gira suavemente el tornillo azul que está detrás de la pantalla LCD hasta que las letras blancas resalten con claridad sobre el fondo azul.

### ❓ ¿Cómo puedo ver el panel de control desde mi celular o laptop?
* **Solución:** Abre el navegador de tu teléfono o computadora (conectado al mismo Wi-Fi) y escribe en la barra de direcciones la IP de tu placa con el puerto 5001. Ejemplo:  
  `http://192.168.1.68:5001`

### ❓ ¿Cómo apagar el sistema de forma segura?
* Di en voz alta: *"Apagar el sistema"* o ejecuta en la terminal:
  ```bash
  sudo poweroff
  ```
* Espera a que la pantalla se apague por completo antes de desconectar el cable de corriente USB-C.
