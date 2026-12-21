"""Read-only concordance for a local vault. Emit JSON Lines to stdout."""
import argparse
import json
import re
from collections import defaultdict
from atlas import corpus, MOTIFS
from pathlib import Path


def rows(vault):
    for path, sha, parts in corpus(vault):
        for line, quote in parts:
            yield dict(note=path+'.md',sha256=sha,line=line,quote=quote)


def echoes(items, size):
    index = defaultdict(dict)
    for row in items:
        words = re.findall(r"[^\W\d_]+",row['quote'].casefold())
        for i in range(len(words)-size+1):
            phrase = ' '.join(words[i:i+size])
            index[phrase].setdefault(row['note'],row)
    for phrase,hits in sorted(index.items(),key=lambda pair:(-len(pair[1]),pair[0])):
        if len(hits)>1:
            yield {'phrase':phrase,'sources':list(hits.values())}


def query(vault, args):
    records = rows(vault)
    if args.echoes:
        yield from echoes(records,args.echoes)
        return
    for row in records:
        if args.find and args.find.casefold() not in row['quote'].casefold():
            continue
        if args.motif and not re.search(MOTIFS[args.motif],row['quote'],re.I):
            continue
        if args.note and Path(row['note']).stem.casefold()!=args.note.casefold():
            continue
        yield row


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('vault',type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--find')
    group.add_argument('--echoes',type=int,choices=range(2,11))
    group.add_argument('--motif',choices=list(MOTIFS))
    group.add_argument('--note')
    args = parser.parse_args()
    for item in query(args.vault,args):
        print(json.dumps(item,ensure_ascii=False))
