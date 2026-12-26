"""Step 3. Turns ball-by-ball results into the game's 3 to 98 ratings.

For each format a ridge regression explains every batter-bowler meeting by who batted, who bowled, and the competition and year,
once for runs a ball and once for wickets a ball. A batter is therefore judged against the bowlers he actually faced.
Recent balls count more (scan.py). docs/RATINGS.md describes the whole method and its limits."""
import math
from collections import defaultdict
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import cg

FMT = ('T20', 'ODI', 'TEST')
WICKET = {'T20': 6.0, 'ODI': 20.0, 'TEST': 30.0}          # runs one wicket is worth
RIDGE = {'T20': (130, 800), 'ODI': (130, 900), 'TEST': (130, 1000)}   # balls of evidence the average player is worth: runs, wickets
FULL = {'T20': 450, 'ODI': 700, 'TEST': 1500}             # balls at which half the unproven-player deduction is gone
# Points for the standard of a competition. Judgement, not measurement: the regression cannot see it when few players move between leagues.
STANDARD = {'tests': 8, 'odis': 7, 't20s': 5, 'ipl': 6, 'cch': 1, 'ssh': 3, 'pks': -1, 'rlc': -3, 'odc': 1, 'bbl': 2, 'psl': 2, 'hnd': 2, 'sat': 2, 'cpl': 0, 'ilt': 0, 'mlc': 0,
            'lpl': -2, 'bpl': -2, 'ntb': -1, 'ssm': -2, 'sma': -3, 'ctc': -2, 'msl': -1, 'npl': -7}
MID, SPREAD = 61.0, 7.5
PAR, CARRY = 56, 0.5             # how much of what a man has above a decent professional is assumed to carry into a format he has not been seen in

def solve(rows, y, balls, n, lam):
    """Weighted ridge: rows holds (intercept, batter, bowler) columns; lam[j] is the penalty on column j."""
    m = len(y); w = balls
    X = coo_matrix((np.ones(3 * m), (np.repeat(np.arange(m), 3), rows.ravel())), shape=(m, n)).tocsr()
    A = X.T @ diags(w) @ X + diags(lam); b = X.T @ (w * y); d = A.diagonal()
    x, info = cg(A, b, rtol=1e-7, maxiter=4000, M=diags(1 / d))
    if info: raise SystemExit(f'regression did not settle ({info})')
    return x, X @ x

class Model:
    def __init__(self, pairs, kind):
        self.bat, self.bowl, self.n_bat, self.n_bowl, self.std_bat, self.std_bowl, self.split, self.style = ({f: {} for f in FMT} for _ in range(8))
        for f in FMT:
            P = [(k, v) for k, v in pairs.items() if k[0] == f and v[0] > 0]
            cy = {c: i for i, c in enumerate(sorted({(k[1], k[2]) for k, _ in P}))}; o = len(cy)
            bi = {p: o + i for i, p in enumerate(sorted({k[3] for k, _ in P}))}; o += len(bi)
            wi = {p: o + i for i, p in enumerate(sorted({k[4] for k, _ in P}))}; n = o + len(wi)
            rows = np.array([(cy[k[1], k[2]], bi[k[3]], wi[k[4]]) for k, _ in P]); V = np.array([v for _, v in P]); b = V[:, 0]
            eff = []; fitted = []
            for j, l in zip((1, 2), RIDGE[f]):
                lam = np.full(n, float(l)); lam[:len(cy)] = 0.01
                x, fit = solve(rows, V[:, j] / b, b, n, lam); eff.append(x); fitted.append(fit)
            val = eff[0] - WICKET[f] * eff[1]
            n_b, n_w = defaultdict(float), defaultdict(float); s_b, s_w = defaultdict(float), defaultdict(float); res = defaultdict(lambda: [0.0, 0.0]); st = defaultdict(lambda: np.zeros(5))
            resid = (V[:, 1] - fitted[0] * b) - WICKET[f] * (V[:, 2] - fitted[1] * b)
            for (k, v), r in zip(P, resid):
                n_b[k[3]] += v[0]; n_w[k[4]] += v[0]; s_b[k[3]] += v[0] * STANDARD[k[1]]; s_w[k[4]] += v[0] * STANDARD[k[1]]
                q = res[k[3], kind.get(k[4])]; q[0] += v[0]; q[1] += r; st[k[3]] += (v[0], v[3], v[4], v[5], v[6])
            self.n_bat[f], self.n_bowl[f] = n_b, n_w
            self.std_bat[f] = {p: s_b[p] / n_b[p] for p in n_b}; self.std_bowl[f] = {p: s_w[p] / n_w[p] for p in n_w}
            self.split[f] = res; self.style[f] = st
            self.raw_bat = getattr(self, 'raw_bat', {}); self.raw_bat[f] = {p: val[i] for p, i in bi.items()}
            self.raw_bowl = getattr(self, 'raw_bowl', {}); self.raw_bowl[f] = {p: -val[i] for p, i in wi.items()}
            self.econ = getattr(self, 'econ', {}); self.econ[f] = {p: -eff[0][i] for p, i in wi.items()}
            self.keep = getattr(self, 'keep', {}); self.keep[f] = {p: -eff[1][i] for p, i in bi.items()}
    def scale(self, batters, bowlers):
        """Centre each format on proven specialists, so 61 is an established professional."""
        self.k = {}
        for f in FMT:
            for name, raw, n, who in (('bat', self.raw_bat, self.n_bat, batters), ('bowl', self.raw_bowl, self.n_bowl, bowlers), ('econ', self.econ, self.n_bowl, bowlers), ('keep', self.keep, self.n_bat, batters)):
                v = np.array([raw[f][p] for p in who if n[f].get(p, 0) > FULL[f]]); self.k[name, f] = (float(np.median(v)), float(np.std(v)))
    def score(self, name, p, f, prior):
        raw = {'bat': self.raw_bat, 'bowl': self.raw_bowl}[name][f]; n = (self.n_bat if name == 'bat' else self.n_bowl)[f].get(p, 0)
        if p not in raw or n <= 0: return None
        mid, sd = self.k[name, f]; z = (raw[p] - mid) / sd; std = (self.std_bat if name == 'bat' else self.std_bowl)[f][p]
        rel = n / (n + FULL[f] * (1 if prior > 40 else 0.35)); r = MID + SPREAD * max(-5, min(3.2, z)) * (1 if z > 0 else 1.25) + std
        return rel * r + (1 - rel) * prior, rel
    def formats(self, name, p, prior):
        """Rating in each format, each leaning on the others where it has little evidence of its own."""
        s = {f: self.score(name, p, f, prior) for f in FMT}; got = {f: v for f, v in s.items() if v}
        if not got: return {f: prior for f in FMT}, 0.0
        w = sum(v[1] for v in got.values()); g = sum(v[0] * v[1] for v in got.values()) / w
        # pooled formats are better evidence together than apart: give back part of the deduction
        rel = 1 - math.prod(1 - v[1] for v in got.values())
        out = {}
        for f in FMT:
            if f in got: r, e = got[f]; out[f] = e * r + (1 - e) * g
            else: out[f] = g - max(0, g - PAR) * (1 - CARRY)
        return out, rel

