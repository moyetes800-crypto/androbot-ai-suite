# 📋 DOCUMENTACIÓN FUNCIONAL Y DE ESPECIFICACIONES — ANDROBOT AI SUITE
## Requisitos del Sistema, Reglas de Negocio, Flujos de Trabajo y Casos de Uso

---

**Proyecto:** Androbot AI Autonomous Suite v5.0  
**Clasificación:** Sistema Ciberfísico Autónomo con Borde de Red (CPS / Edge AI)  
**Destinatarios:** Diseñadores de Producto, Analistas Funcionales, Jurado Evaluador y Clientes  
**Versión del Documento:** 1.0 — Especificación Funcional Completa  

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
Los asistentes comerciales convencionales (Amazon Alexa, Google Home) sufren de **ceguera ciberfísica** (no controlan circuitos ni sensores en tiempo real), **dependencia absoluta de la nube** (quedan inoperantes sin Internet) y **ausencia total de ciberseguridad** (son pasivos ante ataques en la red donde operan).

**Androbot AI Suite** resuelve esta problemática actuando como una **estación autónoma ciberfísica 5-en-1** que combina:
1. Interacción natural por voz y síntesis auditiva en tiempo real.
2. Control y monitoreo físico determinista mediante hardware y sensores.
3. Auditoría activa y detección de intrusiones en la red local (IDS).
4. Visión artificial multimodal mediante cámara de hardware.
5. Domótica local sin nubes propietarias y centro multimedia inteligente.

---

## 2. MATRIZ DE REQUISITOS FUNCIONALES (RF)

| ID | Módulo | Descripción del Requisito Funcional | Prioridad |
| :--- | :--- | :--- | :---: |
| **RF-01** | Voz / IA | El sistema debe escuchar continuamente el ambiente y detectar el cese de habla mediante detección de actividad de voz (VAD) sin exigir botones físicos. | **Alta** |
| **RF-02** | Voz / IA | El sistema debe transcribir audio a texto en español y razonar la intención del usuario utilizando modelos de lenguaje de gran escala (LLM). | **Alta** |
| **RF-03** | Voz / IA | El sistema debe sintetizar respuestas auditivas fluidas en español mediante un motor de texto a voz (TTS) con salida por altavoz USB. | **Alta** |
| **RF-04** | Hardware | El sistema debe encender, apagar o conmutar LEDs conectados a pines digitales (D10, D11, D13) ante órdenes verbales o comandos web. | **Alta** |
| **RF-05** | Hardware | El sistema debe ejecutar patrones lumínicos continuos no bloqueantes: *Modo Policía* (estrobos 70 ms) y *Modo Parpadeo* (400 ms). | **Media** |
| **RF-06** | Hardware | El sistema debe muestrear periódicamente la temperatura ambiente mediante sensor digital DHT11 o analógico LM35 y verbalizar el resultado. | **Alta** |
| **RF-07** | Hardware | El sistema debe sincronizar un reloj en tiempo real y mostrarlo continuamente en la Línea 1 de un display LCD 16x2 I2C. | **Media** |
| **RF-08** | Hardware | El sistema debe proyectar mensajes de texto en la Línea 2 del display LCD mediante carrusel dinámico desplazable para textos largos. | **Media** |
| **RF-09** | Ciberseguridad| El sistema debe inspeccionar pasivamente la red local (/24) y catalogar todos los dispositivos conectados mediante IP, MAC y fabricante (OUI). | **Alta** |
| **RF-10** | Ciberseguridad| El sistema debe detectar ataques de suplantación ARP (*ARP Spoofing/MITM*) al verificar discrepancias en la dirección física del Gateway. | **Alta** |
| **RF-11** | Ciberseguridad| El sistema debe detectar patrones de escaneo de puertos (*Nmap Port Scan*) cuando una IP abre $\ge 4$ puertos en $< 2\text{ s}$. | **Alta** |
| **RF-12** | Ciberseguridad| El sistema debe detectar intentos de fuerza bruta SSH (puerto 22) y ataques de denegación de servicio (*SYN Flood* en estado `SYN_RECV`). | **Alta** |
| **RF-13** | Ciberseguridad| Ante una intrusión detectada, el sistema debe activar alarma auditiva, teñir la pantalla en rojo y despachar notificación con evidencia. | **Alta** |
| **RF-14** | Red | El sistema debe ejecutar pruebas de velocidad (*Speedtest*) en tiempo real, midiendo bajada/subida en Mbps y latencia/jitter con Cloudflare Edge. | **Media** |
| **RF-15** | Visión | El sistema debe capturar fotogramas instantáneos desde cámara USB mediante driver V4L2 y enviarlos a un modelo de visión multimodal. | **Alta** |
| **RF-16** | Domótica | El sistema debe descubrir y encender/apagar pantallas Smart TV mediante Google Cast V2 (TLS :8009) y Roku ECP (REST :8060). | **Media** |
| **RF-17** | Domótica | El sistema debe lanzar aplicaciones de streaming (YouTube) directamente en Smart TVs por protocolo de red local sin salir a Internet. | **Media** |
| **RF-18** | Multimedia | El sistema debe resolver títulos de canciones a pistas exactas de Spotify e iniciar la reproducción en el cliente nativo de escritorio. | **Media** |
| **RF-19** | Pantalla HDMI | El sistema debe servir un dashboard interactivo a 60 FPS en el puerto `:5001` con velocímetro Canvas, gráficas de tráfico SVG y telemetría. | **Alta** |
| **RF-20** | Notificaciones| El sistema debe vincular un bot de Telegram para remitir diagnósticos de salud, alertas de intrusión y capturas de cámara al usuario remoto. | **Media** |

