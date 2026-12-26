"""Step 4. Joins squads, facts and ratings into data/players.json, data/squads.json and data/teams.json."""
import collections, csv, datetime, json, os, pickle, re, statistics, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facts import infobox, plain
from ratings import FMT, Model, PACE, batting, bowling, lim
from wiki import pages

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Domestic competitions whose line-ups give a squad, and the first day of the window
LINEUPS = {'England': (('cch', 'rlc', 'ntb'), '2026-03-01'), 'Australia': (('ssh', 'odc'), '2025-09-01'), 'New Zealand': (('pks', 'ssm'), '2025-10-01'), 'India': (('sma',), '2025-11-01')}
HOME = {'England': 'cch rlc ntb hnd', 'Australia': 'ssh odc bbl', 'New Zealand': 'pks ssm', 'India': 'sma ipl', 'Pakistan': 'psl', 'South Africa': 'ctc sat msl', 'West Indies': 'cpl', 'Sri Lanka': 'lpl'}
NATIONS = {'England': 'england', 'India': 'india', 'West Indies': 'west-indies', 'South Africa': 'south-africa', 'Australia': 'australia', 'Pakistan': 'pakistan', 'Sri Lanka': 'sri-lanka', 'New Zealand': 'new-zealand'}
CLUB_MAX = 26
fold = lambda s: re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('-', ' ')).strip()
load = lambda *p: json.load(open(os.path.join(ROOT, *p)))

def spelling(s): return re.sub(r'\b(mohammed|muhammad|mohamed|mohamad|mohd)\b', 'mohammad', fold(s)).replace('junior', 'jr').replace('jnr', 'jr')
def bowl_style(t):
    """(style, speed, wrist) from words such as 'Right-arm fast-medium' or 'Slow left-arm orthodox'."""
    s = re.sub(r'[\s-]+', ' ', t.lower()); s = re.split(r'[,/;(]|\band\b|\bor\b', s)[0] if re.search(r'[a-z]{4}.*[,/;(]', s) else s
    if not s.strip(): return None
    left = 'left' in s
    if re.search(r'unorthodox|wrist|chinaman', s) and left: return ('LW', None, True)
    if 'orthodox' in s or ('left' in s and re.search('spin|slow', s)): return ('SLA', None, False)
    if re.search(r'leg|googly|wrist', s): return ('LW' if left else 'LB', None, True)
    if re.search(r'off', s): return ('OB', None, False)
    if re.search(r'fast|medium|seam|pace', s):
        sp = 'fast-medium' if 'fast medium' in s else 'medium-fast' if 'medium fast' in s else 'fast' if 'fast' in s else 'medium'
        return ('LP' if left else 'RP', sp, False)
    return None
def table_rows(text):
    """Player rows of a squad table: name -> (born, hand, bowling). Used for players who have no article of their own."""
    out = {}
    for row in re.split(r'^\|-.*$', text, flags=re.M):
        if not re.search(r'(right|left)[- ]hand', row, re.I): continue
        cells = [plain(re.sub(r'\{\{\s*(?:birth[ _-]date(?:[ _]and[ _]age)?|age|bda)\s*\|([^}]*)\}\}', lambda m: 'BORN ' + m.group(1).replace('|', ' '), re.sub(r'\{\{sortname\|([^|}]*)\|([^|}]*)[^}]*\}\}', r'\1 \2', c, flags=re.I), flags=re.I)) for c in re.split(r'\|\||^\s*\|', row, flags=re.M)]
        cells = [re.sub(r'^(?:style|align|scope|rowspan|colspan)[^|]*\|', '', c).strip() for c in cells]; name = born = hand = bowl = None
        for c in cells:
            m = re.search(r'BORN\D*(\d{4}) (\d{1,2}) (\d{1,2})', c); d = re.search(r'\b(\d{1,2}) ([A-Z][a-z]+) (\d{4})\b', c)
            if m: born = '%s-%02d-%02d' % (m.group(1), int(m.group(2)), int(m.group(3)))
            elif d and not born:
                try: born = datetime.datetime.strptime(d.group(0), '%d %B %Y').strftime('%Y-%m-%d')
                except ValueError: pass
            elif re.match(r'(right|left)[- ]hand', c, re.I): hand = c[0].upper()
            elif hand and not bowl and bowl_style(c): bowl = c
            elif not name and re.match(r"[^\W\d_][\w.'’-]* [^\W\d_]", c) and not re.search(r'flag|cricket|BORN', c): name = c
        if name and hand: out[spelling(re.sub(r'\s*\(.*', '', name))] = (born, hand, bowl)
    return out

