#!/usr/bin/env python3
"""Maintain the model catalog stored in index.html and models.csv.

  catalog.py find TEXT        list entries whose creator or name contains TEXT
  catalog.py recent [N]       list the N newest dated entries (default 40)
  catalog.py labs             list creators and their entry counts
  catalog.py add FILE.json    validate and add a list of entries
  catalog.py params FILE.json fill in missing parameter counts on existing entries
  catalog.py build            rewrite the feed, latest page and sitemap (add and params do this too)
  catalog.py check            verify that index.html and the generated files agree

An entry needs name, lab, date (YYYY-MM-DD) and source (https URL).
Optional: ctx (tokens), open (true/false), params ("8B"), note, internal (true).
Set "new_lab": true when the creator is not in the catalog yet.
The params file is a list of {"lab": ..., "name": ..., "params": "8B"}.
"""
import datetime, html, json, re, sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
PAGE, CSV = ROOT / 'index.html', ROOT / 'models.csv'
PREFIX = 'const data='
SITE = 'https://v3ai.github.io/model-atlas/'
HEADER = ('Model,Creator,Status,Date,Date type,Context (tokens),Parameters,Weights,Source,Notes,'
          'Text Arena rank,Text Arena rating,Tested configuration')
TYPES = {'name': str, 'lab': str, 'date': str, 'ctx': int, 'open': bool, 'params': str,
         'source': str, 'note': str, 'internal': bool, 'new_lab': bool}
SIZE = re.compile(r'(0|[1-9]\d{0,3})(\.\d{1,2})?[KMBT]')
ORDER = ['name', 'lab', 'date', 'ctx', 'open', 'params', 'source', 'note', 'internal']


def load():
    page = PAGE.read_bytes().decode('utf-8')
    lines = [l for l in page.split('\n') if l.startswith(PREFIX)]
    if len(lines) != 1 or not lines[0].endswith('];'):
        sys.exit('index.html: expected exactly one "const data=[...];" line')
    return page, lines[0], json.loads(lines[0][len(PREFIX):-1])


def clean(text):
    return re.sub(r'[^a-z0-9\u0080-\uffff]+', '', text.lower().replace('+', 'plus'))


def to_csv(data):
    """Match the page's own CSV download."""
    def cell(value):
        if value is None:
            value = ''
        text = re.sub(r'^([=+@-])', r"'\1", str(value))
        return '"' + text.replace('"', '""') + '"'
    rows = [HEADER]
    for d in data:
        internal, date, arena = d.get('internal'), d.get('date'), d.get('arena') or {}
        kind = '' if not date else 'Disclosure' if internal else \
            'Listed' if 'openrouter.ai/' in d['source'] else 'Release or publication'
        weights = {None: '', True: 'Open', False: 'Closed'}[d.get('open')]
        rows.append(','.join(map(cell, [
            d['name'], d['lab'], 'Internal' if internal else 'Public', date, kind, d.get('ctx') or '',
            d.get('params'), weights, d['source'], d.get('note'),
            arena.get('rank'), arena.get('rating'), arena.get('configuration')])))
    return '\r\n'.join(rows)


def link(d):
    """The model's address on the map. Must match address() in index.html."""
    return SITE + '#' + quote(clean(d['lab']), safe='') + '/' + quote(clean(d['name']), safe='')


def facts(d):
    weights = {None: '', True: 'open weights', False: 'closed weights'}[d.get('open')]
    context = f"{d['ctx']:,} token context" if d.get('ctx') else ''
    size = d['params'] + ' parameters' if d.get('params') else ''
    return ', '.join(x for x in (size, weights, context) if x)


