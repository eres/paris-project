"""Durable local supervisor. No model or network calls on initial inventory."""
import fcntl
from concurrent.futures import ThreadPoolExecutor, wait
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from logging.handlers import RotatingFileHandler
from pathlib import Path

from publish import Notion, body
from watch_vault import WATCH_DIRS, get_note_status

ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def key(name):
    return unicodedata.normalize('NFC', name).casefold()


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def output_dir(vault, name):
    folder = vault / name
    if folder.resolve() != vault.resolve() / name:
        raise ValueError('Unsafe output directory')
    return folder


def sources(vault):
    for folder in sorted(WATCH_DIRS):
        for path in sorted((vault / folder).rglob('*.md')):
            if path.name.endswith(('.fr.md','.proofread.md','.editorial.md')):
                continue
            if not path.is_symlink() and path.resolve().is_relative_to(vault.resolve()):
                yield path


def target(vault, stem):
    folder = output_dir(vault, '12 French')
    variants = {}
    for p in folder.glob('*.fr.md'):
        title, numbered = re.subn(r'^\d+\.\s+', '', p.name[:-6])
        if key(title) == key(stem):
            if numbered in variants or p.is_symlink():
                raise ValueError('Ambiguous French paths')
            variants[numbered] = p
    return variants.get(1) or variants.get(0) or folder / (stem + '.fr.md')


