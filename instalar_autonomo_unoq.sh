#!/usr/bin/env bash
# ==============================================================================
# 🚀 INSTALADOR DE MODO 100% AUTÓNOMO PARA ARDUINO UNO Q (Debian Linux ARM64)
# Configura audio USB (Micrófono + Altavoz en Hub USB-C), síntesis de voz,
# cámara V4L2, control multimedia MPRIS/X11 y servicio systemd de auto-arranque.
# ==============================================================================
set -e

DIR_PROYECTO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
USUARIO_ACTUAL="$(whoami)"
UID_ACTUAL="$(id -u "$USUARIO_ACTUAL")"

echo "======================================================================"
echo " 🤖 Configurando Androbot AI Suite en modo 100% Autónomo (Arduino UNO Q)"
echo " 📂 Carpeta del proyecto: $DIR_PROYECTO"
echo "======================================================================"

echo "📦 [1/4] Instalando paquetes del sistema (audio USB, voz, cámara V4L2 y red)..."
sudo apt-get update -y
sudo apt-get install -y \
    python3-pip \
    python3-numpy \
    python3-serial \
    python3-psutil \
    portaudio19-dev \
    alsa-utils \
    pulseaudio-utils \
    v4l-utils \
    dbus \
    libx11-6 \
    libxtst6 \
    mpv \
    espeak-ng \
    playerctl

echo "🐍 [2/4] Instalando librerías de Python desde requirements.txt..."
pip3 install --upgrade -r "$DIR_PROYECTO/requirements.txt" --break-system-packages || \
pip3 install --upgrade -r "$DIR_PROYECTO/requirements.txt"

echo "⚙️ [3/4] Creando servicio systemd (androbot.service) con sesión gráfica X11/D-Bus..."
SERVICIO_FILE="/etc/systemd/system/androbot.service"
sudo bash -c "cat > $SERVICIO_FILE" <<EOF
[Unit]
Description=Androbot AI Suite Autonomo para Arduino UNO Q
After=network-online.target sound.target graphical.target
Wants=network-online.target

[Service]
Type=simple
User=$USUARIO_ACTUAL
WorkingDirectory=$DIR_PROYECTO
EnvironmentFile=-$DIR_PROYECTO/.env
Environment="PYTHONUNBUFFERED=1"
Environment="DISPLAY=:0"
Environment="XAUTHORITY=/home/$USUARIO_ACTUAL/.Xauthority"
Environment="XDG_RUNTIME_DIR=/run/user/$UID_ACTUAL"
Environment="DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$UID_ACTUAL/bus"
Environment="PULSE_RUNTIME_PATH=/run/user/$UID_ACTUAL/pulse"
ExecStart=/usr/bin/python3 $DIR_PROYECTO/agente_androbot.py
Restart=always
RestartSec=4

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable androbot.service

echo "🧹 [4/4] Limpiando auto-arranques duplicados de escritorio (systemd gestiona instancia única)..."
rm -f "$HOME/.config/autostart/androbot.desktop"

echo ""
echo "✅ ¡LISTO! El Arduino UNO Q ya está configurado para trabajar 100% autónomo."
echo "   • Para iniciarlo o reiniciarlo ahora: sudo systemctl restart androbot.service"
echo "   • Para ver los logs en tiempo real:   journalctl -u androbot.service -f"
echo "   • Dashboard Pantalla Grande HDMI:     http://127.0.0.1:5001"