---

## 3. MATRIZ DE REQUISITOS NO FUNCIONALES (RNF)

| ID | Criterio | Especificación del Requisito No Funcional | Métrica de Aceptación |
| :--- | :--- | :--- | :--- |
| **RNF-01** | **Latencia Acústica** | El tiempo transcurrido entre el silencio final del usuario y la respuesta verbal inicial debe ser mínimo. | Latencia total $\le 1.2\text{ s}$. |
| **RNF-02** | **Tiempo Real Hardware**| La conmutación de pines y actualización de estados físicos por el microcontrolador debe ser determinista. | Latencia MCU $< 1.0\text{ ms}$. |
| **RNF-03** | **Eficiencia de CPU** | La captura de video por hardware V4L2 no debe degradar el procesador principal ARM64. | Consumo de CPU $\le 2.0\%$. |
| **RNF-04** | **Autonomía Offline** | Ante caída de Internet (*Degradación Elegante*), el control físico, LCD, sensores, IDS y domótica deben operar al 100%. | $0\%$ bloqueo de funciones locales. |
| **RNF-05** | **Consumo de Memoria** | La interfaz gráfica servida por HTTP no debe requerir frameworks externos pesados (React, Angular). | Memoria RAM navegador $\le 25\text{ MB}$. |
| **RNF-06** | **Seguridad de Secretos**| Las llaves de API y credenciales de Telegram jamás deben exponerse en el código ni en la UI web. | Enmascaramiento completo y lectura `.env`. |
| **RNF-07** | **Persistencia** | Los cambios de configuración (activación de IDS, tokens, Smart Home) deben guardarse permanentemente. | Escritura atómica en `config_suite_unoq.json`.|
| **RNF-08** | **Disponibilidad** | El servicio debe auto-recuperarse y reanudarse automáticamente ante caídas imprevistas o reinicios de energía. | Servicio Systemd con `Restart=always` (4 s). |
| **RNF-09** | **Consumo Eléctrico** | El consumo global del sistema ciberfísico en carga máxima no debe sobrepasar los límites de alimentación USB-C. | Potencia total $\le 11.4\text{ W}$ (5V @ 2.28A pico). |
| **RNF-10** | **Compatibilidad Web** | El panel de control debe visualizarse de forma reactiva en cualquier resolución desde 720p hasta 4K. | CSS Grid / Flexbox 100% responsivo. |