def main(raw, cache):
    scan = pickle.load(open(os.path.join(cache, 'scan.pickle'), 'rb')); facts = json.load(open(os.path.join(cache, 'facts.json'))); teams = load('sources', 'teams.json'); fixes = load('sources', 'fixes.json')
    apps, career, today = scan['apps'], scan['career'], scan['today']; T = {t['id']: t for t in teams}
    variants = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(raw, 'names.csv'))): variants[r['identifier']].add(r['name'])
    rows = {}; tabs = pages([t['article'] for t in teams if 'article' in t])
    for t in teams:
        if t.get('article') in tabs: rows[t['id']] = table_rows(tabs[t['article']]['text'])

    # ---------- people ----------
    P = {}
    def person(pid):
        if pid in P: return P[pid]
        f = facts.get(pid, {}); b = f.get('box', {}); names = {f.get('name', '')} | variants[pid]
        art = re.sub(r'\s*\(.*', '', f.get('article', '')); full = art or (b.get('name') if len(b.get('name', '').split()) > 1 else '') or max(names, key=lambda n: (not re.match(r'^[A-Z]{1,6} ', n), len(n)))
        P[pid] = {'cricsheet': pid, 'names': names | {full, b.get('name', '')}, 'full': re.sub(r'\s*\(\d+\)$', '', full), 'scorecard': re.sub(r'\s*\(\d+\)$', '', f.get('name', '')), 'born': b.get('born') or f.get('born'), 'hand': 'L' if b.get('bat', '').lower().startswith('left') else 'R' if b.get('bat') else None, 'bowlText': b.get('bowl', ''), 'roleText': b.get('role', ''), 'boxCountry': b.get('country', ''), 'wikidata': f.get('wikidata'), 'cricinfo': f.get('cricinfo')}
        return P[pid]
    by_comp = collections.defaultdict(set); intl = collections.defaultdict(collections.Counter); last = collections.defaultdict(str); stints = collections.defaultdict(list)
    for d, code, team, pid, pos, kept, venue in apps:
        last[pid] = max(last[pid], d); stints[pid].append((d, code, team, pos, kept))
        if d >= '2019-01-01': by_comp[code].add(pid)
        if code in ('tests', 'odis', 't20s'): intl[pid][team] += 1
    pool = {c: {p for k in ks.split() for p in by_comp[k]} | {p for p, n in intl.items() if n.get(c) and p in facts} for c, ks in HOME.items()}
    def find(name, cand):
        """A Cricsheet player for an announced name, or None. Exact spelling first, then surname and initials if only one man fits."""
        s = spelling(name); hit = [p for p in cand if any(spelling(n) == s for n in person(p)['names'] if n)]
        if len(hit) > 1: hit = sorted(hit, key=lambda p: last[p])[-1:] if len({last[p][:4] for p in hit}) > 1 else hit
        if len(hit) == 1: return hit[0]
        w = s.split(); near = []
        for p in cand:
            for n in person(p)['names'] | {person(p)['scorecard']}:
                m = re.match(r'^([A-Z]{1,6}) (.+)$', n)
                if m and w[-1] == spelling(m.group(2)).split()[-1] and spelling(m.group(2)) == ' '.join(w[-len(m.group(2).split()):]) and m.group(1)[0].lower() == w[0][0]: near.append(p)
        near = sorted(set(near)); full_first = [p for p in near if not re.match(r'^[A-Z]{1,6} ', person(p)['full']) and spelling(person(p)['full']).split()[0] != w[0]]
        near = [p for p in near if p not in full_first]
        if len(near) == 1: loose.append((name, person(near[0])['full'], person(near[0])['scorecard'], last[near[0]], person(near[0])['born']))
        return near[0] if len(near) == 1 else None

    loose = []
    # ---------- squads ----------
    squad = {t['id']: [] for t in teams}; owner = {}; how = {}; unmatched = []; made = {}
    def put(tid, pid):
        if T[tid]['kind'] == 'club':
            if pid in owner: return
            owner[pid] = tid
        if pid not in squad[tid]: squad[tid].append(pid)
    def newcomer(name, tid):
        k = 'new-' + re.sub(r'[^a-z0-9]+', '-', fold(name)); made.setdefault(k, (name, T[tid]['country'])); return k
    cs = {(n, t['country']): t['id'] for t in teams if t['kind'] == 'club' for n in t['cricsheet']}
    for src, country in (('pakistan', 'Pakistan'), ('south-africa', 'South Africa'), ('west-indies', 'West Indies'), ('sri-lanka', 'Sri Lanka')):
        s = load('sources', src + '.json')
        for tid, names in s['squads'].items():
            how[tid] = s['source']
            for n in names:
                fx = fixes['same'].get(f'{tid}/{n}'); p = None if fx == 'new' else fx or find(n, pool[country]); put(tid, p or newcomer(n, tid))
    # Sri Lankan internationals rested from the four-day squads join the side of their Lanka Premier League city
    city = {'Galle Gallants': 'galle', 'Jaffna Kings': 'jaffna', 'Colombo Kaps': 'colombo', 'Dambulla Sixers': 'dambulla', 'Kandy Royals': 'kandy'}
    foreign = lambda p: person(p)['boxCountry'] not in ('', 'Sri Lanka') or any(c != 'Sri Lanka' for c in intl.get(p, {})) or p in pool['India'] - pool['Sri Lanka'].intersection(k for k, v in intl.items() if v.get('Sri Lanka'))
    for d, code, team, pid, *_ in sorted(apps, reverse=True):
        if code == 'lpl' and d >= '2026-01-01' and team in city and pid not in owner and not foreign(pid) and pid not in fixes['notSriLankan']: put(city[team], pid)
    how['jaffna'] = {'name': 'Cricsheet, Lanka Premier League 2026 line-ups', 'url': 'https://cricsheet.org/downloads/', 'published': today, 'retrieved': today}
    cand = [p for p in pool['Sri Lanka'] if p not in owner]
    for n in load('sources', 'ssc.json')['squads']['sinhalese-sports-club']:
        p = find(n, pool['Sri Lanka'])
        if p not in owner: put('sinhalese-sports-club', p or newcomer(n, 'sinhalese-sports-club'))
    how['sinhalese-sports-club'] = load('sources', 'ssc.json')['source']
    # the other four nations: whoever has played for the team in the window, home players first
    def nation_of(pid, default):
        c = intl.get(pid)
        if c: c = {k: v for k, v in c.items() if 'XI' not in k}
        if c: return max(c, key=lambda k: (c[k], k))
        return default
    late = sorted((a for a in apps if any(a[1] in L and a[0] >= since for L, since in LINEUPS.values())), key=lambda a: a[0], reverse=True)
    for home in (True, False):
        for country, (codes, since) in LINEUPS.items():
            seen = collections.defaultdict(collections.Counter); latest = {}
            for d, code, team, pid, *_ in late:
                if code in codes and d >= since and (team, country) in cs: seen[pid][cs[team, country]] += 1; latest.setdefault(pid, cs[team, country])
            for pid, c in seen.items():
                local = nation_of(pid, country) in (country, 'Scotland' if country == 'England' else country, 'Ireland' if country == 'England' else country) and not (fixes['nation'].get(pid) or country) != country
                if local == home and pid not in fixes['retired']:
                    if not home and (nation_of(pid, country) in LINEUPS or sum(nation_of(q, country) != country for q in squad[latest[pid]]) >= 3): continue
                    put(latest[pid], pid)
    for t in teams:
        if t['kind'] == 'club' and t['country'] in LINEUPS: how[t['id']] = {'name': 'Cricsheet, line-ups since ' + LINEUPS[t['country']][1], 'url': 'https://cricsheet.org/downloads/', 'published': today, 'retrieved': today}
    s = load('sources', 'ipl.json')
    ipl_pool = {p for c in by_comp for p in by_comp[c] if p in facts}
    for tid, names in s['squads'].items():
        how[tid] = s['source']
        for n in names:
            p = fixes['same'].get(f'ipl/{n}') or find(n, by_comp['ipl']) or find(n, by_comp['sma']) or find(n, set(intl) & set(facts)) or find(n, ipl_pool)
            if not p: unmatched.append((tid, n))
            put(tid, p or newcomer(n, tid))
    # national squads: who has been playing for the country, the last few months counting most
    now = datetime.date.fromisoformat(today)
    for country, tid in NATIONS.items():
        c = collections.Counter(); k = collections.Counter()
        for d, code, team, pid, pos, kept, _ in apps:
            if team == country and code in ('tests', 'odis', 't20s') and d >= str(now - datetime.timedelta(days=365)) and pid not in fixes['retired']:
                c[pid] += (1.6 if code == 'tests' else 1) * 0.5 ** ((now - datetime.date.fromisoformat(d)).days / 120); k[pid] += kept
        top = [p for p, _ in c.most_common()]; keepers = [p for p in top if k[p]][:2]; pick = top[:20]
        for q in keepers:
            if q not in pick: pick[-1] = q
        for p in pick: put(tid, p)
        how[tid] = {'name': 'Cricsheet, internationals of the past 12 months', 'url': 'https://cricsheet.org/downloads/', 'published': today, 'retrieved': today}
    # players whose name is not in Cricsheet: an article of their own may still give the facts
    got = pages([x for n, _ in made.values() for x in (n, n + ' (cricketer)')], 0)
    for k, (name, country) in made.items():
        e = None
        for t in (name + ' (cricketer)', name):
            a = got.get(t); b = infobox(a['text']) if a else None
            if b and (country in a['text'] or country.replace('Sri Lanka', 'Sri Lankan') in a['text']) and (b.get('born') or '1990') >= '1983': e = b; break
        e = e or {}; P[k] = {'cricsheet': None, 'names': {name}, 'full': name, 'scorecard': name, 'born': e.get('born'), 'hand': 'L' if e.get('bat', '').lower().startswith('left') else 'R' if e.get('bat') else None, 'bowlText': e.get('bowl', ''), 'roleText': e.get('role', ''), 'boxCountry': '', 'wikidata': None, 'cricinfo': None}
    used = {p for s in squad.values() for p in s}
    for p in used: person(p)
    for tid, s in squad.items():            # gaps filled from the team article's squad table
        for p in s:
            q = P[p]; r = next((rows[tid][spelling(n)] for n in q['names'] if n and tid in rows and spelling(n) in rows[tid]), None)
            if r: q['born'] = q['born'] or r[0]; q['hand'] = q['hand'] or r[1]; q['bowlText'] = q['bowlText'] or r[2] or ''
    for p, fx in fixes['facts'].items():
        if p in P: P[p].update(fx)

    # ---------- roles ----------
    phase = scan['phase']; kinds = {}
    def style(p):
        r = bowl_style(person(p)['bowlText']) if p in facts or p in P else None
        return r
    everyone = {k[4] for k in scan['pairs']}
    for p in everyone:
        r = style(p); kinds[p] = None if not r else 'spin' if r[0] in ('OB', 'LB', 'SLA', 'LW') else 'pace'
    model = Model(scan['pairs'], kinds)
    def work(p):
        """Balls bowled a match as a share of a front-line bowler's, and usual batting place."""
        n = b = 0.0
        for k in ('int', 'fr', 'dom'):
            for f, full in (('T20', 21), ('ODI', 50), ('TEST', 150)):
                c = career.get((p, f'{k}|{f}'))
                if c: n += c[0] * (3 if f == 'TEST' else 1); b += c[11] / full * (3 if f == 'TEST' else 1)
        ps = [min(x) for d, _, _, x, _ in stints[p][-60:] if x]; return (b / n if n else 0), (statistics.median(ps) if ps else 9), n
    full_bat = [p for p in facts if work(p)[1] <= 6 and work(p)[2] >= 25]; full_bowl = [p for p in facts if work(p)[0] >= 0.6 and work(p)[2] >= 25]; model.scale(full_bat, full_bowl)
    def role(p):
        q = P[p]; t = q['roleText'].lower().replace('-', ' '); share, pos, n = work(p); st = style(p); est = []
        kept = sum(k for *_, k in stints[p]); caught = sum(career.get((p, f'{a}|{f}'), [0] * 20)[19] for a in ('int', 'fr', 'dom') for f in FMT)
        keeper = ('keep' in t and 'occasional' not in t) or (n >= 3 and share < 0.05 and kept >= max(1, len(stints[p]) * 0.06)); known = n >= 3
        bowls = share >= 0.12 if known else bool(re.search('bowl|round', t)); front = share >= 0.62 if known else ('bowler' in t and 'round' not in t)
        if bowls and not st:            # the style is not recorded anywhere we may read: guess pace or spin from when he bowls
            ph = [phase.get((p, f, i), [0])[0] for f in FMT for i in (0, 1, 2)]; early = sum(ph[0::3]) + sum(ph[2::3]); mid = sum(ph[1::3]); stump = any(1 for _ in ())
            st = ('OB', None, False) if mid > 2.6 * early else ('RP', 'medium-fast', False); est.append('bowl')
        if not known and not t and not st: return None, None, []
        if keeper: return 'keeper', None, est
        allr = 'round' in t
        if bowls and front and not (allr and pos <= 7) and pos > 6: r = 'bowler'
        elif bowls and share >= 0.3 and (pos >= 7 or front): r = 'bowling all-rounder' if pos <= 8 and (allr or batting(model, p, 40)[1] > 48) else 'bowler' if front or pos >= 8 else 'batting all-rounder'
        elif bowls and (share >= 0.3 or (allr and share >= 0.15)): r = 'batting all-rounder'
        elif not known and front: r = 'bowler'
        elif not known and allr: r = 'batting all-rounder'
        elif not known and not t and st and (not q['hand'] or st[1] in ('fast', 'fast-medium')): r = 'bowler'
        else: r = 'bat'
        if r == 'bat': r = 'opener' if 'open' in t else 'top order' if 'top' in t else 'middle order' if 'middle' in t else 'opener' if pos <= 2 else 'top order' if pos <= 3.5 else 'finisher' if pos >= 5.5 and known and career.get((p, 'fr|T20'), career.get((p, 'dom|T20'), [0]))[0] > 25 else 'middle order'
        if r == 'bowler':
            if not st: st = ('RP', 'medium-fast', False); est.append('bowl')
            if st[0] in ('RP', 'LP'):
                w = [sum(phase.get((p, f, i), [0, 0, 0])[0] for f in ('T20', 'ODI', 'TEST')) for i in (0, 1, 2)]
                r = 'fast bowler' if st[1] == 'fast' else 'swing bowler' if sum(w) and w[0] / sum(w) > 0.36 else 'seam bowler'
            else: r = {'OB': 'off-spinner', 'LB': 'leg-spinner', 'SLA': 'left-arm spinner', 'LW': 'wrist-spinner'}[st[0]]
        return r, st, sorted(set(est))
    # ---------- output ----------
    out = {}; ids = {}
    TOP = {'England': 47, 'India': 45, 'Australia': 47, 'New Zealand': 45, 'South Africa': 45, 'Pakistan': 45, 'Sri Lanka': 43, 'West Indies': 43}
    for p in sorted(used, key=lambda p: (P[p]['full'], p)):
        q = P[p]; tid = owner.get(p); home = T[tid]['country'] if tid else None; nat = fixes['nation'].get(p) or nation_of(p, None) or {'Wales': 'England', 'South African': 'South Africa'}.get(q['boxCountry'], q['boxCountry'] or None) or home or 'India'
        words = q['full'].split(); sc = re.match(r'^[A-Z]{1,6} (.+)$', q['scorecard']); sur = sc.group(1) if sc else None
        if sur and fold(q['full']).endswith(fold(sur)) and len(sur.split()) < len(words): first, lastn = ' '.join(words[:-len(sur.split())]), ' '.join(words[-len(sur.split()):])
        else: first, lastn = (' '.join(words[:-1]), words[-1]) if len(words) > 1 else ('', words[0])
        r, st, est = role(p); known = r is not None; r = r or 'middle order'; base = TOP.get(home or nat, 44); front = 'bowler' in r or 'spinner' in r
        bat, cb, rel_b, tilt = batting(model, p, 22 if front else base - 6 if r == 'bowling all-rounder' else base)
        ratings = {'bat': bat}; rel = rel_b
        if st:
            bw, cw, rel_w = bowling(model, p, base if front or 'round' in r else 26, st[2] or st[0] in ('OB', 'SLA'), st[1], st[2])[:3]; ratings['bwl'] = bw; rel = rel_w if front else max(rel_b, rel_w) if 'round' in r else rel_b
        n = work(p)[2]
        if r == 'keeper': ratings['fld'] = {'keeping': lim(58 + min(16, n ** 0.5 * 1.1) + (4 if intl.get(p) else 0))}
        ratings['men'] = {'concentration': lim(bat['defence'] * 0.7 + 17)}
        key = re.sub(r'[^a-z0-9]+', '-', fold(q['full']).strip())[:32].strip('-')
        if key in ids: key = f"{key}-{(q['born'] or 'x')[:4] if q['born'] and f'{key}-{q[chr(98)+chr(111)+chr(114)+chr(110)][:4]}' not in ids else (q['cricsheet'] or 'b')[:4]}"
        quits = fixes['quit'].get(p); ids[key] = p; lines = {k: career[p, k] for k in ('int|TEST', 'int|ODI', 'int|T20', 'fr|T20', 'dom|TEST', 'dom|ODI', 'dom|T20') if (p, k) in career}
        out[key] = {'first': first, 'last': lastn, 'country': nat, 'born': q['born'], 'hand': q['hand'], 'bowl': st[0] if st else None, 'role': r if known else None, 'bowling': q['bowlText'] or None, 'ids': {k: q[k] for k in ('cricsheet', 'cricinfo', 'wikidata') if q[k]}, 'lastMatch': last.get(p) or None, 'evidence': round(rel, 2), **({'guessed': est} if est else {}), 'ratings': ratings if known else None, **({'quit': quits} if quits else {}), 'career': lines}
    back = {v: k for k, v in ids.items()}
    sq = {tid: {'source': how[tid], 'players': [back[p] for p in s]} for tid, s in squad.items()}
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    def write(name, d): open(os.path.join(ROOT, 'data', name), 'w').write('{\n' + ',\n'.join(f'{json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in d.items()) + '\n}\n')
    write('players.json', dict(sorted(out.items()))); write('squads.json', sq); write('teams.json', {t['id']: {k: v for k, v in t.items() if k not in ('id', 'cricsheet')} for t in teams})
    json.dump({'asOf': today, 'unmatched': unmatched, 'loose': loose, 'withoutRecords': sorted((T[owner[p]]['name'] if p in owner else 'ipl') + ': ' + P[p]['full'] for p in made)}, open(os.path.join(cache, 'report.json'), 'w'), ensure_ascii=False, indent=1)
    v = out.values(); print(len(out), 'players;', sum(not x['born'] for x in v), 'without a birth date;', sum(not x['hand'] for x in v), 'without a batting hand;', sum('guessed' in x for x in v), 'with a guessed role or style;', sum(x['evidence'] == 0 for x in v), 'without any ball in Cricsheet')
    print({t: len(s) for t, s in squad.items()})
if __name__ == '__main__': main(*sys.argv[1:3])
