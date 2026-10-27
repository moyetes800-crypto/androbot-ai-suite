#include <Arduino_RouterBridge.h>
#include <Wire.h>
#include <DHT.h>

// Pines de LEDs en protoboard
const int PIN_ROJO = 10;
const int PIN_AZUL = 11;
const int PIN_EXTRA = 13;

// Pines de Sensores de Temperatura (DHT11 en Pin 2 o LM35 en A0)
#define DHTPIN 2
#define DHTTYPE DHT11
const int PIN_LM35 = A0;

DHT dht(DHTPIN, DHTTYPE);

// =========================================================================
// 📟 DRIVER LCD I2C MULTIBUS PARA ARDUINO UNO Q (Soporta A4/A5 y SDA/SCL)
// =========================================================================
#define LCD_BACKLIGHT 0x08
#define LCD_EN 0x04
#define LCD_RS 0x01

uint8_t estadoBacklight = LCD_BACKLIGHT;
bool lcdEncendido = true;

arduino::ZephyrI2C* busLcd = nullptr;
uint8_t dirLcd = 0x27;
const char* nombreBusLcd = "ninguno";
bool lcdConectado = false;

bool probarDireccionI2C(arduino::ZephyrI2C* bus, uint8_t addr) {
  bus->beginTransmission(addr);
  bus->write(LCD_BACKLIGHT);
  return (bus->endTransmission() == 0);
}

void lcdExpanderWrite(uint8_t data) {
  if (!busLcd) return;
  busLcd->beginTransmission(dirLcd);
  busLcd->write((int)(data | estadoBacklight));
  busLcd->endTransmission();
}

void lcdPulseEnable(uint8_t data) {
  lcdExpanderWrite(data | LCD_EN);
  delayMicroseconds(2);
  lcdExpanderWrite(data & ~LCD_EN);
  delayMicroseconds(50);
}

void lcdWrite4Bits(uint8_t value) {
  lcdExpanderWrite(value);
  lcdPulseEnable(value);
}

void lcdSend(uint8_t value, uint8_t mode) {
  uint8_t highnib = value & 0xF0;
  uint8_t lownib = (value << 4) & 0xF0;
  lcdWrite4Bits(highnib | mode);
  lcdWrite4Bits(lownib | mode);
}

void lcdCommand(uint8_t value) {
  lcdSend(value, 0);
}

void lcdWriteChar(char c) {
  lcdSend((uint8_t)c, LCD_RS);
}

void lcdSetCursor(uint8_t col, uint8_t row) {
  const uint8_t row_offsets[] = { 0x00, 0x40, 0x14, 0x54 };
  if (row > 1) row = 1;
  lcdCommand(0x80 | (col + row_offsets[row]));
}

void lcdPrint(const String& texto) {
  for (unsigned int i = 0; i < texto.length(); i++) {
    lcdWriteChar(texto[i]);
  }
}

void inicializarChipHd44780() {
  delay(50);
  lcdExpanderWrite(LCD_BACKLIGHT);
  delay(100);

  lcdWrite4Bits(0x03 << 4);
  delayMicroseconds(4500);
  lcdWrite4Bits(0x03 << 4);
  delayMicroseconds(4500);
  lcdWrite4Bits(0x03 << 4);
  delayMicroseconds(150);
  lcdWrite4Bits(0x02 << 4);

  lcdCommand(0x20 | 0x08);
  lcdCommand(0x08 | 0x04);
  lcdCommand(0x01);
  delayMicroseconds(2000);
  lcdCommand(0x04 | 0x02);
  lcdCommand(0x02);
  delayMicroseconds(2000);
}

