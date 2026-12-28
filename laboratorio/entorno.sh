#!/bin/bash
# Escritorio virtual aislado para probar Ágora: casa falsa, sin red, sin buses reales y con dibujo por software.
#   K=nombre T=segundos MEM=1500M ANCHO=1366 ALTO=768 N=pantallas HORA=noche bash entorno.sh guion.py
C=$(cd "$(dirname "$0")" && pwd); R=${FUENTE:-$(dirname "$C")}; K=${K:-a}; S=$HOME/.cache/agora-laboratorio; H=$S/casa-$K; F=$S/fotos-$K; BASE=$HOME/.local/share
mkdir -p $H/.local/share/icons $H/.config $H/.local/share/agora-investigacion $F
rm -rf "$H"/.local/share/{nimbo-centro,taller,taller-agentes,agora-term,taller-estacion,agora-legacy} "$H/.local/state/nimbo/instalacion.json"
HOME=$H python3 "$R/instalar.py" --solo-copiar >/dev/null || exit 1
# Lo que se cierre aquí dentro no debe llegar al escritorio de verdad: sin volcados (con 1 el núcleo no llama a systemd-coredump) y sin portales ni carteras.
NO=(); for f in /usr/share/dbus-1/services/*{portal,secret,kwallet}*.service; do [ -f "$f" ] && NO+=(--ro-bind /dev/null "$f"); done
# Con PORTAL=1 están los portales y el sonido (hay que arrancar pipewire en el guion): para grabar la pantalla.
[ "$PORTAL" = 1 ] && NO=() && for f in /usr/share/dbus-1/services/*{secret,kwallet}*.service; do [ -f "$f" ] && NO+=(--ro-bind /dev/null "$f"); done
# Con RED=1 hay internet (solo para mirar webs públicas con un perfil vacío); lo normal es que no.
RED_ARGS=(--unshare-net); [ "$RED" = 1 ] && RED_ARGS=(--ro-bind-try /run/systemd/resolve /run/systemd/resolve --ro-bind-try /run/NetworkManager/resolv.conf /run/NetworkManager/resolv.conf)
# Con GPU=1 usa la gráfica de verdad (hace falta para lo que pinta el propio KWin); lo normal es por software.
GPU_ARGS=(); SOFT=(--setenv LIBGL_ALWAYS_SOFTWARE 1 --setenv GALLIUM_DRIVER llvmpipe); [ "$GPU" = 1 ] && GPU_ARGS=(--dev-bind /dev/dri /dev/dri) && SOFT=()
rm -f $F/*; exec systemd-run --user --scope --quiet -p MemoryMax=${MEM:-1300M} -p CPUQuota=300% \
 prlimit --core=1:1 bwrap --ro-bind / / "${NO[@]}" --dev /dev "${GPU_ARGS[@]}" --proc /proc --tmpfs /run --tmpfs /tmp --bind $H $HOME --ro-bind-try $BASE/icons $HOME/.local/share/icons --ro-bind-try $BASE/agora-investigacion $HOME/.local/share/agora-investigacion --bind $F /tmp/fotos --ro-bind $C/guiones /tmp/caja \
 --dir /run/user/$UID "${RED_ARGS[@]}" --unshare-pid --die-with-parent \
 --setenv HOME $HOME --setenv XDG_RUNTIME_DIR /run/user/$UID "${SOFT[@]}" --setenv KWIN_SCREENSHOT_NO_PERMISSION_CHECKS 1 \
 --unsetenv WAYLAND_DISPLAY --unsetenv DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --setenv QT_QPA_PLATFORM wayland --setenv QT_NO_XDG_DESKTOP_PORTAL 1 --setenv GTK_USE_PORTAL 0 --setenv PATH /tmp/caja/bin:/usr/bin:/bin --setenv ANCHO "${ANCHO:-1920}" --setenv ALTO "${ALTO:-1080}" --setenv CO "${CO:-O2}" --setenv HORA "$HORA" --setenv P "$P" --setenv Q "$Q" --chdir /tmp \
 timeout ${T:-55} dbus-run-session bash -c 'chmod 700 /run/user/$UID; QT_FORCE_STDERR_LOGGING=1 QT_QPA_PLATFORM= KWIN_COMPOSE=${CO:-O2} kwin_wayland --virtual --width ${ANCHO:-1920} --height ${ALTO:-1080} --output-count '${N:-1}' --no-lockscreen --socket wayland-9 >/tmp/fotos/kwin.log 2>&1 & for i in $(seq 40); do [ -S /run/user/$UID/wayland-9 ] && break; sleep .2; done; export WAYLAND_DISPLAY=wayland-9; python3 -u /tmp/caja/'"$1"' > /tmp/fotos/salida.log 2>&1; echo fin $? >> /tmp/fotos/salida.log' 2>$S/buses-$K.log
