#!/bin/bash
# Pone el acceso Vitral y la foto. Uso: sudo bash instalar.sh   ·   Volver atrás: sudo bash instalar.sh --volver
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Hace falta sudo."; exit 1; }
aqui=$(cd "$(dirname "$0")" && pwd)
tema=/usr/share/sddm/themes/agoraia
copia=/usr/share/sddm/agoraia-antes-de-vitral
usuario=${SUDO_USER:?Lanza esto con sudo desde tu usuario}
foto=/var/lib/AccountsService/icons/$usuario
cara=/usr/share/sddm/faces/$usuario.face.icon

if [ "${1:-}" = --volver ]; then
  [ -d "$copia/tema" ] || { echo "No hay copia anterior."; exit 1; }
  rsync -a --delete "$copia/tema/" "$tema/"
  [ -f "$copia/foto" ] && cp -p "$copia/foto" "$foto"
  [ -f "$copia/cara" ] && cp -p "$copia/cara" "$cara"
  echo "Acceso anterior restaurado."; exit 0
fi

if [ ! -d "$copia/tema" ]; then
  install -d -m755 "$copia"
  if [ -f "$foto" ]; then cp -p "$foto" "$copia/foto"; fi
  if [ -f "$cara" ]; then cp -p "$cara" "$copia/cara"; fi
  cp -a "$tema" "$copia/tema"
fi
# Main.qml va el último: hasta entonces el acceso de siempre sigue entero.
for f in Sello.qml login-bg.png login-blur.png theme.conf metadata.desktop Main.qml; do
  install -m644 "$aqui/agoraia/$f" "$tema/.$f.nuevo" && mv -f "$tema/.$f.nuevo" "$tema/$f"
done
install -m644 "$aqui/../assets/avatar.png" "$foto"
install -m644 "$aqui/../assets/avatar.png" "$cara"
echo "Listo: el acceso Vitral sale la próxima vez que cierres sesión o reinicies."
