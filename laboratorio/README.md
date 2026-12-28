# El laboratorio

Un escritorio entero que no sale en tu pantalla: otro KWin, otra carpeta personal, sin internet y sin tus buses. Sirve para probar Ágora con ventanas de verdad sin arriesgar la tuya.

```bash
bash laboratorio/pruebas.sh                          # las baterías, en una casa recién instalada
K=hola bash laboratorio/entorno.sh todo1.py          # un guion; lo que deja sale en ~/.cache/agora-laboratorio/fotos-hola
bash laboratorio/escaparate.sh                       # rehace las capturas del README
```

| Variable | Para qué |
| --- | --- |
| `K` | Nombre de la prueba. Con nombres distintos se lanzan varias a la vez |
| `T`, `MEM` | Segundos y memoria como mucho |
| `ANCHO`, `ALTO`, `N` | Tamaño y número de pantallas |
| `HORA` | `dia` o `noche` |
| `GPU=1` | Con la gráfica de verdad. Cambia el rojo por el azul en las capturas |
| `RED=1`, `PORTAL=1` | Con internet; con portales y sonido |

En `guiones/`, `base.py` arranca Ágora, `foto.py` captura, y `raton.py` mueve un ratón de mentira. El resto son ensayos concretos, tal como se usaron: algunos dependen de otros, y no todos se mantienen al día.
