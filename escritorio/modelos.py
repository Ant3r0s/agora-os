"""Los modelos que Ágora sabe traer: cuáles son, de dónde salen y cómo se comprueban. Nada se baja sin que lo pidas.

    python3 modelos.py                 qué hay puesto
    python3 modelos.py voz traducir    los descarga
"""
import hashlib
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get('AGORA_MODELOS') or Path.home() / '.local/share/nimbo/modelos')
# (archivo, dirección con la versión fija, bytes, sha256)
SETS = {
    'pensar': {'titulo': 'IA local', 'de': 'NVIDIA, Nemotron 3.5 Bolt E2B (OpenMDW 1.1)', 'para': 'Conversar, leer documentos y manejar el PC sin internet ni cuota', 'files': (
        ('Nemotron-3.5-Bolt-E2B-Q4_K_M.gguf', 'https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-2GB/resolve/2d9e14bfc11f514814d65fd3c1f7126ded6cc524/Nemotron-3.5-Bolt-E2B-Q4_K_M.gguf',
         4094252352, 'ca72b685d193c997f7a118aa00d95bf82b6ca69de7b91e540b4b602ac570c014'),
    )},
    'voz': {'titulo': 'Voz natural', 'de': 'Kyutai, Pocket TTS en español (CC-BY 4.0)', 'para': 'Leer en voz alta con una voz más humana', 'files': (
        ('bundle.json', 'https://huggingface.co/KevinAHM/pocket-tts-onnx/resolve/58a6d00cf13d239b6748cb0769f35c580a8f606c/onnx/spanish/bundle.json',
         24365, 'c9f18b5fc326c2a99f645588b79ef27ef3c9c6c3066f8df73bccb7f7c1f855b3'),
        ('bos_before_voice.npy', 'https://huggingface.co/KevinAHM/pocket-tts-onnx/resolve/58a6d00cf13d239b6748cb0769f35c580a8f606c/onnx/spanish/bos_before_voice.npy',
         4224, '2c77a716ac206316d6656bdb4cf09e8a2fc9fa7a7f6cde4cceadc3fd7bb1d2a1'),
        ('flow_lm_main_int8.onnx', 'https://huggingface.co/KevinAHM/pocket-tts-onnx/resolve/58a6d00cf13d239b6748cb0769f35c580a8f606c/onnx/spanish/flow_lm_main_int8.onnx',
         76341079, '9b020318976e0437bcc78ad0f4a49bf1de6e6e2193c6b0380398038601f9a270'),
        ('flow_lm_flow_int8.onnx', 'https://huggingface.co/KevinAHM/pocket-tts-onnx/resolve/58a6d00cf13d239b6748cb0769f35c580a8f606c/onnx/spanish/flow_lm_flow_int8.onnx',
         9962530, '4cc630a8fc1d28e3b432349e492f5f81696aab88b1067b5282b15427fde19efe'),
        ('mimi_decoder_int8.onnx', 'https://huggingface.co/KevinAHM/pocket-tts-onnx/resolve/58a6d00cf13d239b6748cb0769f35c580a8f606c/onnx/spanish/mimi_decoder_int8.onnx',
         22684077, '309efd11b65c58cd176e554d09241f3e2c9aaabd8cbf74b8f01bdd3ec8f7d8e5'),
        ('text_conditioner_int8.onnx', 'https://huggingface.co/KevinAHM/pocket-tts-onnx/resolve/58a6d00cf13d239b6748cb0769f35c580a8f606c/onnx/spanish/text_conditioner_int8.onnx',
         16388384, 'd6b0f7600ded387b6289d2034d937765fb2a9ca63745d83ec98144efc4eea3bd'),
        ('tokenizer.model', 'https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/e041936c75475d350b405bc870bcf7c22da4e9e6/languages/spanish/tokenizer.model',
         60895, 'aac2b96478e3e3068712bd5c45dc196f84b7341ea72587c33a2094957f0c1b0c'),
        ('lola.safetensors', 'https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/e041936c75475d350b405bc870bcf7c22da4e9e6/languages/spanish/embeddings/lola.safetensors',
         5948664, '5ec51484cea179be24582c3d3326398c5175a6d4ed7e1f2eb3491f8933e5a243'),
        ('rafael.safetensors', 'https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/e041936c75475d350b405bc870bcf7c22da4e9e6/languages/spanish/embeddings/rafael.safetensors',
         6194424, '9a4d50795a8a0b30d925124572b687b9a88485bb1d15a92a403b61d9d1569195'),
    )},
    'traducir': {'titulo': 'Traductor sin internet', 'de': 'Mozilla, el de Firefox (MPL 2.0)', 'para': 'Pasar textos entre español e inglés sin gastar cuota', 'files': (
        ('enes/model.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-models-v2/1d705201-9be0-40c4-a0b4-18d1e3973777.zst',
         22085725, 'ce7ba731d3352d7e595d96ed4fac513744568eaf9a271daf90b5fa8fa33b195d'),
        ('enes/vocab.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-models-v2/b2b5907b-8759-4cc8-a721-89c283e6e45b.zst',
         348996, '76b9ef220b22cec379f097852ca6312cabf065d5ddfb05149d5af31aa050ec22'),
        ('enes/lex.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-models-v2/51318160-1249-451f-80fb-12e61f8c1def.zst',
         1687731, '0dd2945dc8a5bbccad6fb1e1dfce137d363de839f4492cab717f60f1f38c09e6'),
        ('esen/lex.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-models-v2/64f16997-3cf3-4cc8-a069-b143760b1173.zst',
         1880457, '5c3aae52d8fddeb2e09098171cdecf059ea453474633edcebc77375b04cbcaee'),
        ('esen/vocab.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-models-v2/2239f64b-dfc4-41c1-9e06-d532dce7b246.zst',
         348996, '76b9ef220b22cec379f097852ca6312cabf065d5ddfb05149d5af31aa050ec22'),
        ('esen/model.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-models-v2/fccccf6a-6d29-407d-82a5-0cf73b23d892.zst',
         22849210, '7d1a512f3d3c420a0d87e52dccf6c83bf7eba7f4c54608824d3f86b757993a3e'),
        ('bergamot.wasm.zst', 'https://firefox-settings-attachments.cdn.mozilla.net/main-workspace/translations-wasm-v2/a76f9efe-b185-4a7f-9c3b-5f5d216d12e6.zst',
         1211955, '327fcfc7b7e9d95f6fa0844ebf899cfc05469872ef02d3aef5783182839a6255'),
    )},
    'buscar': {'titulo': 'Buscar por lo que recuerdas', 'de': 'IBM, Granite 107M (Apache 2.0)', 'para': 'Encontrar un documento por lo que decía', 'files': (
        ('granite-107m-q8.gguf', 'https://huggingface.co/bartowski/granite-embedding-107m-multilingual-GGUF/resolve/52fed1c818636b7cb8c4e4e3ae73189efeb78081/granite-embedding-107m-multilingual-Q8_0.gguf',
         121020096, '15691dfe830257f569a1e3521977351d16eac18e48e414908dc98ed9b8455e07'),
    )},
}