bool detectarLcdI2C(bool imprimirResultado = true) {
  Wire.begin();
  Wire2.begin();
  Wire1.begin();

  arduino::ZephyrI2C* buses[] = { &Wire2, &Wire, &Wire1 };
  const char* nombres[] = { "A4/A5 (Wire2)", "SDA/SCL superior (Wire)", "Wire1" };
  const uint8_t direccionesPreferidas[] = { 0x27, 0x3F, 0x20, 0x38, 0x26, 0x3E };

  for (int b = 0; b < 3; b++) {
    for (unsigned int d = 0; d < sizeof(direccionesPreferidas); d++) {
      uint8_t addr = direccionesPreferidas[d];
      if (probarDireccionI2C(buses[b], addr)) {
        busLcd = buses[b];
        dirLcd = addr;
        nombreBusLcd = nombres[b];
        lcdConectado = true;
        inicializarChipHd44780();
        if (imprimirResultado) {
          Serial.print("✅ [LCD DETECTADO]: En pines ");
          Serial.print(nombreBusLcd);
          Serial.print(" con direccion I2C 0x");
          Serial.println(dirLcd, HEX);
        }
        return true;
      }
    }
    for (uint8_t addr = 0x20; addr <= 0x3F; addr++) {
      if (addr > 0x27 && addr < 0x38) continue;
      if (probarDireccionI2C(buses[b], addr)) {
        busLcd = buses[b];
        dirLcd = addr;
        nombreBusLcd = nombres[b];
        lcdConectado = true;
        inicializarChipHd44780();
        if (imprimirResultado) {
          Serial.print("✅ [LCD DETECTADO]: En pines ");
          Serial.print(nombreBusLcd);
          Serial.print(" con direccion I2C 0x");
          Serial.println(dirLcd, HEX);
        }
        return true;
      }
    }
  }

  lcdConectado = false;
  if (imprimirResultado) {
    Serial.println("🖥️ [MODO PANTALLA GRANDE HDMI]: Operando sin protoboard/LCD fisico.");
  }
  return false;
}

// Estado de LEDs: 0 = Manual/Fijo, 1 = Patrulla Policial, 2 = Parpadeo General
int modoActual = 0;
unsigned long ultimoTiempoLed = 0;
int pasoPatrulla = 0;
bool estadoBlink = false;

// Reloj interno sincronizado desde Python (HH:MM:SS)
int horaActual = 12;
int minActual = 30;
int segActual = 0;
unsigned long ultimoSegundoReloj = 0;

// Temperatura y Pantalla LCD con soporte para mensajes largos (scroll / carrusel)
float tempActual = 24.5;
float humActual = 0.0;
bool sensorDhtActivo = false;
unsigned long ultimoTiempoTemp = 0;

String mensajeOriginal = "Androbot UNO Q";
String mensajeScroll = "Androbot UNO Q  ";
bool esMensajeLargo = false;
unsigned int indiceScroll = 0;
unsigned long ultimoTiempoScroll = 0;

String obtenerVentanaLinea2() {
  if (!esMensajeLargo) {
    return mensajeScroll;
  }
  String ventana = "";
  unsigned int len = mensajeScroll.length();
  for (int i = 0; i < 16; i++) {
    ventana += mensajeScroll[(indiceScroll + i) % len];
  }
  return ventana;
}

void apagarLcd() {
  if (!lcdConectado) return;
  lcdEncendido = false;
  estadoBacklight = 0x00;
  lcdCommand(0x08); // Apaga caracteres
  lcdCommand(0x01); // Limpia pantalla
  lcdExpanderWrite(0x00); // Apaga luz de fondo
}

void prenderLcd() {
  if (!lcdConectado) return;
  lcdEncendido = true;
  estadoBacklight = LCD_BACKLIGHT;
  lcdCommand(0x0C); // Enciende caracteres
  lcdExpanderWrite(0x00); // Enciende luz de fondo
  actualizarRelojYLcd();
}