STRETCH = 1.35                # shrinkage bunches the best together: spread everyone above 58 out again
LIFT = 7                      # county and state regulars sit lower on this scale than in the game's own world: bring the middle up, leave the best and the tail alone
BOWL_LIFT = 7                 # good bowlers need this much more for real sides to be bowled out at real scores in the game
def stretch(v):
    v = v if v < 58 else 58 + (v - 58) * STRETCH
    return v + LIFT * max(0, min(1, (v - 35) / 15)) * max(0, min(1, (76 - v) / 26))
lim = lambda v, lo=6, hi=95: int(round(max(lo, min(hi, v))))
PACE = {'fast': 80, 'fast-medium': 67, 'medium-fast': 59, 'medium': 46}

def batting(m, p, prior):
    s, rel = m.formats('bat', p, prior); core = stretch((s['T20'] + s['ODI'] + s['TEST']) / 3); tilt = max(-14, min(14, (s['T20'] - s['TEST']) * 0.7))
    def gap(kind):
        n = r = 0.0
        for f in FMT:
            q = m.split[f].get((p, kind))
            if q: n += q[0]; r += q[1] / m.k['bat', f][1]
        return SPREAD * r / (n + 500)
    d = max(-7, min(7, gap('spin') - gap('pace')))
    st = sum((m.style[f][p] * (1 if f != 'TEST' else 0.25) for f in FMT if p in m.style[f]), np.zeros(5))
    six = (st[2] + 0.25 * st[1] + 4) / (st[0] + 60); rot = (st[4] + 24) / (st[0] - st[1] - st[2] + 60)      # shrunk towards a typical batter
    pw = max(-10, min(14, (six - 0.066) * 190)) * min(1, st[0] / 200); pl = max(-7, min(7, (rot - 0.42) * 55)) * min(1, st[0] / 200)
    fac = min(1, core / 55)   # style matters less for a tail-ender
    bat = {'vsPace': core - d * 0.4, 'vsSpin': core + d * 0.6, 'defence': core - tilt * 0.9 - 1, 'timing': core + tilt * 0.25, 'power': core + tilt * 0.6 + pw * fac * 0.8, 'placement': core + pl * fac}
    return {k: lim(v) for k, v in bat.items()}, core, rel, tilt

def bowling(m, p, prior, spin, speed, wrist):
    s, rel = m.formats('bowl', p, prior); core = stretch((s['T20'] + s['ODI'] + s['TEST']) / 3); core += BOWL_LIFT * max(0, min(1, (core - 48) / 14)); tilt = max(-10, min(10, s['T20'] - s['TEST']))
    e = n = 0.0
    for f in FMT:
        if p in m.econ[f]:
            k = m.n_bowl[f][p]; mid, sd = m.k['econ', f]; e += k * max(-3, min(3, (m.econ[f][p] - mid) / sd)); n += k
    tidy = max(-5, min(5, 2.5 * e / (n + 400)))
    if spin:
        b = {'accuracy': core + tidy, 'spin': core + (4 if wrist else 0) - tidy * 0.6, 'flight': core - tidy * 0.4 - tilt * 0.2, 'variation': core + (4 if wrist else -2) + tilt * 0.5}
    else:
        pace = 0.75 * PACE[speed] + 0.25 * core + (4 if core > 66 else 0); rest = (core - 0.18 * pace) / 0.82; rest = max(core - 6, min(core + 6, rest))
        b = {'pace': pace, 'accuracy': rest + tidy, 'swing': rest - tidy * 0.6 - tilt * 0.3, 'seam': rest - tidy * 0.6 - tilt * 0.4, 'variation': rest + tilt * 0.8}
    return {k: lim(v) for k, v in b.items()}, core, rel
