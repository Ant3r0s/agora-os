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


def walk(scenes, name, wide=960, stay=1700, steps=7):
    """El recorrido animado: cada escena se queda un momento y se funde con la siguiente."""
    flat = [Image.open(SHOTS / f'{s}.png').convert('RGB') for s in scenes]
    flat = [im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS).resize((wide, 540), Image.LANCZOS) for im in flat]
    frames, times = [], []
    for now, then in zip(flat, flat[1:] + flat[:1]):
        frames.append(now)
        times.append(stay)
        for k in range(1, steps):
            frames.append(Image.blend(now, then, k / steps))
            times.append(55)
    path = OUT / f'{name}.webp'
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=times, loop=0, quality=72, method=4)
    print(name, len(frames), 'fotogramas', path.stat().st_size // 1024, 'KB')


walk(('portada-0-dia', 'portada-0-noche', 'ciudad-noche', 'suenos-noche', 'juntas-noche', 'zonas-panel-noche', 'zonas-noche', 'tienda-noche', 'tudia-dia'), 'recorrido')
