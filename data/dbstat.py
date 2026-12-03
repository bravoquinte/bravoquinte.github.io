# -*- coding: utf-8 -*-
"""dbstat — statistiques tandem (driver / entraîneur) apprises de data/chevaux.db.
Usage :
  import dbstat
  st = dbstat.charger('data/chevaux.db')
  st['driver'][core]  -> (n, p_top5)
  st['entraineur'][core] -> (n, p_top5)
  st['bandes'] -> [(lo, hi, n, p_top5)] tranches de cote
  st['base'] -> P(top5) global
"""
import os
import re
import sqlite3

def _core(nom):
    """Normalise un nom de tandem : 'EY. RAFFIN' -> RAFFIN ; 'Mlle C. CORTY' -> CORTY."""
    if not nom:
        return None
    n = re.sub(r"[.,'\-]", ' ', str(nom).upper())
    toks = [t for t in n.split() if len(t) >= 3 and not t.isdigit()]
    return ' '.join(toks) or None

def charger(db_path):
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    base = db.execute('SELECT AVG(place <= 5) FROM partant WHERE place IN (1,2,3,4,5,99)').fetchone()[0]

    out = {'base': base or 31.2 / 100, 'driver': {}, 'entraineur': {}, 'bandes': []}
    for col, cle in (('driver', 'driver'), ('entraineur', 'entraineur')):
        steam = {}
        for r in db.execute(f'SELECT {col} nom, COUNT(*) n, AVG(place<=5) p5 '
                            'FROM partant WHERE place IN (1,2,3,4,5,99) AND {col} IS NOT NULL GROUP BY 1'.format(col=col)):
            k = _core(r['nom'])
            if k and r['n']:
                steam[k] = (r['n'], r['p5'])
        out[cle] = steam

    for r in db.execute('''SELECT CASE WHEN cote < 5 THEN 0 WHEN cote < 10 THEN 5
                          WHEN cote < 20 THEN 10 ELSE 20 END lo, COUNT(*) n, AVG(place<=5) p5
                          FROM partant WHERE place IN (1,2,3,4,5,99) AND cote IS NOT NULL GROUP BY 1 ORDER BY 1'''):
        lo, hi = r['lo'], {0: 5, 5: 10, 10: 20, 20: 1e9}[r['lo']]
        if r['n']:
            out['bandes'].append((lo, hi, r['n'], r['p5']))
    db.close()
    return out

def p_top5(st, driver=None, entraineur=None, min_n=5):
    """Taux top-5 combiné tandem (moyenne pondérée par n), None si < min_n courses."""
    total_n, total_q = 0, 0.0
    for d, val in ((_core(driver), st['driver'].get(_core(driver))),
                   (_core(entraineur), st['entraineur'].get(_core(entraineur)))):
        if d and val and val[0] >= min_n:
            total_n += val[0]
            total_q += val[0] * val[1]
    return (total_q / total_n) if total_n >= min_n else None

def p_top5_cote(st, cote):
    for lo, hi, n, p5 in st['bandes']:
        if lo <= (cote or 0) < hi:
            return n, p5, None
    return None, None, None
