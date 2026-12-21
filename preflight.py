"""Run a real offline translation in isolation before touching launchd."""
import os
import tempfile
from pathlib import Path
from daily import Daily, target
from publish import body


def check():
    os.environ['HF_HUB_OFFLINE'] = '1'
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/'.obsidian').mkdir()
        source = root/'01 Places/Exemple.md'
        source.parent.mkdir()
        source.write_text('---\nstatus: Done\n---\nLa mesa está vacía. Hay una ventana.')
        daily = Daily(root,root/'state')
        daily.scan(0)
        daily.tick(6)
        translated = target(root, source.stem)
        if not translated.exists() or not body(translated.read_bytes()):
            raise RuntimeError('No se pudo verificar el traductor local. Se conserva el servicio anterior.')
        print('Traducción de prueba:', body(translated.read_bytes()))


if __name__ == '__main__':
    check()
