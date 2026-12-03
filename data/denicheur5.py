#!/usr/bin/env python3
"""DENICHEUR 5 — prédit le profil top-5 d'arrivée.
Combine 3 familles de signaux entre 0 et 1 :
  1. marche (poids principal) : P(top5) empirique par tranche de cote, apprise du DEPARTEMENT (site)
     fusionne avec le prior national Turfin
  2. tandem : driver et entraîneur — taux top-5 hist. dans la base locale (min 5 courses)
  3. musique : forme recente (points par course selon place, fenetre 5, mais courses
     en brackets tolerees), malus sur Disqualifications (D/Da/Dm)
Usage: py data/denicheur5.py chevaux-vincennes-04-decembre.json [--dist 2850]
"""
import io, json, re, os, sys, sqlite3, glob

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = sqlite3.connect(os.path.join(REPO, 'data', 'chevaux.db'))
DB.row_factory = sqlite3.Row

# ------------------------------------------------ prior marche (tranches de cote)
# local (site, quinte) : (min, max, n, vict, top5)
LOCAL_BANDS = {'<5': (0, 5), '5-10': (5, 10), '10-20': (10, 20), '20+': (20, 1e9)}
# prior national Trot attelé Turfin : taux victoire par tranche (pourri per top5 approx:
# P(top5) ~ P(win)*1.9 borne <= 0.95 — calibrage from turfin cotes_gagnantes
NATS = row2tbl = None
NAT = {}
for r in DB.execute('SELECT "Tranche de cote", "Taux de victoire (%)" FROM taux_victoire_par_cote WHERE Discipline="Trot attelé"'):
    NAT[r[0]] = float(r[1].replace(',', '.')) / 100

def local_top5_rate():
    out = {}
    for band, (lo, hi) in LOCAL_BANDS.items():
        n, t5 = DB.execute('''SELECT COUNT(*), SUM(place<=5) FROM partant WHERE place IS NOT NULL AND cote >= ? AND cote < ?''', (lo, hi)).fetchone()
        if n and t5:
            out[band] = (n, t5 / n)
    return out

LOCAL = local_top5_rate()

def p5_marche(cote):
    band = next(b for b, (lo, hi) in LOCAL_BANDS.items() if lo <= cote < hi)
    n_loc, p_loc = LOCAL.get(band, (0, 0.5))
    p_nat = min(0.95, NAT.get({'<5': 'Moins de 5/1', '5-10': 'De 5/1 à 10/1',
                               '10-20': 'De 10/1 à 20/1', '20+': '20/1 et plus'}[band], 0.05) * 1.9)
    w = min(1.0, n_loc / 60.0)  # la base locale pese de plus en plus
    return w * p_loc + (1 - w) * p_nat

# ------------------------------------------------ tandem (driver/entraineur)
def _rate(col, val):
    n, t5 = DB.execute(f'''SELECT COUNT(*), SUM(place<=5) FROM partant
                      WHERE place IS NOT NULL AND {col}=? AND cote < 200''', (val,)).fetchone()
    return (n, t5 / n) if n else None

def s_tandem(driver, entraineur):
    sc, wtot = 0.5, 0.0
    for col, val in (('driver', driver), ('entraineur', entraineur)):
        if not val:
            continue
        r = _rate(col, val)
        if r and r[0] >= 5:  # min 5 courses dans la base
            n, p = r
            w = min(1.0, n / 15.0)
            sc += w * (p - 0.5)   # ±0.5 autour de la base de marche
            wtot = True
    return max(0.02, min(0.98, sc if wtot or sc != 0.5 else sc))

# ------------------------------------------------ musique
def s_musique(mus):
    """Musique '2a2a1a0a4aDa' — premiere lettre = course la plus RECENTE.
    Score pondere (recence double), DQ place = 12, unsigned = 0."""
    if not mus:
        return 0.45
    toks = re.findall(r'([0-9]+|[Dd])[aAmMtThH]?', mus.strip())[:8]
    total, k = 0.0, 0
    for tok in toks:
        p = 12 if tok[0] in 'Dd' else min(int(int(tok) if tok.isdigit() else 12), 12)
        w = 2.0 / (k + 1)
        total += (1 - p / 12.0) * w
        k += 1
        if k >= 5:
            break
    denum = sum(2.0 / (i + 1) for i in range(k))
    return max(0.05, min(0.95, total / denum if denum else 0.45))

def parse_file(path):
    return [e for e in json.load(io.open(path, encoding='utf-8')) if isinstance(e, dict) and 'num' in e]

def run(path, topn=8):
    chevaux = parse_file(path)
    for c in chevaux:
        cote = c.get('cote')
        if cote is None:
            p1 = 0.25
        else:
            p1 = p5_marche(float(cote))
        p2 = s_tandem(c.get('driver'), c.get('entraineur'))
        p3 = s_musique(c.get('musique'))
        c['p_marche'], c['p_tandem'], c['p_mus'] = p1, p2, p3
        c['score'] = 0.55 * p1 + 0.25 * p2 + 0.20 * p3
    chevaux.sort(key=lambda c: -c['score'])
    print('=== DENICHEUR 5 —', os.path.basename(path), '===')
    print(f"{'N':>2} {'cheval':22} {'cote':>6} {'marché':>7} {'tandem':>7} {'musique':>7} {'score':>6}")
    for c in chevaux:
        f = lambda x: f'{x:.2f}'
        print(f"{c['num']:>2} {c['nom'][:22]:22} {str(c.get('cote')):>6} {f(c['p_marche']):>7} {f(c['p_tandem']):>7} {f(c['p_mus']):>7} {f(c['score']):>6}")
    top5 = [c['num'] for c in chevaux[:5]]
    top8 = [c['num'] for c in chevaux[:topn]]
    print()
    print('TOP 5 PRÉVU :', ' - '.join(map(str, top5)))
    print(f'CHAMP PRÉVU ({topn}) :', ' - '.join(map(str, top8)))
    return top5

if __name__ == '__main__':
    path = sys.argv[1]
    run(path)
