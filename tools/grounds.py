"""Step 4b. Works out how each ground plays: data/grounds.json.

    python3 tools/grounds.py <raw> <cache>

Help for quick and slow bowlers and the speed of the outfield are measured from Cricsheet's matches and leant on the judgement in
sources/grounds.json where few were played. Weather is the climate table of the city's Wikipedia article, for the months the
home competition is played in. Soil, pace, bounce and boundary lengths are judgement. docs/GROUNDS.md explains it."""
import collections, json, math, os, re, sys, zipfile
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import bowl_style
from wiki import pages

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding='utf-8'))
FMT = {**dict.fromkeys(('tests', 'cch', 'ssh', 'pks'), 'TEST'), **dict.fromkeys(('odis', 'odc', 'rlc'), 'ODI')}
NOT_BOWLER = {'run out', 'retired hurt', 'retired not out', 'retired out', 'obstructing the field', 'timed out', 'handled the ball', 'hit the ball twice'}
MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
SEASON = {'England': 'Apr May Jun Jul Aug Sep', 'India': 'Oct Nov Dec Jan Feb', 'Pakistan': 'Oct Nov Dec Jan', 'Australia': 'Oct Nov Dec Jan Feb Mar', 'New Zealand': 'Nov Dec Jan Feb Mar',
          'South Africa': 'Oct Nov Dec Jan Feb Mar', 'West Indies': 'Jan Feb Mar Apr', 'Sri Lanka': 'Jan Feb Mar Apr', 'ipl': 'Mar Apr May'}
LATITUDE = {'England': 52, 'India': 22, 'Pakistan': 31, 'Australia': -34, 'New Zealand': -41, 'South Africa': -30, 'West Indies': 14, 'Sri Lanka': 7}
EVIDENCE = {'share': 6000, 'wickets': 9000, 'fours': 6000}   # balls at which the measurement counts as much as the judgement


def matches_at(names, venue): return any(venue == n[1:] if n[0] == '=' else n in venue for n in names)


def count(job):
    """Balls, runs and wickets of pace and spin, and fours, for each ground and format in one file of matches."""
    path, code, grounds, kind = job; fmt = FMT.get(code, 'T20')
    out = collections.defaultdict(lambda: [0] * 3)
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if not n.endswith('.json'): continue
            m = json.loads(z.read(n)); venue = m['info'].get('venue', ''); g = next((k for k, v in grounds.items() if matches_at(v, venue)), 'elsewhere')
            reg = m['info']['registry']['people']; tot = collections.defaultdict(lambda: [0] * 3)
            for t in m.get('innings', []):
                for o in t.get('overs', []):
                    for d in o['deliveries']:
                        k = kind.get(reg.get(d['bowler'])); x = tot['four']; x[0] += 1; x[1] += d['runs']['batter'] == 4
                        if not k: continue
                        x = tot[k]; x[0] += 1; x[1] += d['runs']['batter']; x[2] += sum(w['kind'] not in NOT_BOWLER for w in d.get('wickets', []))
            for k, v in tot.items():
                x = out[g, fmt, k]
                for i in range(3): x[i] += v[i]
    return dict(out)


def number(s):
    m = re.search(r'[-−]?\d+(?:\.\d+)?', re.sub(r'<ref.*?(?:/>|</ref>)|<!--.*?-->|,', '', s, flags=re.S)); return float(m.group(0).replace('−', '-')) if m else None


def climate(text, months):
    """Averages over the season from the first climate table that has what is asked for."""
    boxes = [text[m.start():m.start() + 12000].split('\n}}')[0] for m in re.finditer(r'\{\{\s*weather ?box\s*(?=[|\n<])', text, re.I)]; out = {}
    def mean(box, *names):
        for n in names:
            v = [number(m.group(1)) for x in months if (m := re.search(r'\|\s*' + x + r'\s+' + n + r'\s*=\s*([^|\n]*)', box, re.I))]; v = [x for x in v if x is not None]
            if len(v) == len(months): return sum(v) / len(v)
        return None
    for b in boxes:
        f = lambda n: None if (v := mean(b, n)) is None else (v - 32) / 1.8
        for k, get in (('high', lambda: mean(b, 'high C') if mean(b, 'high C') is not None else f('high F')), ('low', lambda: mean(b, 'low C') if mean(b, 'low C') is not None else f('low F')),
                       ('wet', lambda: mean(b, 'rain days', 'precipitation days')), ('humidity', lambda: v if (v := mean(b, 'humidity')) is not None or (v := mean(b, 'afthumidity')) is None else v + 12), ('sun', lambda: mean(b, 'sun'))):
            if k not in out and (v := get()) is not None: out[k] = v
    return out