def home(name):
    return HOME / name


def path(name, file):
    """Donde queda un archivo. Lo comprimido se guarda ya abierto."""
    return home(name) / file.removesuffix('.zst')


def size(name):
    return sum(f[2] for f in SETS[name]['files'])


def missing(name):
    """Lo que queda por descargar."""
    return sum(f[2] for f in SETS[name]['files'] if not path(name, f[0]).is_file())


def ready(name):
    return all(path(name, f[0]).is_file() for f in SETS[name]['files'])


class Stopped(Exception):
    pass


def fetch(name, tell=lambda part: None, stop=lambda: False):
    """Descarga lo que falte. Cada archivo se comprueba antes de ponerlo en su sitio."""
    total, done = size(name), 0
    for file, url, length, want in SETS[name]['files']:
        place = path(name, file)
        if place.is_file():
            done += length
            continue
        place.parent.mkdir(parents=True, exist_ok=True)
        half, digest, got = place.with_name(place.name + '.parte'), hashlib.sha256(), 0
        try:
            ask = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(ask, timeout=30) as src, open(half, 'wb') as out:
                while block := src.read(1 << 18):
                    if stop():
                        raise Stopped
                    got += len(block)
                    if got > length:
                        break
                    digest.update(block)
                    out.write(block)
                    tell(min(1, (done + got) / total))
            if got != length or digest.hexdigest() != want:
                raise ValueError(f'{file} no ha llegado bien. Prueba otra vez.')
            if file.endswith('.zst'):
                opened = half.with_name(half.name + '.abierto')
                subprocess.run(['zstd', '-dqf', str(half), '-o', str(opened)], check=True, timeout=120)
                os.replace(opened, place)
            else:
                os.replace(half, place)
        finally:
            half.unlink(missing_ok=True)
        done += length
    return home(name)


def remove(name):
    for f in SETS[name]['files']:
        path(name, f[0]).unlink(missing_ok=True)


if __name__ == '__main__':
    for one in sys.argv[1:]:
        fetch(one, lambda p: print(f'\r{SETS[one]["titulo"]}: {p:.0%}', end='', flush=True))
        print()
    for one, row in SETS.items():
        print(('✓' if ready(one) else '·'), row['titulo'], f'{size(one) / 1e6:.0f} MB,', row['de'])
