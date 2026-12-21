"""Only publish French Markdown to direct children of the configured Notes page."""
import json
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
        self.token = os.getenv('NOTRE_PARIS_TOKEN')
        if not self.token:
            self.token = subprocess.check_output(
                ['/usr/bin/security','find-generic-password','-s','NotreParis.Notion',
                 '-a',parent,'-w'], text=True, stderr=subprocess.DEVNULL).strip()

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

    def sync(self, stem, text, previous, record, save):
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
        if record.get('page') and record['page'] != pid:
            raise ValueError('Page renamed, missing or replaced')
        if pid is None:
            if record.get('creating') or not numbers or previous:
                raise ValueError('Check missing page or uncertain create')
            title = f'{max(numbers)+1}. {stem}'
            record['creating'] = title
            save()
            created = self.request('pages',{'parent':{'page_id':self.parent},
                'properties':{'title':{'title':[{'type':'text','text':{'content':title}}]}},
                'markdown':text})
            pid = created['id']
        record['page'] = pid
        save()
        route = f'pages/{pid}/markdown'
        current = self.read(pid)
        if normalized(current) != normalized(text):
            if not previous or normalized(current) != normalized(previous):
                raise ValueError('Remote edits require review')
            self.request(route,{'type':'update_content','update_content':{
                'content_updates':[{'old_str':current,'new_str':text}]}},'PATCH')
            if normalized(self.read(pid)) != normalized(text):
                raise ValueError('Publication could not be verified')
        record.pop('creating',None)
        return pid
