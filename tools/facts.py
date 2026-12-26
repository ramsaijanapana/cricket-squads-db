"""Step 2. Birth dates and article names from Wikidata, batting hand, bowling style and role from the infobox of the English Wikipedia article.

Writes <cache>/facts.json, keyed by the player's Cricsheet identifier. Only facts are kept, never text."""
import csv, difflib, json, os, pickle, re, sys, unicodedata, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki import pages, sparql

ACTIVE = '2020-01-01'
def plain(s):
    s = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'\{\{\s*post-nominals[^}]*\}\}|\{\{\s*lang[^}]*\}\}', '', s, flags=re.I)
    s = re.sub(r'\{\{(?:nowrap|small|ubl|plainlist|hlist|unbulleted list)\|', '', s, flags=re.I)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    return re.sub(r"\s+", ' ', re.sub(r"'''?|<br ?/?>|\{\{|\}\}", ' ', s)).strip()
def field(text, *names):
    for n in names:
        m = re.search(r'^\s*\|\s*' + n + r'\s*=[ \t]*(.*?)(?=^\s*\||^\s*\}\})', text, re.M | re.S | re.I)
        if m and plain(m.group(1)): return plain(m.group(1))
    return ''
def infobox(text):
    i = re.search(r'\{\{\s*Infobox cricketer', text, re.I)
    if not i: return None
    t = text[i.start():i.start() + 9000]; out = {}
    if re.search(r'^\s*\|\s*female\s*=\s*(true|yes|y)', t, re.M | re.I): return {'female': True}
    out['name'] = field(t, 'name'); out['full'] = field(t, 'fullname') or field(t, 'full_name'); out['bat'] = field(t, 'batting'); out['bowl'] = field(t, 'bowling'); out['role'] = field(t, 'role'); out['country'] = field(t, 'country'); out['club1'] = field(t, 'club1')
    m = re.search(r'\{\{\s*birth[ _-]date(?:[ _]and[ _]age)?\s*\|([^}]*)\}\}', t, re.I)
    if m:
        n = [int(x) for x in m.group(1).split('|') if x.strip().isdigit()]
        if len(n) >= 3: out['born'] = '%04d-%02d-%02d' % tuple(n[:3])
    return out
def main(raw, cache):
    scan = pickle.load(open(os.path.join(cache, 'scan.pickle'), 'rb')); active = {a[3] for a in scan['apps'] if a[0] >= ACTIVE}
    people = {r['identifier']: r for r in csv.DictReader(open(os.path.join(raw, 'people.csv')))}
    wd = {}
    for b in sparql('SELECT ?c ?i ?d ?pr ?a WHERE { ?i wdt:P2697 ?c . OPTIONAL { ?i p:P569/psv:P569 ?n . ?n wikibase:timeValue ?d; wikibase:timePrecision ?pr } OPTIONAL { ?a schema:about ?i; schema:isPartOf <https://en.wikipedia.org/> } }'):
        e = wd.setdefault(b['c']['value'], {'wikidata': b['i']['value'].rsplit('/', 1)[1]})
        if b.get('pr', {}).get('value') == '11': e.setdefault('born', b['d']['value'][:10])
        if 'a' in b: e['article'] = urllib.parse.unquote(b['a']['value'].rsplit('/wiki/', 1)[1]).replace('_', ' ')
    out = {}
    for p in active:
        r = people.get(p); e = {'name': r['unique_name'] if r else ''}; out[p] = e
        for k in ('key_cricinfo', 'key_cricinfo_2', 'key_cricinfo_3'):
            if r and r[k]: e.setdefault('cricinfo', r[k]); e.update(wd.get(r[k], {}))
    arts = sorted({e['article'] for e in out.values() if 'article' in e}); got = pages(arts, 0); wrong = []
    for e in out.values():
        g = got.get(e.get('article'))
        if g:
            box = infobox(g['text'])
            words = lambda s: set(re.findall(r'[a-z]{3,}', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()))
            mine, theirs = words(e['name']), words(e['article']) | words((box or {}).get('name', '')) | words((box or {}).get('full', ''))
            same = not mine or any(difflib.SequenceMatcher(None, a, b).ratio() > .74 for a in mine for b in theirs)
            if box and (box.get('female') or not same):   # the database link points at somebody else
                for k in ('article', 'born', 'wikidata'): e.pop(k, None)
                wrong.append(e['name'] + ' > ' + ', '.join(sorted(theirs)))
            elif box: e['box'] = box
    json.dump(out, open(os.path.join(cache, 'facts.json'), 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    print('links to somebody else:', wrong)
    f = list(out.values()); print(len(f), 'active;', sum('wikidata' in e for e in f), 'on Wikidata;', sum('born' in e for e in f), 'dated;', sum('box' in e for e in f), 'with an infobox;', sum(bool(e.get('box', {}).get('bat')) for e in f), 'with a batting hand')
if __name__ == '__main__': main(*sys.argv[1:3])