def daylight(lat, month):
    dec = math.radians(-23.44 * math.cos(2 * math.pi * (month * 30.4 + 25) / 365)); return 24 / math.pi * math.acos(max(-1, min(1, -math.tan(math.radians(lat)) * math.tan(dec))))


def even(values, country, spread=17, lo=3, hi=97):
    """0 to 100 with 50 as the average of the eight nations, each counting once."""
    by = collections.defaultdict(list)
    for k, v in values.items(): by[country[k]].append(v)
    mean = sum(sum(v) / len(v) for v in by.values()) / len(by); sd = math.sqrt(sum((x - mean) ** 2 for x in values.values()) / len(values))
    return {k: max(lo, min(hi, 50 + spread * (v - mean) / sd)) for k, v in values.items()}


def main(raw, cache):
    G, T = load('sources', 'grounds.json'), load('data', 'teams.json'); facts = json.load(open(os.path.join(cache, 'facts.json'))); kind = {}
    for p in load('data', 'players.json').values():
        if p['ids'].get('cricsheet') and p['bowl'] and 'bowl' not in p.get('guessed', []): kind[p['ids']['cricsheet']] = 'pace' if p['bowl'] in ('RP', 'LP') else 'spin'
    for k, f in facts.items():
        s = bowl_style((f.get('box') or {}).get('bowl') or '')
        if s: kind.setdefault(k, 'pace' if s[0] in ('RP', 'LP') else 'spin')
    names = {g: x['venues'] for g, x in G.items()}
    jobs = sorted(((os.path.join(raw, f), f[:-4], names, kind) for f in os.listdir(raw) if f.endswith('.zip')), key=lambda j: -os.path.getsize(j[0]))
    tot = collections.defaultdict(lambda: [0] * 3)
    with Pool() as pool:
        for d in pool.imap_unordered(count, jobs):
            for k, v in d.items():
                for i in range(3): tot[k][i] += v[i]
    world = collections.defaultdict(lambda: [0] * 3)
    for (g, f, k), v in tot.items():
        for i in range(3): world[f, k][i] += v[i]

    homes = collections.defaultdict(dict)       # ground -> country, and the seasons it is used in
    for t in T.values():
        if 'ground' in t: homes[t['ground']][t['kind']] = t['country']
    country = {g: next(iter(h.values())) for g, h in homes.items()}
    measured = {}
    for g in G:
        share = wk = four = 0.0; ns = nw = nf = 0
        for f in ('T20', 'ODI', 'TEST'):
            p, s, q = (tot.get((g, f, k), [0, 0, 0]) for k in ('pace', 'spin', 'four')); P, S, Q = (world[f, k] for k in ('pace', 'spin', 'four')); n = p[0] + s[0]
            if n < 200: continue
            share += n * (math.log((s[0] + 60) / (p[0] + 60)) - math.log(S[0] / P[0])); ns += n       # captains bowl what the pitch helps
            k = 400; rate = lambda x, X: math.log((x[2] + k * X[2] / X[0]) / (x[0] + k) / (X[2] / X[0]))
            wk += n * (rate(s, S) - rate(p, P)); nw += n; four += q[0] * math.log((q[1] + 1) / q[0] / (Q[1] / Q[0])); nf += q[0]
        measured[g] = {'share': share / ns if ns else 0, 'wickets': wk / nw if nw else 0, 'fours': four / nf if nf else 0, 'balls': ns}
    z = {}
    for k in ('share', 'wickets', 'fours'):
        v = {g: m[k] for g, m in measured.items() if m['balls'] > 3000}; e = even(v, country); fit = lambda x, a=min(v, key=v.get), b=max(v, key=v.get): e[a] + (x - v[a]) * (e[b] - e[a]) / (v[b] - v[a]); z[k] = fit
    # the climate tables; a template on the page is read as its own page
    cities = sorted({x['climate'] for x in G.values()}); text = {c: p['text'] for c, p in pages(cities).items()}; inner = {c: ['Template:' + m for m in re.findall(r'\{\{\s*([^{}|\n]*[^\s{}|] ?weather ?box)', text[c], re.I)] or ['Template:' + c + ' weatherbox'] for c in cities}
    more = {k: p['text'] for k, p in pages(sorted({t for v in inner.values() for t in v})).items()}
    for c in cities: text[c] = '\n}}\n'.join([more[t] for t in inner[c] if t in more] + [text[c]])
    raw_w, key_country = {}, {}
    for g, h in homes.items():
        for kindof, land in h.items():
            season = 'ipl' if kindof == 'franchise' else land; months = SEASON[season].split(); w = climate(text[G[g]['climate']], months); w['light'] = sum(daylight(LATITUDE[land], MONTHS.index(m)) for m in months) / len(months); raw_w[g, kindof] = w; key_country[g, kindof] = land
    gaps = {}
    def fill(field, fallback=None):
        by = collections.defaultdict(list)
        for k, w in raw_w.items():
            if field in w: by[key_country[k], k[1]].append(w[field])
        for k, w in raw_w.items():
            if field not in w: v = by.get((key_country[k], k[1])) or by.get((key_country[k], 'club')) or [fallback]; gaps.setdefault(k[0], set()).add(field); w[field] = sum(v) / len(v)
    for w in raw_w.values():
        if 'sun' in w: w['cloudy'] = 1 - min(1, w['sun'] / 30.4 / w['light'])
    fill('high'); fill('low'); fill('wet'); fill('humidity', 72); fill('cloudy', 0.5)
    cloud, wet, damp = (even({k: f(w) for k, w in raw_w.items()}, key_country) for f in (lambda w: w['cloudy'] + w['wet'] / 90, lambda w: w['wet'] * (1.25 if w['high'] < 24 else 1), lambda w: w['humidity']))
    # dew needs damp air, a clear sky and a night that cools quickly but not to near freezing
    dew = even({k: w['humidity'] / 100 * (1.3 - w['cloudy']) * min(14, w['high'] - w['low']) * max(0.3, min(1, (w['low'] - 2) / 12)) for k, w in raw_w.items()}, key_country, 14)
    out = {}
    def mix(guess, seen, balls, need, most=1.0):     # a county's own spinner is not the pitch, so even a well-used ground is only half measured
        k = most * balls / (need + balls); return guess * (1 - k) + seen * k
    for (g, kindof), w in raw_w.items():
        x, m = G[g], measured[g]; n = m['balls']
        slow = 0.6 * z['share'](m['share']) + 0.4 * z['wickets'](m['wickets']); need = (EVIDENCE['share'] + EVIDENCE['wickets']) / 2
        turn = mix(x['turn'], max(5, min(95, slow)), n, need, 0.55); seam = mix(x['seam'], max(5, min(95, 100 - slow)), n, need, 0.4)
        play = {'soil': x['soil'], 'seam': seam, 'pace': x['pace'], 'bounce': x['bounce'], 'turn': turn, 'cloud': cloud[g, kindof], 'humidity': damp[g, kindof], 'dew': dew[g, kindof], 'rain': wet[g, kindof],
                'outfield': mix(50, max(10, min(90, z['fours'](m['fours']))), n, EVIDENCE['fours'], 0.6), 'temp': w['high'], 'straight': x['straight'], 'square': x['square']}
        out.setdefault(g, {'climate': x['climate'], 'balls': n, 'filled': sorted(gaps.get(g, []))})[kindof] = {k: v if isinstance(v, str) else int(round(v)) for k, v in play.items()}
    with open(os.path.join(ROOT, 'data', 'grounds.json'), 'w', encoding='utf-8') as f: f.write('{\n' + ',\n'.join(' %s: %s' % (json.dumps(k, ensure_ascii=False), json.dumps(out[k], ensure_ascii=False)) for k in G) + '\n}\n')
    print(len(out), 'grounds;', sum(v['balls'] == 0 for v in out.values()), 'without a ball in Cricsheet')


if __name__ == '__main__': main(*sys.argv[1:3])
