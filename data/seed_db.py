#!/usr/bin/env python3
"""Alimente data/chevaux.db :
- courses/partants depuis chevaux-<hippodrome>-<JJ>-<mois>.json (scrapes bravoquinte)
- rang d'arrivée depuis le bloc RESULTATS de index.html
Usage: py data/seed_db.py
"""
import io, re, json, glob, sqlite3, os, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(REPO, 'data', 'chevaux.db')

MOIS = {'janvier': '01', 'fevrier': '02', 'mars': '03', 'avril': '04', 'mai': '05', 'juin': '06',
        'juillet': '07', 'aout': '08', 'septembre': '09', 'octobre': '10', 'novembre': '11', 'decembre': '12',
        'février': '02', 'août': '08', 'décembre': '12'}

db = sqlite3.connect(DB)
db.execute('''CREATE TABLE IF NOT EXISTS course (
 date TEXT, hippodrome TEXT, course_nom TEXT, discipline TEXT, distance TEXT,
 UNIQUE(date, hippodrome, course_nom))''')
db.execute('''CREATE TABLE IF NOT EXISTS partant (
 date TEXT, hippodrome TEXT, course_nom TEXT, num INTEGER, nom TEXT,
 driver TEXT, entraineur TEXT, musique TEXT, cote REAL, place INTEGER,
 UNIQUE(date, hippodrome, course_nom, num))''')
db.execute('''CREATE TABLE IF NOT EXISTS arrivee_course (
 date TEXT, hippodrome TEXT, course_nom TEXT, n INTEGER, nom TEXT, place INTEGER,
 UNIQUE(date, hippodrome, course_nom, n, place))''')

ILLED = {'course_nom': None}

import unicodedata

def tune_key(h):
    h = re.sub(r"['\- ]+", '', h.lower())
    h = ''.join(c for c in unicodedata.normalize('NFD', h) if unicodedata.category(c) != 'Mn')
    # PMU utilise des noms composes/alties (PARISVINCENNES, ROUENMAUQUENCHY...)
    h = {'parisvincennes': 'VINCENNES', 'saintcloud': 'SAINT-CLOUD', 'saintcloudparis': 'SAINT-CLOUD',
         'toulouse': 'TOULOUSE', 'lavalbourglevieux': 'LAVAL', 'bellevuelaforetlaval': 'LAVAL',
         'bordeauxle bouscat': 'BORDEAUX', 'bordeauxlebouscat': 'BORDEAUX', 'rouenmauquenchy': 'MAUQUENCHY',
         'compiegne': 'COMPIEGNE', 'la cepiere': 'LA-CEPIERE', 'lainville': 'LA-CEPIERE'}.get(h, h)
    return h.upper()

def match_hippo(pa, pb):
    """jointure floue: l'un contient l'autre ou partage le suffixe long"""
    a, b = tune_key(pa), tune_key(pb)
    if a == b or a in b or b in a:
        return True
    return False

# 1) partants scrapees
n_files = 0
for f in glob.glob(os.path.join(REPO, 'chevaux-*.json')):
    m = re.match(r'chevaux-(.+?)-(\d{1,2})-([a-zéûû]+)\.json', os.path.basename(f))
    if not m:
        continue
    hippo, day, month = tune_key(m.group(1)), m.group(2).zfill(2), MOIS.get(m.group(3), m.group(3))
    date = f'2026-{month}-{day}' if month in MOIS.values() else m.group(3)
    chevaux = json.load(io.open(f, encoding='utf-8'))
    # course_nom: on stocke par hippodrome+date (course du jour unique sur le site)
    cn = 'course-du-jour'
    db.execute('''INSERT OR IGNORE INTO course VALUES (?,?,?,?,?)''',
               (date, hippo, cn, 'sect' if 'chasse' in f else None, None))
    if isinstance(chevaux, dict):  # forme {num: {nom, ...}}
        chevaux = [dict(v, num=int(k)) for k, v in chevaux.items()]
    chevaux = [c for c in chevaux if isinstance(c, dict) and 'num' in c]
    for c in chevaux:
        db.execute('''INSERT OR IGNORE INTO partant VALUES (?,?,?,?,?,?,?,?,?,NULL)''',
                   (date, hippo, cn, int(c['num']), str(c['nom']).upper(), c.get('driver'), c.get('entraineur'),
                    c.get('musique'), c.get('cote')))
    n_files += 1
print(f'partants: {n_files} fichiers')

# 0bis) nom exact de la course analysée (ledger) -> ne pas mélanger les courses d'une même journée
ANCHOR = {}
try:
    L = json.load(io.open(os.path.join(REPO, 'predictions-ledger.json'), encoding='utf-8'))
    for x in L.get('predictions', []):
        if x.get('date') and x.get('hippo') and x.get('course'):
            ANCHOR[(x['date'], tune_key(x['hippo']))] = x['course']
except Exception as e:
    print('ledger lecture KO ->', e)

# 2) arrivées depuis index.html (RESULTATS) -> table arrivee_course + place des partants
idx = io.open(os.path.join(REPO, 'index.html'), encoding='utf-8').read()
entries = re.findall(r'\{date:"([^"]+)",hippo:"([^"]+)",course:"([^"]+)",discipline:"([^"]+)",dist:"([^"]+)",arrivee:\[(.*?)\],rapports:', idx, re.S)
n_arr = 0
done = set()
for date, hippo, cname, disc, dist, arr in entries:
    hippo = tune_key(hippo)
    cheg = re.findall(r'\{n:(\d+),nom:"([^"]*)"\}', arr)
    db.execute('INSERT OR IGNORE INTO course VALUES (?,?,?,?,?)', (date, hippo, cname, disc, dist))
    for rank, (n, nom) in enumerate(cheg[:5], 1):
        db.execute('INSERT OR IGNORE INTO arrivee_course VALUES (?,?,?,?,?,?)',
                   (date, hippo, cname, int(n), nom, rank))
        # rattacher la place au partant SEULEMENT si c'est bien la course du ledger
        anchor = next((v for (d, h), v in ANCHOR.items() if d == date and (match_hippo(h, hippo) or match_hippo(hippo, h))), None)
        cmatch = anchor is None  # pas d'ancre -> on ne joint pas (protection anti-mélange)
        if anchor and (cname.upper() in anchor.upper() or anchor.upper() in cname.upper()):
            cmatch = True
        if cmatch:
            for (ph,) in db.execute("SELECT DISTINCT hippodrome FROM partant WHERE date=?", (date,)).fetchall():
                if match_hippo(ph, hippo) or match_hippo(hippo, ph):
                    db.execute('UPDATE partant SET place=? WHERE date=? AND hippodrome=? AND course_nom=? AND num=?',
                               (rank, date, ph, 'course-du-jour', int(n)))
                    done.add((date, ph))
                    break
        n_arr += 1
# hors top-5 de la course analysée -> place=99 (ranke mais pas dans l'arrivée)
for (date, ph) in done:
    db.execute("UPDATE partant SET place=99 WHERE date=? AND hippodrome=? AND course_nom=? AND place IS NULL",
               (date, ph, 'course-du-jour'))
print(f'arrivées: {n_arr} chevaux classés')

db.commit()
print('OK ->', DB)