---

## 4. REGLAS DE NEGOCIO DEL SISTEMA (RN)

* **RN-01 (Prioridad de Salida Auditiva):** Una alerta de intrusión del Modo Centinela tiene máxima prioridad sobre la música o respuestas conversacionales ordinarias. Si suena música en Spotify y se detecta una intrusión, la música debe pausarse automáticamente para emitir la sirena y el mensaje de alarma.
* **RN-02 (Degradación Elegante por Conectividad WAN):** La ausencia de enlace a Internet no inhabilita el sistema. Si el servicio de nube de IA no responde, el sistema emitirá síntesis de voz local mediante `espeak-ng` informando: *"Modo local activo: funciones físicas y de red operativas"*.
* **RN-03 (Límite Térmico de Prueba de Estrés):** La función de prueba de estrés térmico de la CPU para diagnóstico predictivo no puede exceder bajo ninguna circunstancia los **15 segundos continuos**, evitando degradación o estrangulamiento térmico (*thermal throttling*) del silicio.
* **RN-04 (Filtrado Anti-Falsos Positivos de Red):** La incorporación de un nuevo dispositivo móvil a la red Wi-Fi no debe generar alarma sonora a menos que presente patrones de escaneo de puertos, intente suplantar la dirección IP del Gateway o figure en la lista de vigilancia manual (*Watchlist*).
* **RN-05 (Saturación de Speedtest):** Las pruebas de velocidad concurrentes contra Cloudflare Edge se limitan a un intervalo de saturación fijo de $4.2\text{ s}$ para evitar consumir la cuota de datos del usuario o congestionar la LAN innecesariamente.
* **RN-06 (Aislamiento de Privilegios de Proceso):** El proceso no se ejecuta como usuario `root`. Opera bajo el usuario del sistema `arduino`, limitando el acceso a llamadas privilegiadas mediante configuraciones controladas en `sudoers`.
* **RN-07 (Exclusión Mutua de Instancia Única):** No se permite la ejecución concurrente de múltiples instancias de `agente_androbot.py`. Se valida un cerrojo exclusivo por archivo (`flock`) en `/tmp/androbot_unoq_single.lock`.
* **RN-08 (Confirmación de Silenciamiento):** Una vez disparada una alarma de intrusión, la sirena sonora permanecerá activa hasta que el usuario emita la orden expresa *"silenciar alarma"* por voz o presione el botón respectivo en el panel web.

---

## 5. ESPECIFICACIÓN DETALLADA DE CASOS DE USO (CU)

```mermaid
graph LR
    User((Usuario))
    Attacker((Atacante de Red))
    System[🤖 Androbot AI Suite]

    User --> CU01[CU-01: Control Físico y Sensores por Voz]
    User --> CU03[CU-03: Reconocimiento Visual Multimodal]
    User --> CU04[CU-04: Reproducción Musical en Spotify]
    User --> CU05[CU-05: Auditoría LAN y Speedtest]
    User --> CU06[CU-06: Automatización Domótica Local]
    User --> CU07[CU-07: Diagnóstico Predictivo de CPU]
    
    Attacker --> CU02[CU-02: Detección y Alerta de Intrusión]
    CU02 --> CU08[CU-08: Notificación Forense a Telegram]
    CU03 --> CU08
```

---

