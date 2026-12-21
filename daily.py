"""Durable local supervisor. No model or network calls on initial inventory."""
import fcntl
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
from watch_vault import WATCH_DIRS, get_note_status, VaultHandler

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


def sources(vault):
    for folder in sorted(WATCH_DIRS):
        for path in sorted((vault / folder).rglob('*.md')):
            if not path.is_symlink() and path.resolve().is_relative_to(vault.resolve()):
                yield path


def target(vault, stem):
    folder = vault / '12 French'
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
        self.review = VaultHandler(vault, ROOT/'proofread_note.py', ROOT/'translate_note_fr.py',
                                   ROOT/'editorial_review.py', ROOT/'literary_map.py')
        self.retry = {}

    def save(self):
        atomic(self.file, json.dumps(self.state, ensure_ascii=False, sort_keys=True).encode())

    def scan(self, now):
        initial = not self.state.get('initialized')
        paths = list(sources(self.vault))
        if not paths:
            raise RuntimeError('Vault missing or empty')
        before = json.dumps(self.state, sort_keys=True)
        for p in paths:
            status = get_note_status(p)
            if not status:
                continue
            ident = str(p.relative_to(self.vault))
            sig = digest(p.read_bytes())
            row = self.notes.setdefault(ident, {})
            if row.get('status') != status:
                binding = {k:row[k] for k in ('page','creating','published') if k in row}
                row.clear()
                row.update(binding)
                row.update(status=status, sig=sig)
                if status in ('done', 'ready_for_review') and not (
                        initial and status == 'done' and target(self.vault, p.stem).exists()):
                    row.update(job='translate' if status == 'done' else 'review', due=now+5)
                self.retry.pop(ident, None)
            elif row['sig'] != sig:
                row['sig'] = sig
                if row.get('job') in ('translate', 'review'):
                    row['due'] = now+5
                else:
                    row.pop('job', None)
                    logging.info('Changed in same status, awaiting new transition: %s', ident)
        edition = {str(p.relative_to(self.vault)):digest(p.read_bytes()) for p in paths
                   if get_note_status(p) == 'done'}
        if edition and self.state.get('edition') != edition:
            self.state.update(edition=edition, map_due=True)
        self.state['initialized'] = True
        if json.dumps(self.state, sort_keys=True) != before:
            self.save()
        return paths

    def translate(self, p, row):
        out = target(self.vault, p.stem)
        old = out.read_bytes() if out.exists() else None
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            draft = Path(tmp)/'translation.md'
            subprocess.run([sys.executable, str(ROOT/'translate_note_fr.py'), str(p),
                            '--output', str(draft)], check=True, timeout=1800)
            data = draft.read_bytes()
            if not data.strip() or digest(p.read_bytes()) != row['sig']:
                raise ValueError('Empty output or source changed')
            if (out.read_bytes() if out.exists() else None) != old:
                raise ValueError('French version changed during translation')
            body(data)
            if old is not None:
                row.setdefault('published',digest(old))
                atomic(self.home/'versions'/digest(old)/out.name, old)
            atomic(out, data)
            row['fr'] = digest(data)

    def tick(self, now):
        paths = self.scan(now)
        names = [key(p.stem) for p in paths]
        for p in paths:
            ident = str(p.relative_to(self.vault))
            row = self.notes.get(ident, {})
            job = row.get('job')
            if not job or max(row['due'], self.retry.get(ident, 0)) > now:
                continue
            try:
                if names.count(key(p.stem)) != 1:
                    raise ValueError('Duplicate source title')
                if get_note_status(p) != row['status'] or digest(p.read_bytes()) != row['sig']:
                    continue
                if job == 'review':
                    if not self.review.run_review_pipeline(p):
                        raise RuntimeError('Review failed')
                elif job == 'publish':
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
                    Notion(parent).sync(p.stem, body(data), previous, row, self.save)
                    row['published'] = row['fr']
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