def extras(data):
    """Pages built from the catalog. They depend only on its content, so check can compare them."""
    e = lambda text: html.escape(str(text))
    dated = sorted((d for d in data if d.get('date') and not d.get('internal')),
                   key=lambda d: d['date'], reverse=True)
    newest = dated[0]['date']
    since = (datetime.date.fromisoformat(newest) - datetime.timedelta(days=30)).isoformat()
    recent = [d for d in dated if d['date'] >= since]
    feed = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom">',
            '<title>Model Atlas: new language models</title>', f'<id>{SITE}</id>',
            f'<link href="{SITE}"/>', f'<link rel="self" href="{SITE}feed.xml"/>',
            f'<updated>{newest}T00:00:00Z</updated>', '<author><name>Model Atlas</name></author>']
    for d in recent[:60]:
        text = '. '.join(x for x in (facts(d), d.get('note', '').rstrip('.')) if x)
        feed.append(f"<entry><title>{e(d['lab'])}: {e(d['name'])}</title><id>{e(link(d))}</id>"
                    f"<link href=\"{e(link(d))}\"/><link rel=\"related\" href=\"{e(d['source'])}\"/>"
                    f"<updated>{d['date']}T00:00:00Z</updated><summary>{e(text)}</summary></entry>")
    feed.append('</feed>')
    about = f'{len(recent)} language models released in the 30 days to {newest}, with sizes, weights and sources.'
    page = ['<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>Latest LLM releases · Model Atlas</title>', f'<meta name="description" content="{about}">',
            f'<link rel="canonical" href="{SITE}latest.html">',
            '<link rel="alternate" type="application/atom+xml" title="Model Atlas: new models" href="feed.xml">',
            '<meta property="og:title" content="Latest LLM releases · Model Atlas">',
            f'<meta property="og:description" content="{about}">',
            f'<meta property="og:url" content="{SITE}latest.html">',
            f'<meta property="og:image" content="{SITE}preview.jpg">',
            '<meta name="twitter:card" content="summary_large_image">',
            '<style>body{margin:0 auto;max-width:760px;padding:32px 20px 80px;background:#0e0f15;color:#d9d9e6;'
            'font:16px/1.55 Inter,system-ui,sans-serif}h1,h3{color:#fff}h2{margin-top:40px;font-size:1rem;'
            'color:#b5a4ff}h3{margin:22px 0 2px;font-size:1.05rem}p{margin:2px 0}a{color:#b5a4ff}'
            '.facts{color:#a3a4b5;font-size:.92rem}</style>', '</head>', '<body>', '<h1>Latest LLM releases</h1>',
            f'<p>{about}</p>', '<p><a href="./">Explore the full map</a> · <a href="feed.xml">Atom feed</a> · '
            '<a href="models.csv">Full catalog (CSV)</a></p>']
    day = ''
    for d in recent:
        if d['date'] != day:
            day = d['date']
            page.append(f'<h2><time datetime="{day}">{day}</time></h2>')
        page.append(f"<h3>{e(d['name'])}</h3>")
        page.append(f"<p class=\"facts\">{e(' · '.join(x for x in (d['lab'], facts(d)) if x))}</p>")
        if d.get('note'):
            page.append(f"<p>{e(d['note'])}</p>")
        page.append(f"<p><a href=\"{e(link(d))}\">On the map</a> · <a href=\"{e(d['source'])}\">Source</a></p>")
    page += ['</body>', '</html>']
    urls = ''.join(f'<url><loc>{SITE}{name}</loc><lastmod>{newest}</lastmod></url>' for name in ('', 'latest.html'))
    sitemap = ['<?xml version="1.0" encoding="utf-8"?>',
               f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>']
    return {name: '\n'.join(lines) + '\n' for name, lines in
            (('feed.xml', feed), ('latest.html', page), ('sitemap.xml', sitemap))}


def build(data):
    for name, text in extras(data).items():
        (ROOT / name).write_bytes(text.encode('utf-8'))


def problems(entry, data, labs):
    if not isinstance(entry, dict):
        return ['not an object']
    out = [f'unknown field {k}' for k in entry if k not in TYPES]
    out += [f'{k} must be {t.__name__}' for k, t in TYPES.items() if k in entry and type(entry[k]) is not t]
    out += [f'missing {k}' for k in ('name', 'lab', 'date', 'source') if not entry.get(k)]
    if out:
        return out
    for k in ('name', 'lab', 'params', 'note', 'source'):
        limit = 300 if k in ('note', 'source') else 80
        text = entry.get(k, '')
        if len(text) > limit or text != text.strip() or re.search(r'[\x00-\x1f<>]', text):
            out.append(f'{k} is too long or has invalid characters')
    try:
        day = datetime.date.fromisoformat(entry['date'])
        if day.isoformat() != entry['date']:
            raise ValueError
        if day > datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=1):
            out.append('date is in the future')
    except ValueError:
        out.append('date must be YYYY-MM-DD')
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/\S*)?', entry['source']):
        out.append('source must be an https URL')
    if entry.get('params') and not SIZE.fullmatch(entry['params']):
        out.append('params must look like 8B, 1.7B, 350M or 1.2T')
    if entry.get('ctx', 0) < 0:
        out.append('ctx must not be negative')
    if entry['lab'] not in labs:
        close = [l for l in labs if clean(l) == clean(entry['lab'])]
        if close:
            out.append(f'creator is spelled "{close[0]}" in the catalog')
        elif not entry.get('new_lab'):
            out.append('creator is not in the catalog; check "labs", or set "new_lab": true')
    if any(clean(d['name']) == clean(entry['name']) and clean(d['lab']) == clean(entry['lab']) for d in data):
        out.append('already in the catalog')
    return out


