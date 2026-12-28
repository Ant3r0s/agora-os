#!/bin/bash
# Lo que arranca dentro de la ventana de probar.sh. Aquí no hay systemd: se lanza cada pieza a mano, en el orden de los servicios.
chmod 700 "$XDG_RUNTIME_DIR"; D=$HOME/.local/share; L=$HOME/.cache/agora; mkdir -p "$L" "$HOME/.config/nimbo"; touch "$HOME/.config/nimbo/sin-plasma"
QT_QPA_PLATFORM= kwin_wayland --width "$ANCHO" --height "$ALTO" --no-lockscreen --socket agora >"$L/kwin.log" 2>&1 & ventana=$!
for _ in $(seq 60); do [ -S "$XDG_RUNTIME_DIR/agora" ] && break; sleep .2; done
export WAYLAND_DISPLAY=agora QT_QPA_PLATFORM=wayland GDK_BACKEND=wayland
python3 "$D/taller-agentes/main.py" --serve >"$L/agentes.log" 2>&1 &
python3 "$D/nimbo-centro/centro.py" >"$L/centro.log" 2>&1 &
for _ in $(seq 60); do busctl --user status org.nimbo.Centro >/dev/null 2>&1 && break; sleep .5; done
python3 "$D/taller/register-kwin-script" nimbo-centro-atajos "$D/nimbo-centro/atajos.js" >"$L/teclas.log" 2>&1
python3 "$D/taller/register-kwin-script" nimbo-espacios "$D/nimbo-centro/espacios.js" >>"$L/teclas.log" 2>&1
python3 "$D/nimbo-centro/isla.py" >"$L/isla.log" 2>&1 &
python3 "$D/taller/habitantes.py" >"$L/habitantes.log" 2>&1 &
wait $ventana