### CU-01: Control de Actuadores y Lectura Ambiental por Voz
* **Actor Primario:** Usuario.
* **Precondiciones:** Placa encendida, micrófono USB operativo y microcontrolador sincronizado por RPC/Serial.
* **Disparador:** El usuario pronuncia una orden (ej. *"Prende el foco rojo y dime la temperatura"*).
* **Flujo Principal:**
  1. El módulo VAD detecta la señal acústica y acumula el buffer PCM.
  2. Tras 850 ms de silencio, se despacha el audio al transcriptor Whisper.
  3. El modelo LLM procesa el texto, identifica las intenciones (`ROJO_ON`, `GET_TEMP`) y genera la respuesta.
  4. El backend transmite la trama RPC `ROJO_ON` al microcontrolador.
  5. El microcontrolador conmuta el pin D10 a nivel alto (`HIGH`) y actualiza el LCD I2C.
  6. El microcontrolador lee la sonda DHT11/LM35 y retorna la temperatura (ej. `23.5 °C`).
  7. El sintetizador de voz verbaliza: *"Encendiendo foco rojo. La temperatura actual es de 23.5 grados"*.
* **Flujos Alternativos:**
  * *4a. Falla de conexión con microcontrolador:* El sistema avisa por voz: *"No pude comunicarme con los circuitos físicos, revisa el cable de conexión"*.
* **Postcondiciones:** El LED rojo queda energizado y la telemetría térmica se proyecta en el Dashboard HDMI.

---

### CU-02: Detección y Mitigación de Intrusiones en Red (Modo Centinela)
* **Actor Primario:** Atacante en red local (o simulador de intrusión).
* **Precondiciones:** Modo Centinela activo en `config_suite_unoq.json`.
* **Disparador:** Un equipo en la red genera ráfagas de escaneo de puertos (Nmap) o envía tramas ARP falsificadas.
* **Flujo Principal:**
  1. El hilo Centinela lee las estructuras de sockets en `/proc/net/tcp` y tabla ARP en `/proc/net/arp`.
  2. Se detecta una discrepancia crítica (ej. MAC suplantada para la IP del router) o $\ge 4$ puertos abiertos por un mismo host en $< 2\text{ s}$.
  3. Se activa el estado de alarma crítica en `ESTADO_PANTALLA["centinela"]`.
  4. La interfaz web HDMI cambia su estilo a fondo rojo intermitente con sirena animada.
  5. Se emite alarma acústica continua por la bocina USB.
  6. Se invoca el CU-08 despachando mensaje de alerta y dirección IP infractora a Telegram.
* **Flujos Alternativos:**
  * *2a. Tráfico legítimo de streaming o navegación:* La heurística no detecta firmas hostiles y descarta la alarma.
* **Postcondiciones:** El sistema permanece en alerta visible hasta que el usuario ejecute la acción de silenciamiento.

---

### CU-03: Reconocimiento y OCR Visual Multimodal por Cámara
* **Actor Primario:** Usuario.
* **Precondiciones:** Cámara USB conectada y reconocida en `/dev/video0`.
* **Disparador:** El usuario muestra un objeto o documento y pregunta: *"¿Qué tengo en la mano?"* o *"Lee este texto"*.
* **Flujo Principal:**
  1. El orquestador invoca la sesión V4L2 nativa por llamadas `ioctl` y memoria `mmap`.
  2. Se extrae un fotograma JPEG comprimido directamente por el procesador de la cámara.
  3. La imagen se codifica en Base64 en memoria y se envía al modelo multimodal (Qwen 3.8 / Llama 4 Scout).
  4. El modelo retorna la descripción pormenorizada del objeto o el texto extraído.
  5. El motor TTS pronuncia la respuesta para el usuario.
* **Flujos Alternativos:**
  * *1a. Cámara desconectada o bloqueada:* El sistema informa verbalmente: *"No se detecta dispositivo de captura de video en el puerto USB"*.
* **Postcondiciones:** La miniatura del fotograma se almacena en caché de pantalla para consulta en el navegador.

---

### CU-04: Búsqueda y Reproducción Determinista en Spotify Desktop
* **Actor Primario:** Usuario.
* **Precondiciones:** Cliente Spotify Desktop en ejecución sobre la sesión gráfica `:0`.
* **Disparador:** El usuario ordena: *"Reproduce Lamento Boliviano en Spotify"*.
* **Flujo Principal:**
  1. El backend extrae la entidad musical (*"Lamento Boliviano"*).
  2. Consulta de forma asíncrona la API de resolución determinista obteniendo el identificador exacto de 22 caracteres (`spotify:track:6habFhsOp2NvshLv26DqMb`).
  3. Se envía la orden de reproducción mediante llamada D-Bus MPRIS `OpenUri`.
  4. Spotify arranca el stream musical y el backend extrae el título, artista y carátula para el Dashboard HDMI.