void actualizarLinea1RelojTemp() {
  if (!lcdConectado || !lcdEncendido) return;
  char bufferLinea1[17];
  snprintf(
    bufferLinea1,
    sizeof(bufferLinea1),
    "%02d:%02d:%02d  %2d.%1dC",
    horaActual,
    minActual,
    segActual,
    (int)tempActual,
    abs((int)(tempActual * 10) % 10)
  );
  lcdSetCursor(0, 0);
  lcdPrint(String(bufferLinea1));
}

void actualizarLinea2Texto() {
  if (!lcdConectado || !lcdEncendido) return;
  lcdSetCursor(0, 1);
  lcdPrint(obtenerVentanaLinea2());
}

void actualizarRelojYLcd() {
  if (!lcdConectado || !lcdEncendido) return;
  actualizarLinea1RelojTemp();
  actualizarLinea2Texto();
}

void mostrarLinea2(String texto) {
  texto.trim();
  mensajeOriginal = texto;
  indiceScroll = 0;
  ultimoTiempoScroll = millis() + 600; // Pausa inicial para leer el inicio

  if (texto.length() <= 16) {
    esMensajeLargo = false;
    mensajeScroll = texto;
    while (mensajeScroll.length() < 16) {
      mensajeScroll += " ";
    }
  } else {
    esMensajeLargo = true;
    mensajeScroll = texto + "    *    ";
  }

  if (lcdConectado && lcdEncendido) {
    actualizarLinea2Texto();
  }
}

void leerTemperatura() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();

  if (!isnan(t) && t > -20.0 && t < 80.0) {
    tempActual = t;
    humActual = isnan(h) ? 0.0 : h;
    sensorDhtActivo = true;
  } else {
    int lecturaAdc = analogRead(PIN_LM35);
    float voltaje = lecturaAdc * (3.3 / 1023.0);
    float tempLm35 = voltaje * 100.0;
    if (tempLm35 >= 10.0 && tempLm35 <= 60.0) {
      tempActual = tempLm35;
    } else if (tempActual == 0.0) {
      tempActual = 24.5;
    }
    sensorDhtActivo = false;
  }
}

void apagarTodosLosPines() {
  for (int p = 3; p <= 13; p++) {
    pinMode(p, OUTPUT);
    digitalWrite(p, LOW);
  }
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, HIGH);
}