def save(page, line, data):
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    page = page.replace(line, PREFIX + text + ';')
    month = datetime.datetime.now(datetime.timezone.utc).strftime('%B %Y')
    page = re.sub(r'The [A-Z][a-z]+ \d{4} snapshot combines', f'The {month} snapshot combines', page)
    PAGE.write_bytes(page.encode('utf-8'))
    CSV.write_bytes(to_csv(data).encode('utf-8'))
    build(data)


def params(path):
    page, line, data = load()
    entries = {(d['lab'], d['name']): d for d in data}
    changed = failed = 0
    for item in json.loads(Path(path).read_text('utf-8')):
        d, size = entries.get((item['lab'], item['name'])), item['params']
        why = 'not in the catalog' if d is None else 'already has ' + d['params'] if d.get('params') else \
            '' if SIZE.fullmatch(size) else f'bad size {size}'
        if why:
            failed += 1
            print('REJECTED', item['lab'], '-', item['name'], '-', why)
            continue
        d['params'] = size
        changed += 1
    if failed:
        sys.exit('Nothing was written. Fix or remove the rejected entries.')
    save(page, line, data)
    print(f'Filled in {changed} parameter counts.')


def add(path):
    page, line, data = load()
    new = json.loads(Path(path).read_text('utf-8'))
    if not isinstance(new, list):
        sys.exit('expected a JSON list of entries')
    if len(new) > 40:
        sys.exit('refusing to add more than 40 entries at once')
    failed = False
    for entry in new:
        bad = problems(entry, data, {d['lab'] for d in data})
        if bad:
            failed = True
            print('REJECTED', entry.get('name') if isinstance(entry, dict) else entry, '-', '; '.join(bad))
            continue
        item = {k: entry[k] for k in ORDER if k in entry and entry[k] not in ('', None)}
        if not item.get('internal'):
            item.pop('internal', None)
        same = bool(item.get('internal'))
        at = next((i for i, d in enumerate(data)
                   if bool(d.get('internal')) == same and (d.get('date') or '') <= item['date']), len(data))
        data.insert(at, item)
        print('OK', item['lab'], '-', item['name'])
    if failed:
        sys.exit('Nothing was written. Fix or remove the rejected entries.')
    if not new:
        return print('Nothing to add.')
    save(page, line, data)
    print(f'Added {len(new)}. The catalog now has {len(data)} entries.')


def show(items):
    for d in items:
        print(d.get('date') or '----------', '|', d['lab'], '|', d['name'], '|', d['source'])


def main():
    args = sys.argv[1:]
    command = args[0] if args else ''
    if command == 'add' and len(args) == 2:
        return add(args[1])
    if command == 'params' and len(args) == 2:
        return params(args[1])
    data = load()[2]
    if command == 'find' and len(args) > 1:
        term = clean(' '.join(args[1:]))
        show(d for d in data if term in clean(d['lab'] + d['name']))
    elif command == 'recent':
        dated = sorted((d for d in data if d.get('date')), key=lambda d: d['date'], reverse=True)
        show(dated[:int(args[1]) if len(args) > 1 else 40])
    elif command == 'labs':
        counts = {}
        for d in data:
            counts[d['lab']] = counts.get(d['lab'], 0) + 1
        for lab in sorted(counts, key=lambda l: (-counts[l], l)):
            print(counts[lab], lab)
    elif command == 'build':
        build(data)
    elif command == 'check':
        if CSV.read_bytes().decode('utf-8') != to_csv(data):
            sys.exit('models.csv does not match index.html')
        for name, text in extras(data).items():
            if not (ROOT / name).exists() or (ROOT / name).read_bytes().decode('utf-8') != text:
                sys.exit(f'{name} is out of date; run "catalog.py build"')
        keys = {(clean(d['lab']), clean(d['name'])) for d in data}
        print(f'OK: {len(data)} entries, {len(data) - len(keys)} possible duplicates')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