* **Flujos Alternativos:**
  * *3a. Interfaz MPRIS no responde:* Se activa el motor colorimétrico X11, localiza el botón verde neón del reproductor en la pantalla y pulsa play vía `libXtst`.
* **Postcondiciones:** La música suena por la bocina y la tarjeta de control musical se actualiza en pantalla.

---

### CU-05: Auditoría LAN y Speedtest en Tiempo Real
* **Actor Primario:** Usuario.
* **Precondiciones:** Interfaz de red Wi-Fi o Ethernet con dirección IP asignada.
* **Disparador:** El usuario solicita *"Checa la velocidad de mi internet"* o presiona el botón **Speedtest** en la web.
* **Flujo Principal:**
  1. Se despliega el velocímetro dinámico Canvas en el monitor HDMI.
  2. Se lanzan 3 hilos paralelos de descarga contra `speed.cloudflare.com`.
  3. La aguja cinemática del velocímetro oscila en tiempo real según los Mbps calculados cada 250 ms.
  4. Al concluir los 4.2 segundos de saturación, se calcula la media final de velocidad y el jitter de red.
  5. El sistema verbaliza: *"Prueba completada: velocidad de descarga de [X] megabits por segundo"*.
* **Postcondiciones:** El registro de velocidad queda registrado en el historial de telemetría de red.

---

### CU-06: Control de Dispositivos Domóticos en Red Local
* **Actor Primario:** Usuario.
* **Precondiciones:** Dispositivo Smart TV o enchufe Kasa conectado en la misma subred LAN.
* **Disparador:** El usuario ordena *"Prende la tele"* o *"Abre YouTube en la tele"*.
* **Flujo Principal:**
  1. El módulo Smart Home localiza la dirección IP de la Smart TV (vía Google Cast V2 o Roku ECP).
  2. Si es Google Cast, abre un canal TLS en el puerto `:8009` y despacha el comando Protobuf de lanzamiento de YouTube (`AppId: 233637DE`).
  3. Si es Roku, envía una petición HTTP POST a `:8060/launch/837`.
  4. La pantalla Smart TV enciende o abre la app de video inmediatamente sin contactar a servidores de Google en la nube.
* **Postcondiciones:** El televisor ejecuta la acción solicitada en menos de 400 ms.

---

### CU-07: Monitoreo Predictivo de Salud del Silicio (Edge AI)
* **Actor Primario:** Usuario o Timer automático.
* **Precondiciones:** Archivos del kernel `/sys/class/thermal` y `/proc/stat` accesibles.
* **Disparador:** El usuario solicita *"Diagnóstico del sistema"* o se detecta incremento térmico anómalo.
* **Flujo Principal:**
  1. El orquestador extrae la temperatura de silicio ($T$), la derivada térmica ($dT/dt$), la carga de CPU ($U$) y el uso de RAM.
  2. Computa la función ponderada de salud: $S = 100 - \sum w_i \cdot \phi_i$.
  3. Clasifica el estado: `ÓPTIMO` ($S \ge 85$), `ALERTA` ($65 \le S < 85$) o `CRÍTICO` ($S < 65$).
  4. Presenta el informe verbal: *"Salud operativa al 96 por ciento, temperatura de 48 grados con tendencia estable"*.
* **Postcondiciones:** La tarjeta de Telemetría Predictiva actualiza el color del indicador de salud en el monitor.

---

