"""Step 1. Reads Cricsheet's match files once and writes compact totals to <cache>/scan.pickle.

Every ball bowled is counted. Nothing is copied from any other statistics site."""
import json, pickle, sys, zipfile, os, datetime
from collections import defaultdict
from multiprocessing import Pool

INT = {'tests': 'TEST', 'odis': 'ODI', 't20s': 'T20'}
CLUB = {'cch': 'TEST', 'ssh': 'TEST', 'pks': 'TEST', 'odc': 'ODI', 'rlc': 'ODI',
        **{k: 'T20' for k in 'ipl bbl psl cpl sat ntb ssm sma lpl hnd ilt mlc ctc bpl msl npl'.split()}}
LEAGUES = set('ipl bbl psl cpl sat lpl hnd ilt mlc bpl msl npl'.split())  # franchise cricket
NOT_BOWLER = {'run out', 'retired hurt', 'retired not out', 'retired out', 'obstructing the field', 'timed out', 'handled the ball', 'hit the ball twice'}
NOT_OUT = {'retired hurt', 'retired not out'}
HALF_LIFE = 2.5  # years: a ball bowled this long ago counts half as much towards a rating

def level(code): return 'int' if code in INT else 'fr' if code in LEAGUES else 'dom'

def part(job):
    path, code, names, today = job
    fmt, lev = {**INT, **CLUB}[code], level(code)
    key = f'{lev}|{fmt}'
    pairs = defaultdict(lambda: [0.0] * 8)   # (fmt, comp, year, batter, bowler): weighted balls runs outs fours sixes dots ones raw
    career = defaultdict(lambda: [0] * 20)   # (player, key): see CAREER_FIELDS in the game's roster.ts
    phase = defaultdict(lambda: [0.0] * 4)   # (bowler, fmt, phase): weighted balls runs wickets extras
    apps, seen = [], {}
    best = {}
    with zipfile.ZipFile(path) as z:
        for n in names:
            m = json.loads(z.read(n)); i = m['info']
            if i.get('gender') != 'male': continue
            reg = i['registry']['people']; date = i['dates'][0]
            w = 0.5 ** (max(0, (today - datetime.date.fromisoformat(date)).days) / 365.25 / HALF_LIFE)
            pos = {}; kept = set()
            venue = (i.get('venue'), i.get('city'))
            for t in m.get('innings', []):
                if t.get('super_over'): continue
                order = []; runs = defaultdict(int); balls = defaultdict(int); f4 = defaultdict(int); f6 = defaultdict(int); out = set(); bb = defaultdict(lambda: [0, 0, 0])
                for o in t.get('overs', []):
                    ov = o['over']; conceded = 0; legal = 0; whos = set()
                    for d in o['deliveries']:
                        b, bo = reg[d['batter']], reg[d['bowler']]; r = d['runs']; e = d.get('extras', {})
                        for x in (d['batter'], d['non_striker']):
                            x = reg[x]
                            if x not in order: order.append(x)
                        rb = r['batter']; non = r.get('non_boundary'); wide = 'wides' in e; nb = 'noballs' in e
                        c = rb + e.get('wides', 0) + e.get('noballs', 0); conceded += c; whos.add(bo)
                        bb[bo][1] += c
                        if not wide and not nb: bb[bo][0] += 1; legal += 1
                        ph = 0 if (ov < 6 if fmt == 'T20' else ov < 10 if fmt == 'ODI' else ov < 20) else 2 if (ov >= 16 if fmt == 'T20' else ov >= 40 if fmt == 'ODI' else ov >= 80) else 1
                        q = phase[bo, fmt, ph]; q[0] += w * (not wide and not nb); q[1] += w * c; q[3] += w * (wide or nb)
                        gone = 0
                        for k in d.get('wickets', []):
                            who = reg.get(k['player_out'])
                            if k['kind'] not in NOT_OUT: out.add(who)
                            if k['kind'] not in NOT_BOWLER: bb[bo][2] += 1; q[2] += w; gone = 1
                            for f in k.get('fielders', []):
                                f = reg.get(f.get('name'))
                                if f is None: continue
                                if k['kind'] == 'caught': career[f, key][18] += 1
                                elif k['kind'] == 'stumped': career[f, key][19] += 1; kept.add(f)
                            if k['kind'] == 'caught and bowled': career[bo, key][18] += 1
                        if not wide:
                            balls[b] += 1; runs[b] += rb; four = rb == 4 and not non; six = rb == 6 and not non
                            f4[b] += four; f6[b] += six
                            p = pairs[fmt, code, date[:4], b, bo]
                            for j, v in enumerate((1, rb, gone, four, six, rb == 0, rb in (1, 2, 3))): p[j] += w * v
                            p[7] += 1
                    if legal >= 6 and conceded == 0 and len(whos) == 1: career[next(iter(whos)), key][14] += 1
                for j, x in enumerate(order):
                    c = career[x, key]; c[1] += 1; c[2] += x not in out; c[3] += runs[x]; c[4] += balls[x]; c[9] += f4[x]; c[10] += f6[x]
                    c[7] += runs[x] >= 100; c[8] += 50 <= runs[x] < 100
                    if (runs[x], x not in out) > (c[5], bool(c[6])): c[5], c[6] = runs[x], int(x not in out)
                    pos.setdefault(x, []).append(j + 1)
                for x, (a, r2, k) in bb.items():
                    c = career[x, key]; c[11] += a; c[12] += r2; c[13] += k; c[17] += k >= 5
                    if (k, -r2) > best.get((x, key), (0, -10**6)): best[x, key] = (k, -r2); c[15], c[16] = k, r2
            for team, ps in i['players'].items():
                for x in ps:
                    x2 = reg.get(x)
                    if x2 is None: continue
                    career[x2, key][0] += 1
                    apps.append((date, code, team, x2, tuple(pos.get(x2, ())), x2 in kept, venue))
    return dict(pairs), dict(career), dict(phase), apps, best

def main(raw, cache):
    today = datetime.date.today(); jobs = []
    for code in [*INT, *CLUB]:
        path = os.path.join(raw, code + '.zip'); names = sorted(n for n in zipfile.ZipFile(path).namelist() if n.endswith('.json'))
        jobs += [(path, code, names[i:i + 120], today) for i in range(0, len(names), 120)]
    P, C, F, A, B = defaultdict(lambda: [0.0] * 8), {}, defaultdict(lambda: [0.0] * 4), [], {}
    with Pool() as pool:
        for p, c, f, a, b in pool.imap_unordered(part, jobs):
            for k, v in p.items(): P[k] = [x + y for x, y in zip(P[k], v)]
            for k, v in f.items(): F[k] = [x + y for x, y in zip(F[k], v)]
            for k, v in c.items():
                o = C.get(k)
                if o is None: C[k] = v; continue
                n = [x + y for x, y in zip(o, v)]
                n[5], n[6] = max((o[5], o[6]), (v[5], v[6])); n[15], n[16] = max((o[15], -o[16]), (v[15], -v[16])); n[16] = -n[16]; C[k] = n
            A += a
    A.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    pickle.dump({'pairs': dict(P), 'career': C, 'phase': dict(F), 'apps': A, 'today': str(today)}, open(os.path.join(cache, 'scan.pickle'), 'wb'))
    print(len(jobs), 'parts;', len(P), 'pairs;', len(A), 'appearances;', len({a[3] for a in A}), 'players')

if __name__ == '__main__': main(*sys.argv[1:3])
