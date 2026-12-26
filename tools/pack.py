"""Step 5. Turns the database into a squad pack for Second New Ball.

    python3 tools/pack.py                      packs/world.json, every nation
    python3 tools/pack.py --sample out.json    England, two counties and the national side

The game has six clubs in each of eight nations and up to ten franchises. sources/pack.json says which real nation takes
which place, which clubs are used ("strongest" picks the six with the best squads) and what the competitions are called."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load = lambda *p: json.load(open(os.path.join(ROOT, *p)))
CLUB_MAX, FRANCHISE_MAX, NATION_MAX, CLUBS = 26, 25, 20, 6


def strength(p):
    """A man's main skill, used to order clubs and to decide who is left out of a squad that is too long."""
    r = p['ratings']
    if not r: return 0
    mean = lambda g: sum(g.values()) / len(g) if g else 0
    return max(mean(r.get('bat')), mean(r.get('bwl')))


def club_strength(keys, P):
    best = sorted((strength(P[k]) or 40 for k in keys), reverse=True)[:14]
    return sum(best) / 14 if best else 0


def trim(keys, wanted, P, most):
    """The squad within the game's limit: men in a national or franchise squad stay, then two keepers, then the best."""
    keepers = set(sorted((k for k in keys if P[k]['role'] == 'keeper'), key=lambda k: (-strength(P[k]), k))[:2])
    first = sorted(keys, key=lambda k: (k not in wanted, k not in keepers, -strength(P[k]), k))[:most]
    return [k for k in keys if k in set(first)]


def build(sample=False):
    P, S, T, plan = load('data', 'players.json'), load('data', 'squads.json'), load('data', 'teams.json'), load('sources', 'pack.json')
    G = load('data', 'grounds.json')
    place = {n['country']: i for i, n in plan['nations'].items()}
    out = {'app': 'second-new-ball-squads', 'v': 1, 'label': plan['label'], 'asOf': plan['asOf'], 'sources': [], 'nations': {}, 'teams': {}, 'comps': {}, 'players': {}}
    used, sides = [], {}
    def dress(t):
        d = {k: t[k] for k in ('name', 'short', 'ground', 'city', 'colors') if k in t}
        return {**d, 'play': G[t['ground']][t['kind']]} if 'ground' in t else d
    nations = {'mar': plan['nations']['mar']} if sample else plan['nations']
    franchises = [] if sample else plan['franchises']
    for i, n in nations.items():
        out['nations'][i] = {'name': n['country'], 'short': T[n['team']]['short']}
        sides['n-' + i] = [k for k in S[n['team']]['players'] if P[k]['country'] == n['country']][:NATION_MAX]
        out['teams']['n-' + i] = {'colors': T[n['team']]['colors']}; used.append(n['team'])
    for i, t in enumerate(franchises):
        sides['f%d' % (i + 1)] = S[t]['players'][:FRANCHISE_MAX]; out['teams']['f%d' % (i + 1)] = dress(T[t]); used.append(t)
    wanted = {k for s in sides.values() for k in s}
    for i, n in nations.items():
        clubs = [t for t, x in T.items() if x['kind'] == 'club' and x['country'] == n['country']]
        clubs = clubs if n['clubs'] == 'strongest' else n['clubs']
        clubs = sorted(clubs, key=lambda t: (-club_strength(S[t]['players'], P), t))[:2 if sample else CLUBS]
        for j, t in enumerate(clubs):
            sides['c-%s-%d' % (i, j)] = trim(S[t]['players'], wanted, P, CLUB_MAX); out['teams']['c-%s-%d' % (i, j)] = dress(T[t]); used.append(t)
    for i, s in sides.items(): out['teams'][i]['squad'] = s
    inside = {k for i, s in sides.items() if i[0] == 'c' for k in s}
    home = {k: T[t]['name'] for t, x in S.items() if T[t]['kind'] == 'club' for k in x['players']}
    for k in sorted({k for s in sides.values() for k in s}):
        p = P[k]; q = {'first': p['first'], 'last': p['last'], 'nation': place.get(p['country'], 'oth')}
        if q['nation'] == 'oth': q['country'] = p['country'][:24]
        for f in ('born', 'hand'):
            if p[f]: q[f] = p[f]
        if p['role']: q['role'], q['bowl'] = p['role'], p['bowl']
        if p['role'] and p['ratings']: q['ratings'] = {g: v for g, v in p['ratings'].items() if v}
        if p.get('quit'): q['quit'] = p['quit']
        if k not in inside and k in home: q['club'] = home[k]
        if p['career']: q['career'] = p['career']
        out['players'][k] = q
    for key, c in plan['comps'].items():
        if not sample or key.endswith('-mar'): out['comps'][key] = c
    seen = {s['url']: s for s in plan['sources']}
    for t in used:
        s = S[t]['source']
        seen.setdefault(s['url'], {'name': s['name'][:80], 'url': s['url'], 'licence': s.get('licence', 'facts only, no text copied'), 'retrieved': s['retrieved']})
    out['sources'] = list(seen.values())
    return out


def main(a):
    sample = '--sample' in a; path = a[-1] if a and not a[-1].startswith('--') else os.path.join(ROOT, 'packs', 'world.json')
    pack = build(sample); text = json.dumps(pack, ensure_ascii=False, separators=(',', ':')) + '\n'
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); open(path, 'w', encoding='utf-8').write(text)
    print('%s: %d teams, %d players, %.2f MB' % (path, len(pack['teams']), len(pack['players']), len(text) / 1e6))
    for i in pack['nations']: print(' ', pack['nations'][i]['name'] + ':', ', '.join(pack['teams']['c-%s-%d' % (i, j)]['name'] for j in range(CLUBS) if 'c-%s-%d' % (i, j) in pack['teams']))


if __name__ == '__main__': main(sys.argv[1:])
