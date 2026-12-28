#!/bin/bash
# corre.sh guion.py prefijo : lo pasa de día y de noche a la vez
cd "$(dirname "$0")"; export QT_FORCE_STDERR_LOGGING=1
for h in dia noche; do K=$2$h T=56 HORA=$h ANCHO=${ANCHO:-1366} ALTO=${ALTO:-768} timeout 59 bash entorno.sh $1 </dev/null & done; wait
for h in dia noche; do F=~/.cache/agora-laboratorio/fotos-$2$h; echo "== $h"; grep "NO LLEGA\|ERROR\|Error:\|^fin\|line\|Segm" $F/salida.log | cut -c1-330 | tail -30; grep -i "qml\|crash" $F/kwin.log | cut -c1-250 | sort | uniq -c | head -8; ls $F; done
