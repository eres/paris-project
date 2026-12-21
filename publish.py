"""Only publish French Markdown to direct children of the configured Notes page."""
import json
import fcntl
from pathlib import Path
import os
import re
import subprocess
import time
import unicodedata
import urllib.request
from urllib.parse import urlencode
from translate_note_fr import split_frontmatter


def body(data):
    raw = data.decode('utf-8-sig').strip()
    _, text = split_frontmatter(raw)
    if not text.strip() or text.startswith('---') or '<think>' in text or '```' in text:
        raise ValueError('Check French output')
    return text.strip()


def normalized(text):
    return unicodedata.normalize('NFC', re.sub(r'</?i>', '*', text).strip().replace('\r\n','\n'))


class Notion:
    def __init__(self, parent):
        self.parent = parent
        self.guard = lambda: True
        self.token = os.getenv('NOTRE_PARIS_TOKEN')
        if not self.token:
            self.token = subprocess.check_output(
                ['/usr/bin/security','find-generic-password','-s','NotreParis.Notion',
                 '-a',parent,'-w'], text=True, timeout=15, stderr=subprocess.DEVNULL).strip()

    def request(self, route, payload=None, method=None):
        time.sleep(0.4)
        req = urllib.request.Request('https://api.notion.com/v1/'+route,
            data=json.dumps(payload).encode() if payload else None, method=method,
            headers={'Authorization':'Bearer '+self.token,'Notion-Version':'2026-12-01',
                     'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)

    def children(self):
        cursor = None
        while True:
            query = '?' + urlencode({'start_cursor':cursor}) if cursor else ''
            data = self.request(f'blocks/{self.parent}/children'+query)
            for item in data['results']:
                if item['type']=='child_page':
                    yield item['id'], item['child_page']['title']
            if not data['has_more']:
                break
            cursor = data['next_cursor']

    def read(self, pid):
        result = self.request(f'pages/{pid}/markdown')
        if result.get('truncated') or result.get('unknown_block_ids'):
            raise ValueError('Incomplete remote content')
        return result['markdown']

    def check(self, text):
        if not getattr(self, 'guard', lambda: True)():
            raise ValueError('Local edition changed')
        if re.search(r'(?mi)^(?:---|status:|tags:|aliases:|<page|<database|%%)', text):
            raise ValueError('Possible metadata')
        subprocess.run([str(Path(__file__).with_name('french'))], input=text.encode(),
                           check=True, timeout=15)

    def sync(self, stem, text, previous, record, save):
        folder = Path.home()/'Library/Application Support/NotreParis'
        folder.mkdir(parents=True, exist_ok=True)
        with (folder/'publish.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return self._sync(stem, text, previous, record, save)

    def _sync(self, stem, text, previous, record, save):
        numbers, names = {}, {}
        wanted = normalized(stem).casefold()
        for pid, title in self.children():
            match = re.fullmatch(r'(\d+)\.\s+(.+)', normalized(title))
            if not match:
                if normalized(title).casefold() == wanted:
                    raise ValueError('Unnumbered page already exists')
                continue
            number, name = int(match[1]), match[2].casefold()
            if number in numbers or name in names:
                raise ValueError('Ambiguous index')
            numbers[number] = pid
            names[name] = pid
        pid = names.get(wanted)
        number = next((n for n, page in numbers.items() if page == pid), None)
        if record.get('number') and number != record['number']:
            raise ValueError('Page number changed')
        if pid and record.get('creating') and normalized(record['creating']) != normalized(f'{number}. {stem}'):
            raise ValueError('Uncertain page identity')
        if record.get('page') and record['page'] != pid:
            raise ValueError('Page renamed, missing or replaced')
        if pid is None:
            if record.get('creating') or not numbers or previous:
                raise ValueError('Check missing page or uncertain create')
            self.check(text)
            number = max(numbers)+1
            title = f'{number}. {stem}'
            record['creating'] = title
            save()
            created = self.request('pages',{'parent':{'page_id':self.parent},
                'properties':{'title':{'title':[{'type':'text','text':{'content':title}}]}},
                'markdown':text})
            pid = created['id']
        record['number'] = number
        record['page'] = pid
        save()
        route = f'pages/{pid}/markdown'
        current = self.read(pid)
        if normalized(current) != normalized(text):
            if not previous or normalized(current) != normalized(previous):
                raise ValueError('Remote edits require review')
            self.check(text)
            self.request(route,{'type':'update_content','update_content':{
                'content_updates':[{'old_str':current,'new_str':text}]}},'PATCH')
            if normalized(self.read(pid)) != normalized(text):
                raise ValueError('Publication could not be verified')
        record.pop('creating',None)
        return pid
