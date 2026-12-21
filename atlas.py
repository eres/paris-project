"""Rebuildable Obsidian motif notes. No edits to source notes."""
import re
import sys
from pathlib import Path
from daily import atomic, digest, get_note_status, sources

MARK = '<!-- NP atlas v1 -->'
MOTIFS = {
    'Luz y ventanas': r'\b(?:ventana\w*|brillo|reflejo|opacidad|deslumbr\w*|luz)\b',
    'Distancia entre voces': r'\b(?:acercarse|sonido\w*|silencio\w*|palabras|voces|bulla)\b',
    'El aire compartido': r'\b(?:respir\w*|jadeando|aire tibio|aliento)\b',
    'La espera': r'\b(?:espera|esperaba\w*|esperar|esperábamos|demora\w*)\b',
    'Ritmos del trayecto': r'\b(?:pasos|camina\w*|descend\w*|ascens\w*|ascend\w*|descenso|escaleras|subía)\b',
    'Gestos de compañía': r'\b(?:abrazo\w*|abrazado\w*|compart\w*|regal\w*|para mí|amigos|manos vacías)\b',
    'Interiores y calle': r'\b(?:umbral|puerta\w*|entrada|salida|balcón|barandal|vestíbulo)\b',
    'Lectura y escritura': r'\b(?:libros?|lectura\w*|leer\w*|leía\w*|escrib\w*|versos|poemas?|biblioteca)\b',
}
# A reading is shown only while its paired evidence remains present.
READINGS = [
    ('Distancia entre voces', 'acercarse', 'bulla', 'acercarse', 'esfuman',
     'La música obliga a reducir la distancia entre desconocidos. En la plaza, las palabras se pierden apenas dichas y los cuerpos repiten el gesto. ¿Qué le hace a la intimidad que el exceso y la pérdida de sonido tengan el mismo efecto?'),
    ('Luz y ventanas', 'evadir el brillo', '', 'entrar el brillo', '',
     'Una escena deja entrar la claridad que la otra intenta evitar. Conviene leer juntas la decisión de apagar las luces y la de cerrar los ojos. ¿Quién elige en cada caso cuánto de la calle participa en la noche?'),
    ('Luz y ventanas', 'bandera', 'ventana', 'reflejo', 'ventana',
     'En un cristal se cuelga una señal para que otros encuentren al grupo. El otro devuelve al viajero su propia figura. La ventana cambia de destinatario.'),
    ('El aire compartido', 'respiración', 'tráfico', 'respiración', 'dibujos',
     'La respiración se aquieta al entrar al jardín y al detenerse ante los dibujos. En un caso retrocede el tráfico. En el otro, la atención se posa en lo que hizo un amigo. ¿Cuánto de ese reposo se debe a la presencia de alguien?'),
    ('El aire compartido', 'aire tibio', '', 'jadeando', '',
     'En la sala de lectura, respirar vuelve perceptibles a los demás. En la caminata, el esfuerzo separa al que jadea del que todavía puede hacer algo por su compañero.'),
    ('Distancia entre voces', 'atrapado', 'sonido', 'salida', 'sonido',
     'Dentro de una misma vivienda el sonido encuentra dos destinos. La separación entre cuartos protege lo íntimo mientras las ventanas dejan escapar la fiesta.'),
]


def corpus(vault):
    for p in sources(vault):
        if get_note_status(p) != 'done':
            continue
        raw = p.read_bytes()
        lines = raw.decode('utf-8-sig').splitlines()
        start = next(i for i,x in enumerate(lines[1:],1) if x.strip()=='---')+1
        passages = [(i,s.strip()) for i,line in enumerate(lines[start:],start+1)
                    for s in re.split(r'(?<=[.!?…])\s+',line) if s.strip()]
        yield str(p.relative_to(vault))[:-3], digest(raw), passages


def link(name):
    return '[['+name+'|'+name.split('/')[-1]+']]'


def render(vault, folder):
    docs = list(corpus(vault))
    if folder.is_symlink():
        raise ValueError('Unsafe atlas path')
    if not docs and not folder.exists():
        return {}
    inventory = {name:[] for name,_,_ in docs}
    files = {}
    index = ['# Vasos comunicantes',f'{len(docs)} notas terminadas. Las coincidencias son pistas de lectura. Las interpretaciones son hipótesis.','## Motivos']
    for motif, pattern in MOTIFS.items():
        matches = [(name,i,s) for name,_,parts in docs for i,s in parts if re.search(pattern,s,re.I)]
        names = {x[0] for x in matches}
        if len(names)<2:
            continue
        ref = link('10 Literary Map/Vasos/'+motif)
        index.append(f'- {ref} · {len(names)} notas')
        lines = ['# '+motif]
        for theme,a,b,c,d,reading in READINGS:
            if theme != motif:
                continue
            def find(x,y):
                return next((m for m in matches if x in m[2].lower() and y in m[2].lower()),None)
            pair = find(a,b), find(c,d)
            if all(pair) and pair[0][0]!=pair[1][0]:
                lines += ['## Hipótesis · '+link(pair[0][0])+' ↔ '+link(pair[1][0]),reading]
                for name,i,s in pair:
                    lines.append(f'> {s}\n>\n> {link(name)} · línea {i}')
        lines += ['## Pasajes para contrastar']
        for name in sorted(names):
            inventory[name].append(ref)
            lines.append('### '+link(name))
            lines.extend(f'> {s}\n>\n> Línea {i}' for n,i,s in matches if n==name)
        files[motif] = lines
    index.append('## Recorridos por nota')
    for name,refs in inventory.items():
        index.append(link(name)+' → '+(' · '.join(refs) or 'Sin coincidencias compartidas'))
    files['Vasos comunicantes'] = index
    for old in folder.glob('*.md'):
        if old.is_symlink():
            raise ValueError('Unsafe atlas file')
        content = old.read_bytes()
        if content.startswith(MARK.encode()):
            header, _, payload = content.partition(b'\n')
            if header != (MARK + ' <!-- ' + digest(payload) + ' -->').encode():
                raise ValueError('Check existing or edited atlas file: '+old.name)
    for name,lines in files.items():
        path = folder/(name+'.md')
        if path.is_symlink() or path.exists() and not path.read_text().startswith(MARK):
            raise ValueError('Existing author file: '+name)
        payload = ('\n\n'.join(lines)+'\n').encode()
        data = (MARK + ' <!-- ' + digest(payload) + ' -->\n').encode() + payload
        if not path.exists() or path.read_bytes()!=data:
            atomic(path,data)
    for p in folder.glob('*.md'):
        if p.stem not in files and p.read_text().startswith(MARK):
            p.replace(p.with_suffix('.md.'+digest(p.read_bytes())+'.previous'))
    return inventory


if __name__ == '__main__':
    vault = Path(sys.argv[1]).resolve()
    dest = Path(sys.argv[2]) if len(sys.argv)>2 else vault/'10 Literary Map/Vasos'
    if len(sys.argv) == 2 and dest.resolve() != dest:
        raise ValueError('Unsafe atlas directory')
    render(vault,dest)