class Daily:
    def __init__(self, vault, home):
        self.vault, self.home = vault, home
        self.file = home / 'state.json'
        self.state = json.loads(self.file.read_text()) if self.file.exists() else {}
        self.notes = self.state.setdefault('notes', {})
        self.retry = {}
        self.dirty = False

    def save(self):
        self.dirty = True
        atomic(self.file, json.dumps(self.state, ensure_ascii=False, sort_keys=True).encode())
        self.dirty = False

    def scan(self, now):
        initial = not self.state.get('initialized')
        paths = list(sources(self.vault))
        if not paths:
            raise RuntimeError('Vault missing or empty')
        before = json.dumps(self.state, sort_keys=True)
        present = {str(p.relative_to(self.vault)) for p in paths}
        edition = {}
        for p in paths:
            raw = p.read_bytes()
            status = get_note_status(p)
            if raw != p.read_bytes():
                raise RuntimeError('Unstable source')
            if not status:
                continue
            ident = str(p.relative_to(self.vault))
            sig = digest(raw)
            if status == 'done':
                edition[ident] = sig
            inode = p.stat().st_ino
            if ident not in self.notes:
                moved = [k for k,r in self.notes.items() if k not in present and
                         (r['sig'] == sig or r.get('inode') == inode)]
                if len(moved) == 1:
                    old = moved[0]
                    row = self.notes[ident] = self.notes.pop(old)
                    if key(Path(old).stem) != key(p.stem):
                        row['renamed_from'] = old
                        logging.warning('Check renamed note before publishing: %s', ident)
                elif len(moved) > 1:
                    logging.error('Ambiguous move: %s', ident)
                    continue
            row = self.notes.setdefault(ident, {})
            if row.get('status') != status:
                binding = {k:row[k] for k in ('page','creating','published','renamed_from','number','unbound') if k in row}
                row = self.notes[ident] = {}
                row.update(binding)
                row.update(status=status, sig=sig)
                if status in ('done', 'ready_for_review') and not (
                        initial and status == 'done' and target(self.vault, p.stem).exists()):
                    row.update(job='translate' if status == 'done' else 'review', due=now+5)
                self.retry.pop(ident, None)
            elif row['sig'] != sig:
                row['sig'] = sig
                if row.get('job') in ('translate', 'review'):
                    row.pop('prepared', None)
                    row['due'] = now+5
                else:
                    row.pop('job', None)
                    logging.info('Changed in same status, awaiting new transition: %s', ident)
            row['inode'] = inode
        if self.state.get('edition') != edition:
            self.state.update(edition=edition, map_due=True)
        self.state['initialized'] = True
        if self.dirty or json.dumps(self.state, sort_keys=True) != before:
            self.save()
        return paths

    def run_model(self, script, p, dest, row):
        expected = row['sig']
        original = p.read_bytes()
        if digest(original) != expected:
            raise ValueError('Changed before inference')
        snapshot = dest.parent/'source.md'
        atomic(snapshot, original)
        # Only the supervisor mutates state. Keep observing during slow jobs.
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(subprocess.run,
                               [sys.executable, str(ROOT/script), str(snapshot), '--output', str(dest)],
                               check=True, timeout=1800, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
            while not wait([task], timeout=1).done:
                self.scan(time.time())
            task.result()
        if (self.notes.get(str(p.relative_to(self.vault))) is not row or
                row['sig'] != expected or digest(p.read_bytes()) != expected):
            raise ValueError('Obsolete inference')

    def review(self, p, row):
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            for script, folder, suffix in (
                ('proofread_note.py','11 Proofread','.proofread.md'),
                ('editorial_review.py','13 Editorial Review','.editorial.md')):
                dest = output_dir(self.vault, folder)/(p.stem+suffix)
                old = dest.read_bytes() if dest.exists() else None
                draft = Path(tmp)/dest.name
                self.run_model(script, p, draft, row)
                data = draft.read_bytes()
                if not data.strip() or (dest.read_bytes() if dest.exists() else None) != old:
                    raise ValueError('Empty review or concurrent edit')
                if old is not None:
                    atomic(self.home/'versions'/digest(old)/dest.name, old)
                atomic(dest, data)

    def translate(self, p, row):
        out = target(self.vault, p.stem)
        old = out.read_bytes() if out.exists() else None
        if 'prepared' not in row:
            with tempfile.TemporaryDirectory(dir=self.home) as tmp:
                draft = Path(tmp)/'translation.md'
                self.run_model('translate_note_fr.py', p, draft, row)
                data = draft.read_bytes()
                body(data)
                if target(self.vault, p.stem) != out or (
                        out.read_bytes() if out.exists() else None) != old:
                    raise ValueError('French version changed during translation')
                if old is not None:
                    if 'published' not in row and 'unbound' not in row:
                        row['published'] = digest(old)
                    atomic(self.home/'versions'/digest(old)/out.name, old)
                elif 'page' not in row:
                    row['unbound'] = True
                atomic(self.home/'versions'/digest(data)/out.name, data)
                row['prepared'] = [out.name, digest(old) if old is not None else None, digest(data)]
                self.save()
        name, prior, new = row['prepared']
        data = (self.home/'versions'/new/name).read_bytes()
        if (out.name != name or digest(data) != new or digest(p.read_bytes()) != row['sig']
                or (digest(out.read_bytes()) if out.exists() else None) not in (prior, new)):
            raise ValueError('Translation recovery conflict')
        if data != old:
            atomic(out, data)
        row['fr'] = new
        del row['prepared']

    def tick(self, now):
        paths = self.scan(now)
        names = [key(p.stem) for p in paths]
        for p in paths:
            ident = str(p.relative_to(self.vault))
            row = self.notes.get(ident, {})
            job = row.get('job')
            signature = row.get('sig')
            if not job or max(row['due'], self.retry.get(ident, 0)) > now:
                continue
            try:
                if names.count(key(p.stem)) != 1:
                    raise ValueError('Duplicate source title')
                if get_note_status(p) != row['status'] or digest(p.read_bytes()) != row['sig']:
                    continue
                if job == 'review':
                    self.review(p, row)
                elif job == 'publish':
                    if row.get('renamed_from'):
                        raise ValueError('Verify page identity after rename')
                    out = target(self.vault, p.stem)
                    data = out.read_bytes()
                    if digest(data) != row['fr']:
                        raise ValueError('French version edited; check before publishing')
                    previous = None
                    if row.get('published'):
                        old = self.home/'versions'/row['published']/out.name
                        previous = body(old.read_bytes())
                    parent = os.environ.get('NOTRE_PARIS_PARENT')
                    if not parent:
                        raise RuntimeError('Notion not configured')
                    api = Notion(parent)
                    api.guard = lambda: (p.exists() and digest(p.read_bytes()) == signature
                                             and out.read_bytes() == data)
                    api.sync(p.stem, body(data), previous, row, self.save)
                    row['published'] = row['fr']
                    row.pop('unbound', None)
                elif job == 'translate':
                    self.translate(p, row)
                else:
                    raise ValueError('Unknown job')
                if job == 'translate':
                    row['job'] = 'publish'
                else:
                    row.pop('job')
                self.save()
                logging.info('%s complete %s', job, ident)
            except Exception:
                logging.exception('%s pending %s', job, ident)
                if self.notes.get(ident) is row and row.get('sig') == signature:
                    self.retry[ident] = now + 300
            return
        if self.state.get('map_due') and now >= self.retry.get('map', 0):
            try:
                subprocess.run([sys.executable, str(ROOT/'atlas.py'), str(self.vault)],
                               check=True, timeout=1800)
                self.state.pop('map_due')
                self.save()
            except Exception:
                logging.exception('Map pending')
                self.retry['map'] = now+300


def main():
    os.umask(0o077)
    os.environ['HF_HUB_OFFLINE'] = '1'
    vault = Path(sys.argv[1]).resolve()
    if not (vault/'.obsidian').is_dir():
        raise ValueError('Invalid vault')
    home = Path.home()/'Library/Application Support/NotreParis'/digest(str(vault).encode())[:16]
    home.mkdir(parents=True, exist_ok=True)
    with (home/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s',
                            handlers=[RotatingFileHandler(home/'daily.log', maxBytes=1000000, backupCount=4)])
        service = Daily(vault, home)
        service.scan(time.time())
        if os.environ.get('NP_READY'):
            atomic(Path(os.environ['NP_READY']),b'OK')
        logging.info('Started')
        while True:
            try:
                service.tick(time.time())
            except Exception:
                logging.exception('Scan failed')
                time.sleep(30)
            time.sleep(2)


if __name__ == '__main__':
    main()
