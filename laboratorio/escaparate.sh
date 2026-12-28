#!/bin/bash
# Rehace las capturas del README con datos inventados.   bash escaparate.sh [escena:hora ...]
cd "$(dirname "$0")"; F=~/.cache/agora-laboratorio; [ $# = 0 ] && set -- portada:dia portada:noche ciudad:noche ciudad:dia juntas:noche juntas:dia cuatro:noche tienda:noche dia:dia
printf '%s\n' "$@" | xargs -P 2 -I{} bash -c 'e={}; p=${e%:*}; h=${e#*:}; [ $p = portada ] && n=2 || n=1; GPU=1 MEM=2300M N=$n T=58 K=e$p$h P=$p HORA=$h ANCHO=1600 ALTO=900 timeout 62 bash entorno.sh escaparate.py </dev/null >/dev/null 2>&1; echo $e; grep -E "ERROR|Error|^fin|ventanas \[." '$F'/fotos-e$p$h/salida.log | tail -3'
python3 - "$F" <<'P'
import sys
from pathlib import Path
from PIL import Image
for p in Path(sys.argv[1]).glob('fotos-e*/*.png'):
    k=p.parent.name[7:];h='noche' if k.endswith('noche') else 'dia';o=Path(sys.argv[1])/'escaparate';o.mkdir(exist_ok=True)
    r,g,b=Image.open(p).convert('RGB').split();Image.merge('RGB',(b,g,r)).save(o/f'{p.stem}-{h}.png')
P
