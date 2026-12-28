#!/bin/bash
# Prueba Ágora OS en una ventana, sin instalar nada: una casa vacía, sin internet y sin ver tus archivos. Al cerrar la ventana se acaba.
#   ./probar.sh            ANCHO=1600 ALTO=900 ./probar.sh            RED=1 ./probar.sh (con internet)            ./probar.sh --borrar
set -eu
aqui=$(cd "$(dirname "$0")" && pwd); casa=${XDG_CACHE_HOME:-$HOME/.cache}/agora-prueba/casa; dentro=/run/user/$(id -u)
if [ "${1:-}" = --borrar ]; then rm -rf "$(dirname "$casa")"; echo "Borrada la casa de prueba."; exit 0; fi
for x in bwrap kwin_wayland dbus-run-session python3; do command -v $x >/dev/null || { echo "Falta $x (paquetes: bubblewrap, kwin, dbus, python)."; exit 1; }; done
[ -n "${WAYLAND_DISPLAY:-}" ] || { echo "Lánzala desde una sesión Wayland."; exit 1; }
mkdir -p "$casa/.config" "$casa/Documentos" "$casa/Descargas"
rm -rf "$casa"/.local/share/{nimbo-centro,taller,taller-agentes,agora-term,taller-estacion,agora-legacy} "$casa/.local/state/nimbo/instalacion.json"
HOME=$casa python3 "$aqui/instalar.py" --solo-copiar
red=(--unshare-net); [ "${RED:-}" = 1 ] && red=(--ro-bind-try /run/systemd/resolve /run/systemd/resolve --ro-bind-try /run/NetworkManager/resolv.conf /run/NetworkManager/resolv.conf)
# Dentro no están tus portales ni tus carteras, y lo que se cierre no llega a los avisos de tu escritorio
no=(); for f in /usr/share/dbus-1/services/*{portal,secret,kwallet}*.service; do [ -f "$f" ] && no+=(--ro-bind /dev/null "$f"); done
exec prlimit --core=1:1 bwrap --ro-bind / / "${no[@]}" --dev /dev --dev-bind-try /dev/dri /dev/dri --proc /proc --tmpfs /run --tmpfs /tmp --tmpfs /home --bind "$casa" "$HOME" \
  --dir "$dentro" --ro-bind "${XDG_RUNTIME_DIR:-$dentro}/$WAYLAND_DISPLAY" "$dentro/fuera" "${red[@]}" --unshare-pid --die-with-parent --chdir "$HOME" \
  --setenv HOME "$HOME" --setenv XDG_RUNTIME_DIR "$dentro" --setenv WAYLAND_DISPLAY fuera --unsetenv DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_CONFIG_HOME --unsetenv XDG_DATA_HOME --unsetenv XDG_CACHE_HOME --unsetenv XDG_STATE_HOME \
  --setenv XDG_CURRENT_DESKTOP KDE --setenv QT_NO_XDG_DESKTOP_PORTAL 1 --setenv GTK_USE_PORTAL 0 --setenv ANCHO "${ANCHO:-1366}" --setenv ALTO "${ALTO:-768}" \
  --ro-bind "$aqui/laboratorio/dentro.sh" /tmp/dentro.sh dbus-run-session bash /tmp/dentro.sh
