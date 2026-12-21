"""Optional, reversible separation of legacy translations. No deletion or merging."""
import json
import os
import re
import sys
from pathlib import Path
from daily import target, digest, atomic


def inventory(vault):
    for p in sorted((vault/'12 French').glob('*.fr.md')):
        if re.match(r'^\d+\.\s+',p.name):
            continue
        canonical = target(vault,p.name[:-6])
        if canonical != p:
            yield p,canonical,p.read_bytes()==canonical.read_bytes()


def fingerprints(vault):
    return {p.name:[digest(p.read_bytes()),digest(canonical.read_bytes())]
            for p,canonical,_ in inventory(vault)}


def archive(vault, backup, verified):
    if not isinstance(verified, dict):
        raise ValueError("Missing verified inventory")
    for source,canonical,same in list(inventory(vault)):
        data = source.read_bytes()
        if verified.get(source.name) != [
                digest(data), digest(canonical.read_bytes())]:
            print('Pendiente de revisión',source.name)
            continue
        dest = vault/'08 Archive'/'Variantes FR'/source.name
        if dest.parent.resolve() != vault.resolve()/'08 Archive'/'Variantes FR':
            raise ValueError('Unsafe archive path')
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
        copy = backup/digest(data)/source.name
        atomic(copy,data)
        if source.read_bytes()!=copy.read_bytes():
            raise ValueError('Source changed')
        dest.parent.mkdir(parents=True,exist_ok=True)
        if verified[source.name] != [digest(source.read_bytes()),digest(canonical.read_bytes())]:
            raise ValueError('Variants changed during backup')
        # Exclusive hard link prevents overwriting a concurrent destination.
        os.link(source, dest)
        if not source.samefile(dest) or dest.read_bytes() != copy.read_bytes():
            raise ValueError('Archive conflict')
        source.unlink()
        print('Archivada',dest.name,'idéntica' if same else 'variante',canonical.name)


if __name__=='__main__':
    root = Path(sys.argv[1]).resolve()
    for p,canonical,same in inventory(root):
        print('Iguales' if same else 'Variantes',p.name,canonical.name)
    if sys.argv[2:]==['--archive-verified']:
        verified = json.loads(Path('.verified-variants.json').read_text())
        archive(root,Path.home()/'Library/Application Support/NotreParis/variants',verified)
