"""De las capturas de escaparate.sh a las imágenes del README, en docs/imagenes."""
from pathlib import Path

from PIL import Image, ImageDraw

SHOTS, OUT = Path.home() / '.cache/agora-laboratorio/escaparate', Path(__file__).resolve().parents[1] / 'docs/imagenes'


def screen(name, wide, round_=18):
    im = Image.open(SHOTS / f'{name}.png').convert('RGB')
    im = im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS).convert('RGBA')
    mask = Image.new('L', (im.width * 4, im.height * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), round_ * 4, fill=255)
    im.putalpha(mask.resize(im.size, Image.LANCZOS))
    return im


def save(im, name):
    im.save(OUT / f'{name}.webp', quality=86, method=6)
    print(name, im.size, (OUT / f'{name}.webp').stat().st_size // 1024, 'KB')


for hour in ('dia', 'noche'):
    small, big = screen(f'portada-0-{hour}', 800), screen(f'portada-1-{hour}', 1040)      # portátil y monitor, alineados por abajo
    both = Image.new('RGBA', (small.width + 24 + big.width, big.height), (0, 0, 0, 0))
    both.paste(small, (0, big.height - small.height))
    both.paste(big, (small.width + 24, 0))
    save(both, f'portada-{hour}')
    for name in ('ciudad', 'juntas'):
        save(screen(f'{name}-{hour}', 1400), f'{name}-{hour}')
for name in ('suenos-noche', 'zonas-noche', 'tienda-noche', 'tudia-dia'):
    save(screen(name, 1100), name.rsplit('-', 1)[0])