void procesarComando(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd.startsWith("TIME:") || cmd.startsWith("time:")) {
    String hStr = cmd.substring(5);
    int p1 = hStr.indexOf(':');
    int p2 = hStr.lastIndexOf(':');
    if (p1 > 0 && p2 > p1) {
      horaActual = hStr.substring(0, p1).toInt();
      minActual = hStr.substring(p1 + 1, p2).toInt();
      segActual = hStr.substring(p2 + 1).toInt();
      actualizarLinea1RelojTemp();
      Serial.print("🕒 [RELOJ]: Hora sincronizada a ");
      Serial.println(hStr);
    }
    return;
  }

  if (cmd.startsWith("MSG:") || cmd.startsWith("msg:")) {
    String nuevoMsg = cmd.substring(4);
    nuevoMsg.trim();
    mostrarLinea2(nuevoMsg);
    Serial.print("🖥️ [PANTALLA]: Mostrando -> \"");
    Serial.print(nuevoMsg);
    Serial.println("\"");
    return;
  }

  String cmdUpper = cmd;
  cmdUpper.toUpperCase();

  if (cmdUpper == "SCAN_LCD" || cmdUpper == "LCD") {
    if (detectarLcdI2C(true)) {
      actualizarRelojYLcd();
    }
    return;
  }

  if (cmdUpper == "TEMP" || cmdUpper == "TEMPERATURA") {
    leerTemperatura();
    String txtTemp = "Temp: " + String(tempActual, 1) + " C";
    mostrarLinea2(txtTemp);
    Serial.print("🌡️ [SENSOR TEMP]: ");
    Serial.print(tempActual, 1);
    if (sensorDhtActivo) {
      Serial.print(" °C | Humedad: ");
      Serial.print(humActual, 0);
      Serial.println(" % (DHT11 Pin 2)");
    } else {
      Serial.println(" °C");
    }
  }
  else if (cmdUpper == "LCD_OFF" || cmdUpper == "APAGAR_LCD" || cmdUpper == "PANTALLA_OFF") {
    apagarLcd();
    Serial.println("🌑 [OK]: Pantalla LCD y luz de fondo APAGADAS.");
  }
  else if (cmdUpper == "LCD_ON" || cmdUpper == "PRENDER_LCD" || cmdUpper == "PANTALLA_ON") {
    prenderLcd();
    Serial.println("☀️ [OK]: Pantalla LCD y luz de fondo ENCENDIDAS.");
  }
  else if (cmdUpper == "OFF" || cmdUpper == "APAGAR_TODO") {
    modoActual = 0;
    apagarTodosLosPines();
    mostrarLinea2("LEDs: APAGADOS");
    Serial.println("🛑 [OK]: Todos los LEDs apagados.");
  }
  else if (cmdUpper == "ON" || cmdUpper == "PRENDER_TODO") {
    modoActual = 0;
    digitalWrite(PIN_ROJO, HIGH);
    digitalWrite(PIN_AZUL, HIGH);
    digitalWrite(PIN_EXTRA, HIGH);
    digitalWrite(LED_BUILTIN, LOW);
    mostrarLinea2("LEDs: ENCENDIDOS");
    Serial.println("💡 [OK]: Todos los LEDs encendidos (Pines 10, 11, 13).");
  }
  else if (cmdUpper == "ROJO_ON") {
    modoActual = 0;
    digitalWrite(PIN_ROJO, HIGH);
    digitalWrite(LED_BUILTIN, LOW);
    mostrarLinea2("LED Rojo: ON");
    Serial.println("🔴 [OK]: LED Rojo ENCENDIDO (Pantalla + Placa).");
  }
  else if (cmdUpper == "ROJO_OFF") {
    modoActual = 0;
    digitalWrite(PIN_ROJO, LOW);
    digitalWrite(LED_BUILTIN, HIGH);
    mostrarLinea2("LED Rojo: OFF");
    Serial.println("⚫ [OK]: LED Rojo APAGADO.");
  }
  else if (cmdUpper == "AZUL_ON") {
    modoActual = 0;
    digitalWrite(PIN_AZUL, HIGH);
    digitalWrite(LED_BUILTIN, LOW);
    mostrarLinea2("LED Azul: ON");
    Serial.println("🔵 [OK]: LED Azul ENCENDIDO (Pantalla + Placa).");
  }
  else if (cmdUpper == "AZUL_OFF") {
    modoActual = 0;
    digitalWrite(PIN_AZUL, LOW);
    digitalWrite(LED_BUILTIN, HIGH);
    mostrarLinea2("LED Azul: OFF");
    Serial.println("⚫ [OK]: LED Azul APAGADO.");
  }
  else if (cmdUpper == "POLICIA") {
    modoActual = 1;
    pasoPatrulla = 0;
    ultimoTiempoLed = millis();
    mostrarLinea2("Modo: PATRULLA");
    Serial.println("🚓 [OK]: Modo Luces de Patrulla Policial ACTIVADO.");
  }
  else if (cmdUpper == "BLINK") {
    modoActual = 2;
    estadoBlink = false;
    ultimoTiempoLed = millis();
    mostrarLinea2("Modo: PARPADEO");
    Serial.println("✨ [OK]: Modo Parpadeo ACTIVADO.");
  }
  else if (cmdUpper.startsWith("PIN_")) {
    modoActual = 0;
    int guion1 = cmdUpper.indexOf('_');
    int guion2 = cmdUpper.lastIndexOf('_');
    if (guion1 > 0 && guion2 > guion1) {
      int numPin = cmdUpper.substring(guion1 + 1, guion2).toInt();
      String accion = cmdUpper.substring(guion2 + 1);
      if (numPin >= 2 && numPin <= 13) {
        pinMode(numPin, OUTPUT);
        bool encender = (accion == "ON");
        digitalWrite(numPin, encender ? HIGH : LOW);
        mostrarLinea2("Pin " + String(numPin) + (encender ? ": ON" : ": OFF"));
        Serial.print("📌 [OK]: Pin ");
        Serial.print(numPin);
        Serial.println(encender ? " ENCENDIDO." : " APAGADO.");
      }
    }
  }
}