### CU-08: Despacho Forense y Notificaciones a Telegram
* **Actor Primario:** Sistema o Usuario.
* **Precondiciones:** Token de bot y Chat ID configurados en `config_suite_unoq.json`.
* **Disparador:** Intrusión detectada en red o comando verbal *"Manda foto a Telegram"*.
* **Flujo Principal:**
  1. El despachador empaqueta la evidencia (fotograma de cámara web y/o reporte de telemetría con dirección IP atacante).
  2. Realiza petición HTTP POST multipart contra `https://api.telegram.org/bot<TOKEN>/sendPhoto`.
  3. El usuario recibe instantáneamente la fotografía y el reporte en su smartphone.
* **Postcondiciones:** Se registra en el log el identificador de mensaje exitoso de Telegram.

---

## 6. FLUJOS DE TRABAJO PRINCIPALES (WORKFLOWS)

### 6.1 Flujo de Interacción por Voz y Control Ciberfísico
```mermaid
flowchart TD
    A([🎙️ Audio Ambiental]) --> B{¿Energía RMS > Umbral?}
    B -- No --> A
    B -- Sí --> C[Acumular Búfer PCM]
    C --> D{¿Silencio >= 850 ms?}
    D -- No --> C
    D -- Sí --> E[Whisper STT en Groq LPU]
    E --> F[Inferencia LLM Qwen 3.8]
    F --> G{Tipo de Acción}
    G -- Comando Físico --> H[Enviar RPC / Serial a MCU Zephyr]
    G -- Multimedia --> I[Resolver Track y Despachar a Spotify]
    G -- Domótica --> J[Emitir CastV2 / Roku ECP en LAN]
    G -- Consulta --> K[Generar Respuesta Verbal]
    H --> L[Actualizar LCD y LEDs]
    I --> M[Reproducir Audio en Bocina]
    J --> N[Controlar Smart TV]
    K --> O[Síntesis TTS Edge/Espeak]
    L --> P([✅ Ciclo Completado en < 1.2s])
    M --> P
    N --> P
    O --> P
```

---

## 7. MATRIZ DE TRAZABILIDAD (REQUISITOS VS CASOS DE USO)

| Requisito Funcional | Caso de Uso Asociado | Componente Responsable | Estado de Verificación |
| :--- | :---: | :--- | :---: |
| **RF-01, RF-02, RF-03** (Voz e IA) | CU-01 | `VAD Engine` + `Groq STT/LLM` | **Comprobado** |
| **RF-04, RF-05** (Actuadores / LEDs) | CU-01 | `RouterBridge RPC` + `proyecto_autonomo.ino` | **Comprobado** |
| **RF-06** (Sensores Temperatura) | CU-01, CU-07 | `DHT11/LM35 Driver` + `Telemetry Engine` | **Comprobado** |
| **RF-07, RF-08** (LCD 16x2 Carrusel) | CU-01 | `Driver HD44780 Multibus I2C` | **Comprobado** |
| **RF-09** (Radar LAN / OUI) | CU-05 | `Auditor Netlink` + `/proc/net/arp` | **Comprobado** |
| **RF-10, RF-11, RF-12, RF-13** (Centinela IDS) | CU-02 | `Centinela Engine` + `Alarma Acústica/Web` | **Comprobado** |
| **RF-14** (Speedtest Mbps) | CU-05 | `Cloudflare Edge Multithread Client` | **Comprobado** |
| **RF-15** (Visión Multimodal) | CU-03 | `_SesionV4L2Linux` + `Llama 4 Vision` | **Comprobado** |
| **RF-16, RF-17** (Domótica Smart Home) | CU-06 | `CastV2 TLS` + `Roku ECP REST` | **Comprobado** |
| **RF-18** (Spotify Desktop) | CU-04 | `D-Bus MPRIS` + `X11 Fallback Color` | **Comprobado** |
| **RF-19** (Dashboard HDMI :5001) | Todos | `Servidor HTTP` + `Vanilla JS/Canvas` | **Comprobado** |
| **RF-20** (Telegram Forense) | CU-08 | `Telegram Dispatcher API` | **Comprobado** |
