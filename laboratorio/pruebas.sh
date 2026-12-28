#!/bin/bash
# Pasa todas las baterías en una casa vacía, con Ágora recién copiada. No arranca servicios ni toca tu escritorio.   bash pruebas.sh [test_algo.py ...]
aqui=$(cd "$(dirname "$0")/.." && pwd); casa=$(mktemp -d); memoria=$(mktemp -d -p /dev/shm); trap 'rm -rf "$casa" "$memoria"' EXIT; mkdir -p "$casa/.cache" "$casa/log"; export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-$memoria}
HOME=$casa python3 "$aqui/instalar.py" --solo-copiar >/dev/null || exit 1
cd "$casa/.local/share/taller/pruebas" || exit 1
export casa QT_QPA_PLATFORM=offscreen PYTHONPATH=$casa/.local/share/nimbo-centro:$casa/.local/share/taller
[ $# = 0 ] && set -- test_*.py
printf '%s\n' "$@" | xargs -P "${A_LA_VEZ:-3}" -I{} bash -c 'HOME=$casa timeout 120 python3 {} >"$casa/log/{}" 2>&1 || { touch "$casa/mal"; echo "✗ {}"; tail -25 "$casa/log/{}"; }'
echo "$(cat "$casa"/log/* | grep -oE '^Ran [0-9]+' | awk '{s+=$2} END {print s+0}') pruebas en $# baterías"; [ ! -e "$casa/mal" ]