String comandoBridgePendiente = "";

bool ejecutarComandoBridge(String cmd) {
  comandoBridgePendiente = cmd;
  return true;
}

float obtenerTempBridge() {
  return tempActual;
}

void setup() {
  Bridge.begin();
  Serial.begin(9600);
  Bridge.provide_safe("comando", ejecutarComandoBridge);
  Bridge.provide_safe("obtener_temp", obtenerTempBridge);
  apagarTodosLosPines();
  dht.begin();
  delay(800);
  detectarLcdI2C(true);
  leerTemperatura();
  mostrarLinea2("Androbot UNO Q");
  actualizarLinea1RelojTemp();
}

void loop() {
  if (comandoBridgePendiente.length() > 0) {
    String cmd = comandoBridgePendiente;
    comandoBridgePendiente = "";
    procesarComando(cmd);
  }

  while (Serial.available() > 0) {
    String linea = Serial.readStringUntil('\n');
    procesarComando(linea);
  }

  unsigned long ahora = millis();

  // 1. Avanzar el reloj cada 1000 ms
  if (ahora - ultimoSegundoReloj >= 1000) {
    ultimoSegundoReloj += 1000;
    segActual++;
    if (segActual >= 60) {
      segActual = 0;
      minActual++;
      if (minActual >= 60) {
        minActual = 0;
        horaActual = (horaActual + 1) % 24;
      }
    }
    actualizarLinea1RelojTemp();
    if (!esMensajeLargo) {
      actualizarLinea2Texto();
    }
  }

  // 2. Desplazar (scroll tipo carrusel) si el mensaje en línea 2 tiene más de 16 letras
  if (esMensajeLargo && lcdConectado && (ahora >= ultimoTiempoScroll)) {
    ultimoTiempoScroll = ahora + 300;
    indiceScroll = (indiceScroll + 1) % mensajeScroll.length();
    actualizarLinea2Texto();
  }

  // 3. Leer el sensor de temperatura cada 2.5 segundos
  if (ahora - ultimoTiempoTemp >= 2500) {
    ultimoTiempoTemp = ahora;
    leerTemperatura();
  }

  // 4. Efectos de LEDs no bloqueantes
  if (modoActual == 1) {
    if (ahora - ultimoTiempoLed >= 70) {
      ultimoTiempoLed = ahora;
      bool on = (pasoPatrulla % 2 == 0);
      digitalWrite(LED_BUILTIN, on ? LOW : HIGH);
      if (pasoPatrulla < 6) {
        digitalWrite(PIN_ROJO, on ? HIGH : LOW);
        digitalWrite(PIN_AZUL, LOW);
      } else {
        digitalWrite(PIN_ROJO, LOW);
        digitalWrite(PIN_AZUL, on ? HIGH : LOW);
      }
      pasoPatrulla = (pasoPatrulla + 1) % 12;
    }
  }
  else if (modoActual == 2) {
    if (ahora - ultimoTiempoLed >= 400) {
      ultimoTiempoLed = ahora;
      estadoBlink = !estadoBlink;
      digitalWrite(PIN_ROJO, estadoBlink ? HIGH : LOW);
      digitalWrite(PIN_AZUL, estadoBlink ? HIGH : LOW);
      digitalWrite(PIN_EXTRA, estadoBlink ? HIGH : LOW);
      digitalWrite(LED_BUILTIN, estadoBlink ? LOW : HIGH);
    }
  }
}