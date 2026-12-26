"""Step 6. Checks data/ and packs/ without the network. Exits with 1 and says why if anything is wrong.

The game checks a pack again when it is imported (docs/SQUAD_PACK.md); this finds mistakes before a pack is published."""
import collections, datetime, glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load = lambda p: json.load(open(os.path.join(ROOT, p), encoding='utf-8'))
bad = []
def need(ok, msg):
    if not ok: bad.append(msg)

KEY = re.compile(r'^[a-z0-9-]{1,40}$')
STYLES = {'opener': None, 'top order': None, 'middle order': None, 'finisher': None, 'keeper': None, 'batting all-rounder': 'RP LP OB LB SLA LW', 'bowling all-rounder': 'RP LP OB LB SLA LW',
          'fast bowler': 'RP LP', 'swing bowler': 'RP LP', 'seam bowler': 'RP LP', 'off-spinner': 'OB', 'leg-spinner': 'LB', 'left-arm spinner': 'SLA', 'wrist-spinner': 'LW'}
CAREERS = {'int|TEST', 'int|ODI', 'int|T20', 'fr|T20', 'dom|TEST', 'dom|ODI', 'dom|T20'}
MAX = {'c': 26, 'f': 25, 'n': 20}

def light(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
def contrast(a, b): a, b = sorted((light(a), light(b))); return (b + 0.05) / (a + 0.05)

def person(k, p, today, where):
    at = f'{where}: {k}'
    need(KEY.match(k), f'{at}: bad key'); need(len(p['first']) <= 24 and 2 <= len(p['last']) <= 24, f'{at}: name too long or too short')
    need(not re.search(r'[<>\d_|{}\[\]]', p['first'] + p['last']), f'{at}: odd characters in the name')
    if p.get('born'): age = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(p['born'])).days / 365.25; need(14 <= age <= 48, f'{at}: aged {age:.0f}')
    need(p.get('hand') in (None, 'L', 'R'), f'{at}: batting hand')
    r = p.get('role'); need(r is None or r in STYLES, f'{at}: role {r}')
    if r and STYLES[r]: need(p.get('bowl') in STYLES[r].split(), f'{at}: a {r} who bowls {p.get("bowl")}')
    for g, v in (p.get('ratings') or {}).items(): need(all(isinstance(x, int) and 3 <= x <= 98 for x in v.values()), f'{at}: ratings out of range')
    for c, v in (p.get('career') or {}).items():
        need(c in CAREERS and len(v) == 20 and all(isinstance(x, int) and x >= 0 for x in v), f'{at}: career line {c}')
        need(v[2] <= v[1] and v[5] <= v[3] and v[15] <= 10 and v[15] <= v[13], f'{at}: career line {c} does not add up')

PLAY = {**dict.fromkeys('seam pace bounce turn cloud humidity dew rain outfield'.split(), (0, 100)), 'temp': (0, 50), 'straight': (55, 90), 'square': (55, 90)}
def ground(p, at):
    need(set(p) == {*PLAY, 'soil'} and p.get('soil') in ('brown', 'red', 'black', 'grey', 'straw'), f'{at}: fields of play or soil')
    for k, (a, b) in PLAY.items(): need(isinstance(p.get(k), int) and a <= p[k] <= b, f'{at}: {k} is {p.get(k)}')

def database():
    P, S, T = load('data/players.json'), load('data/squads.json'), load('data/teams.json'); today = load('sources/pack.json')['asOf']; club, fr, ids = {}, {}, {}
    for k, p in P.items():
        person(k, p, today, 'players')
        for src, i in p['ids'].items(): need((src, i) not in ids, f'players: {k} and {ids.get((src, i))} share {src} {i}'); ids[src, i] = k
    for t, s in S.items():
        need(t in T, f'squads: unknown team {t}'); need(s['source']['url'].startswith('https://') and s['source']['retrieved'], f'squads: {t} has no source'); need(len(set(s['players'])) == len(s['players']), f'squads: {t} lists somebody twice')
        for k in s['players']:
            need(k in P, f'squads: {t} lists {k}, who is not in players.json')
            seen = {'club': club, 'franchise': fr}.get(T[t]['kind'])
            if seen is not None: need(k not in seen, f'squads: {k} is in {seen.get(k)} and {t}'); seen[k] = t
    G = load('data/grounds.json')
    for t, x in T.items():
        if 'ground' in x: need(x['kind'] in G.get(x['ground'], {}), f'grounds: nothing for {x["ground"]}, home of {t}')
    for g, x in G.items():
        for k in ('club', 'franchise'):
            if k in x: ground(x[k], f'grounds: {g}')
    used = {k for s in S.values() for k in s['players']}; need(used == set(P), f'players: {len(set(P) - used)} in no squad')
    print(f'data: {len(P)} players, {len(T)} teams')

def pack(path):
    d = load(path); where = os.path.basename(path); size = os.path.getsize(os.path.join(ROOT, path)); need(size <= 4_000_000, f'{where}: over 4 MB'); need(len(d['players']) <= 4000, f'{where}: over 4,000 players')
    need(d['sources'] and all(s['url'].startswith('https://') and s['licence'] for s in d['sources']), f'{where}: a source has no address or licence'); seen = collections.defaultdict(dict)
    for k, p in d['players'].items(): person(k, p, d['asOf'], where); need(p['nation'] in d['nations'] or p['nation'] == 'oth' or len(d['nations']) < 8, f'{where}: {k} has nation {p["nation"]}')
    for t, x in d['teams'].items():
        need(1 <= len(x['squad']) <= MAX[t[0]], f'{where}: {t} has {len(x["squad"])} men')
        if 'colors' in x: need(contrast(*x['colors'][:2]) > 1.15, f'{where}: {t} shirt and trim are too alike')
        if 'play' in x: need('ground' in x, f'{where}: {t} has play without a ground'); ground(x['play'], f'{where}: {t}')
        for k in x['squad']:
            need(k in d['players'], f'{where}: {t} lists {k}, who is missing')
            if t[0] == 'n': need(d['players'][k]['nation'] == t[2:], f'{where}: {k} is not from {t}')
            else: need(k not in seen[t[0]], f'{where}: {k} is in two teams'); seen[t[0]][k] = t
        roles = [d['players'][k].get('role') for k in x['squad']]
        if t[0] != 'c': need('keeper' in roles, f'{where}: {t} has no keeper')
    print(f'{where}: {len(d["players"])} players, {len(d["teams"])} teams, {size / 1e6:.2f} MB')

database()
for f in sorted(glob.glob(os.path.join(ROOT, 'packs', '*.json'))): pack(os.path.relpath(f, ROOT))
for b in bad[:60]: print('WRONG', b)
print('No problems found.' if not bad else f'{len(bad)} problems.'); sys.exit(1 if bad else 0)
