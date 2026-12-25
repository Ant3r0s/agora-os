#!/bin/bash
# sudo bash instalar.sh            lo pone y levanta ahora lo que esté caído
# sudo bash instalar.sh --quitar   lo quita
set -e
[[ $EUID == 0 ]] || { echo "Hace falta sudo."; exit 1; }
aqui=$(dirname "$(readlink -f "$0")")
if [[ $1 == --quitar ]]; then
    systemctl disable --now agora-usb.service || true
    rm -f /usr/local/lib/agora-usb /etc/systemd/system/agora-usb.service; systemctl daemon-reload; echo "Quitado."; exit 0
fi
install -Dm755 "$aqui/agora-usb" /usr/local/lib/agora-usb
install -Dm644 "$aqui/agora-usb.service" /etc/systemd/system/agora-usb.service
systemctl daemon-reload; systemctl enable agora-usb.service; systemctl restart agora-usb.service
sleep 10; echo "Puesto."; journalctl -u agora-usb -n4 --no-pager -o cat
lsusb | grep -iE "camera|bluetooth" || echo "La cámara y el Bluetooth siguen sin salir: reinicia el PC."
