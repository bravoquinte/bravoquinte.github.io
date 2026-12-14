#!/usr/bin/env python3
"""Genere les « watch pages » du site : une page par video YouTube.

Google n'indexe une video en resultats video que si elle est embarquee sur une
page dont l'objet principal est cette video (watch page). Les articles de
pronostic ne le sont pas : le lecteur y est en bas de page, parmi ~2000 mots.
Ce script cree donc videos/<slug>.html pour chaque video qui passe le filtre
qualite, avec VideoObject + chapitres reels, puis videos.html (index) et
sitemap-video.xml (video:player_loc = lecteur YouTube, comme dans l'exemple
officiel Google).

Filtre qualite (une video = une page, et seulement si la page a du substance) :
  - un seul embed YouTube dans la page source ;
  - >= 900 mots dans la page source ;
  - un pronostic chiffre (8 chevaux) present dans la page source ;
  - au moins 8 lignes de partants OU 5 sections h2 (donees reelles a rependre) ;
  - metadonnees YouTube recuperables (duree + uploadDate) ;
  - vignette resoluble (webp local sinon maxresdefault de i.ytimg.com).

Usage : py gen-videos.py [--refresh] [--dry] [--force SLUG]
"""
import argparse
import glob
import html
import io
import json
import os
import subprocess
import sys
import re
import sys
from datetime import date, datetime

REPO = os.path.dirname(os.path.abspath(__file__))
BASE = 'https://bravoquinte.github.io/'
META_FILE = os.path.join(REPO, 'data', 'youtube-meta.json')
CANAL = 'https://www.youtube.com/@bravoturf'

# pages purement navigatoires : jamais sources d'une watch page
NON_ARTICLES = {'index.html', 'presse.html', 'resultats.html', 'track-record.html',
                'archives.html', 'blog.html', '404.html', 'a-propos.html', 'apropos.html',
                'contact.html', 'mentions-legales.html', 'methodologie.html'}

MOIS = {'janvier': 1, 'février': 2, 'fevrier': 2, 'mars': 3, 'avril': 4, 'mai': 5,
        'juin': 6, 'juillet': 7, 'août': 8, 'aout': 8, 'septembre': 9, 'octobre': 10,
        'novembre': 11, 'décembre': 12, 'decembre': 12}
JOUR_FR = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
MOIS_FR = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août',
           'septembre', 'octobre', 'novembre', 'décembre']

CSS = ('<style>:root{--primary:#16a34a;--primary-dark:#15803d;--dark:#0f172a;--gray:#64748b;'
       '--border:#e2e8f0}*{box-sizing:border-box}body{font-family:\'Inter\',system-ui,sans-serif;'
       'margin:0;padding:0;color:var(--dark);background:#fff;line-height:1.6}'
       '.container{max-width:800px;margin:0 auto;padding:1rem}h1{font-size:1.7rem;margin:1rem 0 0}'
       'h2{font-size:1.35rem;margin:2rem 0 1rem;border-bottom:2px solid var(--primary);padding-bottom:.5rem}'
       '.meta{color:var(--gray);font-size:.9rem;margin:.5rem 0 1.5rem}'
       '.badge{display:inline-block;background:#dcfce7;color:#15803d;font-size:.75rem;font-weight:700;'
       'padding:.25rem .5rem;border-radius:9999px;margin-right:.4rem}'
       '.card{background:#f8fafc;border:1px solid var(--border);border-radius:12px;padding:1.25rem;margin:1rem 0}'
       '.player{position:relative;padding-bottom:56.25%;height:0;margin:1.5rem 0;border-radius:12px;'
       'overflow:hidden;background:#0f172a}.player iframe{position:absolute;top:0;left:0;width:100%;'
       'height:100%;border:none}.num{display:inline-block;min-width:2.1rem;text-align:center;'
       'background:#dcfce7;color:#15803d;font-weight:700;border-radius:8px;padding:.3rem .4rem;margin:.2rem}'
       '.num.base{background:var(--primary);color:#fff}.chapitres{list-style:none;padding:0;margin:0}'
       '.chapitres li{border-bottom:1px solid var(--border);padding:.5rem 0;display:flex;gap:.75rem}'
       '.chapitres time{color:var(--primary-dark);font-weight:700;font-variant-numeric:tabular-nums;'
       'min-width:3.4rem}.arrivee{font-size:1.35rem;font-weight:700;color:var(--primary-dark);'
       'letter-spacing:2px}.warning{background:#fef3c7;border-left:4px solid #f59e0b;padding:1rem;'
       'margin:1.5rem 0;border-radius:8px}.btn{display:inline-block;background:var(--primary);color:#fff;'
       'padding:.7rem 1.3rem;border-radius:8px;text-decoration:none;font-weight:600;margin:.4rem .4rem 0 0}'
       '.thumb{display:flex;gap:1rem;align-items:center;border-bottom:1px solid var(--border);padding:.75rem 0}'
       '.thumb img{width:150px;height:84px;object-fit:cover;border-radius:8px;flex:none}'
       'a{color:var(--primary)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));'
       'gap:1rem}@media(max-width:560px){.thumb img{width:104px;height:59px}}</style>')


def txt(page):
    return io.open(os.path.join(REPO, page), encoding='utf-8').read()


def words(c):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', c, flags=re.S)
    return len(re.sub('<[^>]+>', ' ', t).split())


def parse_h1(c):
    """Course / hippodrome / date depuis le h1."""
    m = re.search(r'<h1[^>]*>(.*?)</h1>', c, re.S)
    h1 = re.sub('<[^>]+>', '', m.group(1)).strip() if m else ''
    course = re.sub(r'^Pronostic Quint[eé][^—–-]*[—–-]\s*', '', h1)
    mm = re.match(r'^(.*?)\s+[—–-]\s*([^,—–]+?)(?:\s*[(,].*)?,?\s+(?:' + '|'.join(JOUR_FR) +
                  r')\s+(\d{1,2})\s+([a-zéû]+)', course, re.I)
    if mm:
        return mm.group(1).strip(), mm.group(2).strip(), int(mm.group(3)), MOIS.get(mm.group(4).lower())
    return course, None, None, None


def fiche(c):
    """Distance / partants / allocation : bloc KPI, sinon meta description."""
    kpi = dict(re.findall(r'kpi-label">([^<]+)</p><p class="kpi-value">([^<]*)</p>', c))
    desc = (re.search(r'<meta name="description" content="([^"]+)"', c) or [None, ''])[1]
    def trouve(k):
        return html.unescape(kpi.get(k) or '').strip()
    def nombre(s):
        d = re.sub(r'[^\d]', '', s)
        return f"{int(d):,}".replace(',', ' ') if d else ''
    dist = nombre(trouve('Distance') or (re.search(r'([\d\s]{3,7})\s?m\b', desc) or [None, ''])[1])
    parts = trouve('Partants')
    if not parts:
        m = re.search(r'(\d{1,2})\s?partants', desc)
        parts = m.group(1) if m else ''
    allo = trouve('Allocation')
    if not allo:
        m = re.search(r'(\d{2,3}[\s]?\d{3})\s?(?:€|euros)', desc)
        allo = m.group(1) if m else ''
    allo = nombre(allo) + (' €' if nombre(allo) else '')
    hippo = trouve('Hippodrome')
    corde = 'gauche' if re.search(r'[Cc]orde à gauche', c) else ('droite' if re.search(r'[Cc]orde à droite', c) else None)
    return dict(dist=(dist + ' m' if dist and 'm' not in dist else dist), partants=parts, allo=allo,
                hippo=hippo, corde=corde)


def pronostic(c):
    """Selection + base annoncees dans l'article source."""
    m = re.search(r'class="selection">\s*((?:\d+\s*[—–\-,]\s*){3,7}\d+)', c) or \
        re.search(r'PRONOSTIC[^0-9<]{0,40}((?:\d+\s*[—–\-,]\s*){4,7}\d+)', c) or \
        re.search(r'((?:\d+\s*-\s*){7}\d+)', c)
    if not m:
        return None, None
    sel = [int(x) for x in re.findall(r'\d+', m.group(1))]
    b = re.search(r'(?:Base|Notre favori)[\s:]*[^0-9]{0,12}(\d{1,2})', c)
    return sel, (int(b.group(1)) if b else None)


def chapters(desc, duration):
    """Reprend les horodatages reellement presents dans la description YouTube."""
    out, seen = [], set()
    for mm in re.finditer(r'(?:^|\n)\s*((?:\d{1,2}:)?\d{1,2}:\d{2})\s*[–—:.-]?\s*([^\n]{4,80})', desc):
        parts = [int(x) for x in mm.group(1).split(':')]
        if len(parts) == 3:
            h, mn, s = parts
        else:
            h, (mn, s) = 0, parts
        off = h * 3600 + mn * 60 + s if h < 60 else 0
        label = re.sub(r'\s+', ' ', mm.group(2)).strip(' -–—:')
        if off and off < max(duration - 5, 1) and h < 3 and off not in seen and len(label) > 3:
            seen.add(off)
            out.append((off, label))
    return sorted(out)[:10]


def yt_meta(ids, refresh=False):
    """Metadonnees YouTube, avec cache data/youtube-meta.json."""
    cache = json.load(io.open(META_FILE, encoding='utf-8')) if os.path.exists(META_FILE) else {}
    manquants = [i for i in ids if refresh or not cache.get(i, {}).get('ok')]
    if manquants:
        import gzip
        import urllib.request
        ua = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                            'Chrome/126 Safari/537.36', 'Accept-Language': 'fr-FR,fr;q=0.9',
              'Accept-Encoding': 'gzip'}
        for v in manquants:
            cache[v] = fetch_one(v, ua, gzip, urllib.request)
            import time
            time.sleep(0.3)
        io.open(META_FILE, 'w', encoding='utf-8').write(json.dumps(cache, ensure_ascii=False, indent=1))
    return cache


def fetch_one(v, ua, gzip, urllib_request):
    err = '?'
    for _ in range(2):
        try:
            r = urllib_request.urlopen(urllib_request.Request('https://www.youtube.com/watch?v=' + v, headers=ua), timeout=25)
            raw = r.read()
            if r.headers.get('Content-Encoding') == 'gzip':
                raw = gzip.decompress(raw)
            h = raw.decode('utf-8', 'ignore')
            if 'ytInitialPlayerResponse' not in h:
                raise RuntimeError('pas de playerResponse')

            def unesc(s):
                try:
                    return json.loads('"' + s + '"')
                except Exception:
                    return s

            def g(pat, default=''):
                m = re.search(pat, h)
                return unesc(m.group(1)) if m else default

            return dict(ok=True, title=g(r'"title":"((?:[^"]|\\.")*?)"'),
                        duration=int(g(r'"lengthSeconds":"(\d+)"', '0') or 0),
                        upload=g(r'"uploadDate":"([^"]+)"'),
                        author=g(r'"author":"((?:[^"]|\\.")*?)"'),
                        channel=g(r'"channelId":"([^"]+)"'),
                        views=g(r'"viewCount":"(\d+)"'),
                        desc=unesc(g(r'"shortDescription":"((?:[^"]|\\.")*?)"'))[:1800])
        except Exception as ex:
            err = str(ex)[:70]
    return dict(ok=False, err=err)


def results_by_date():
    """Arrivees connues (journal BravoScout) : date_course -> donnees."""
    p = os.path.join(REPO, 'bravoscout-journal.json')
    out = {}
    if not os.path.exists(p):
        return out
    for e in json.load(io.open(p, encoding='utf-8')):
        d = e.get('date_course')
        if d and e.get('resultat_arrivee'):
            out[d] = e
    return out


def iso_of(slug, year_hint):
    """Date de course a partir du nom de fichier : ...-<hippo>-<jj>-<mois>.html."""
    m = re.search(r'-(\d{1,2})-([a-zéû]+)\.html$', slug)
    if not m or m.group(2).lower() not in MOIS:
        return None
    return f'{year_hint}-{MOIS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}'


def slug_of(page):
    return page[:-5]


def build(c, meta, voisins):
    """Construit une watch page. c = candidate, meta = donnees YouTube."""
    v = c['vid']
    m = meta[v]
    dur = m['duration']
    iso = c['date'] or ''
    disp = c['disp']
    embed = f'https://www.youtube.com/embed/{v}'
    watch = f'https://www.youtube.com/watch?v={v}'
    url = BASE + 'videos/' + c['slug'] + '.html'
    thumb = c['thumb_url']
    chapitres = chapters(m.get('desc', ''), dur)
    sel, base = c['sel'], c['base']

    # description affichee = description VideoObject = balise video du sitemap
    bits = []
    if c['course']:
        bits.append(f"{c['course']}" + (f", à {c['hippo']}" if c['hippo'] else ''))
    else:
        bits.append('Le Quinté du jour')
    if disp:
        bits.append(f'analyse vidéo du {disp}')
    if sel:
        bits.append("sélection retenue : " + ' - '.join(str(x) for x in sel))
    resume = ' ; '.join(bits) + '.'
    if c['intro']:
        resume += ' ' + c['intro']
    resume = re.sub(r'\s+', ' ', resume).strip()[:1500]

    ld = {
        '@context': 'https://schema.org', '@type': 'VideoObject', 'name': m['title'],
        'description': resume, 'thumbnailUrl': [thumb], 'uploadDate': m['upload'],
        'duration': f'PT{dur // 60}M{dur % 60}S', 'embedUrl': embed,
        'creator': {'@type': 'Organization', 'name': m.get('author') or 'Bravo Turf', 'sameAs': CANAL},
        'publisher': {'@type': 'Organization', 'name': 'Bravo Quinté',
                      'logo': {'@type': 'ImageObject', 'url': BASE + 'images/logo.png'}},
        'associatedArticle': {'@type': 'NewsArticle', 'headline': c['h1'], 'url': BASE + c['page']},
        'inLanguage': 'fr-FR',
    }
    if chapitres:
        ld['hasPart'] = [{'@type': 'Clip', 'name': lab, 'startOffset': off,
                          'endOffset': chapitres[i + 1][0] if i + 1 < len(chapitres) else dur,
                          'url': f'{url}?t={off}'} for i, (off, lab) in enumerate(chapitres)]

    fil = ('{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":['
           '{"@type":"ListItem","position":1,"name":"Accueil","item":"' + BASE + '"},'
           '{"@type":"ListItem","position":2,"name":"Vidéos","item":"' + BASE + 'videos.html"},'
           '{"@type":"ListItem","position":3,"name":"' + json.dumps(m['title'], ensure_ascii=False)[1:-1] +
           '","item":"' + url + '"}]}')

    f = c['fiche']
    fiche_html = ''
    if any([f['dist'], f['partants'], f['allo']]):
        items = [('Hippodrome', c['hippo'] or f['hippo']), ('Départ', c.get('heure')),
                 ('Distance', f['dist']), ('Partants', f['partants']),
                 ('Allocation', f['allo'])]
        cells = ''.join(f'<div class="kpi-item" style="text-align:center;padding:.75rem;border:1px solid var(--border);'
                        f'border-radius:12px"><p style="font-size:.72rem;text-transform:uppercase;color:var(--gray);margin:0">{k}</p>'
                        f'<p style="font-size:1.15rem;font-weight:700;color:var(--primary);margin:.2rem 0 0">{html.escape(str(val)) if val else "—"}</p></div>'
                        for k, val in items if val or k == 'Hippodrome')
        fiche_html = f'<div class="card"><h2 style="margin-top:0">La fiche de course</h2><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:.75rem">{cells}</div></div>'

    pronostic_html = ''
    if sel:
        num = ''.join(f'<span class="num{" base" if base == n else ""}">{n}</span>' for n in sel)
        lbl = ('<strong>Base :</strong> ' + str(base)) if base else '<strong>En tête de liste :</strong> le premier numéro'
        pronostic_html = (f'<h2>Le pronostic de la vidéo</h2><div class="card"><p>{num}</p>'
                          f'<p>{lbl} &middot; Top 5 : {" - ".join(str(n) for n in sel[:5])}</p>'
                          f'<p style="margin:0"><a href="../{c["page"]}">Retrouver l\'argumentaire complet cheval par cheval &rarr;</a></p></div>')

    chap_html = ''
    if chapitres:
        li = ''.join(f'<li><time>{off // 60}:{off % 60:02d}</time><a href="{watch}&t={off}s" '
                     f'rel="noopener" target="_blank">{html.escape(lab)}</a></li>' for off, lab in chapitres)
        chap_html = (f'<h2>Les chapitres</h2><p style="font-size:.9rem;color:var(--gray)">'
                     f'Horodatages de la vidéo : chaque lien ouvre la séquence correspondante.</p>'
                     f'<ul class="chapitres">{li}</ul>')

    resu_html = ''
    if c['resultat']:
        arrivee = c['resultat']['resultat_arrivee']
        arr = ' - '.join(str(x) for x in arrivee)
        nom = html.escape(c['resultat'].get('course') or c['course'] or 'La course')
        if base:
            jugement = ('notre base annonçait le %d : %s les cinq' %
                        (base, 'dans' if base in arrivee else 'hors de'))
        else:
            jugement = 'arrivée officielle validée'
        resu_html = ('<h2>L\'arrivée réelle</h2><div class="card">'
                     f'<p style="margin:0 0 .5rem"><strong>{nom}</strong>{" &middot; " + disp if disp else ""}</p>'
                     f'<p class="arrivee">{arr}</p>'
                     '<p style="margin:0;font-size:.9rem;color:var(--gray)">' + jugement.capitalize() + '. '
                     '<a href="../resultats.html">Toutes les arrivées</a> &middot; '
                     '<a href="../track-record.html">Notre track record</a></p></div>')

    section_list = c['sections']
    section_html = ''
    if section_list:
        section_html = ('<div class="card"><h2 style="margin-top:0;border:none;padding:0">Ce que détaille l\'analyse écrite</h2><ul>'
                        + ''.join(f'<li>{html.escape(s)}</li>' for s in section_list[:8]) + '</ul></div>')

    voisins_html = ''
    if voisins:
        cartes = ''.join(f'<div class="thumb"><img src="{z["thumb_url"]}" alt="Vignette : {html.escape(z["yt_title"])}" loading="lazy">'
                         f'<div><a href="{z["slug"]}.html"><strong>{html.escape(z["yt_title"])}</strong></a>'
                         f'<p style="margin:.2rem 0 0;font-size:.85rem;color:var(--gray)">{z["disp"]} &middot; {z["dur"] // 60} min</p></div></div>'
                         for z in voisins)
        voisins_html = f'<h2>Les autres analyses vidéo</h2>{cartes}'

    head = (f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="UTF-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1.0">\n'
            f'<script async src="https://www.googletagmanager.com/gtag/js?id=G-XQPLYLFL4D"></script>\n'
            f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}};'
            f'gtag("js",new Date());gtag("config","G-XQPLYLFL4D");</script>\n'
            f'<title>{html.escape(m["title"])} — vidéo Quinté | Bravo Quinté</title>\n'
            f'<meta name="description" content="{html.escape(resume[:300], quote=True)}">\n'
            f'<link rel="canonical" href="{url}">\n'
            f'<meta property="og:type" content="video.other"/>\n'
            f'<meta property="og:title" content="{html.escape(m["title"], quote=True)}"/>\n'
            f'<meta property="og:description" content="{html.escape(resume[:300], quote=True)}"/>\n'
            f'<meta property="og:url" content="{url}"/>\n'
            f'<meta property="og:image" content="{thumb}"/>\n'
            f'<meta property="og:locale" content="fr_FR"/>\n'
            f'<meta property="og:video" content="{embed}"/>\n'
            f'<meta property="og:video:secure_url" content="{embed}"/>\n'
            f'<meta property="og:video:type" content="text/html"/>\n'
            f'<meta property="og:video:width" content="1280"/><meta property="og:video:height" content="720"/>\n'
            f'<meta name="twitter:card" content="summary_large_image"/>\n'
            f'<meta name="twitter:title" content="{html.escape(m["title"], quote=True)}"/>\n'
            f'<meta name="twitter:image" content="{thumb}"/>\n'
            f'<script type="application/ld+json">\n{json.dumps(ld, ensure_ascii=False)}\n</script>\n'
            f'<script type="application/ld+json">\n{fil}\n</script>\n{CSS}</head>\n<body>\n<div class="container">\n')

    corps = (f'<p class="meta"><span class="badge">Vidéo Quinté</span><span class="badge">Gratuit</span>'
             f'{disp} &middot; {dur // 60} min{f" &middot; {int(m["views"]):,} vues".replace(",", " ") if m.get("views") else ""}</p>\n'
             f'<h1>{html.escape(m["title"])}</h1>\n'
             f'<div class="player"><iframe id="lecteur" src="{embed}" title="{html.escape(m["title"], quote=True)}" '
             f'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>\n'
             f'<p>{html.escape(resume)}</p>\n'
             + fiche_html + pronostic_html + chap_html + resu_html + section_html +
             f'<p><a class="btn" href="../{c["page"]}">Lire l\'analyse écrite complète</a>'
             f'<a class="btn" style="background:var(--dark)" href="{CANAL}" rel="noopener" target="_blank">La chaîne YouTube</a></p>\n'
             + voisins_html +
             '<div class="warning"><p style="margin:0"><strong>Jeu responsable</strong> — les courses hippiques et les '
             'paris doivent rester un loisir. Ne misez que ce que vous pouvez perdre et n\'augmentez jamais une mise '
             'pour récupérer une perte. <a href="https://www.joueurs-info-service.fr" target="_blank" rel="noopener">'
             'Joueurs Info Service</a> : 09 74 75 13 13.</p></div>\n'
             '<p style="text-align:center;margin:2rem 0"><a href="videos.html" class="btn">Toutes les vidéos</a> '
             '<a href="../index.html" class="btn">Retour à l\'accueil</a></p>\n'
             '<footer style="text-align:center;padding:2rem;color:var(--gray);font-size:.85rem;border-top:1px solid var(--border);'
             'margin-top:2rem"><p><strong>Bravo Quinté</strong> &#8212; Pronostics gratuits</p><p>'
             '<a href="../methodologie.html">Méthodologie</a> &#183; <a href="../mentions-legales.html">Mentions légales</a> '
             '&#183; <a href="../presse.html">Presse</a> &#183; <a href="../track-record.html">Track Record</a> '
             '&#183; <a href="../feed.xml">RSS</a></p><p>Jeu responsable : 09 74 75 13 13</p></footer>\n'
             '</div>\n<script>(function(){var t=(location.search.match(/[?&]t=(\\d+)/)||[])[1];'
             'if(t){document.getElementById("lecteur").src=' + json.dumps('https://www.youtube.com/embed/' + v) +
             '+\'?autoplay=1&start=\'+t;}})();</script>\n</body></html>\n')
    return head + corps, resume, chapitres


def index_html(pages):
    cartes = ''.join(f'<div class="thumb"><img src="{p["thumb_url"]}" alt="Vignette : {html.escape(p["yt_title"])}" loading="lazy">'
                     f'<div><a href="videos/{p["slug"]}.html"><strong>{html.escape(p["yt_title"])}</strong></a>'
                     f'<p style="margin:.2rem 0 0;font-size:.85rem;color:var(--gray)">{p["disp"]} &middot; {p["dur"] // 60} min '
                     f'&middot; <a href="../{p["page"]}">analyse écrite</a></p></div></div>' for p in pages)
    return (f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="UTF-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1.0">\n'
            f'<script async src="https://www.googletagmanager.com/gtag/js?id=G-XQPLYLFL4D"></script>\n'
            f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}};'
            f'gtag("js",new Date());gtag("config","G-XQPLYLFL4D");</script>\n'
            f'<title>Vidéos Bravoturf — analyses vidéo du Quinté+ | Bravo Quinté</title>\n'
            f'<meta name="description" content="Toutes les vidéos Bravoturf d\'analyse du Quinté : pronostic, partants, ferrure et '
            f'déroulé de course, jour après jour. Chaque vidéo a sa page de lecture et son lien vers l\'analyse écrite de Bravo Quinté.">\n'
            f'<link rel="canonical" href="{BASE}videos.html">\n'
            f'<meta property="og:type" content="website"/><meta property="og:title" content="Vidéos Bravoturf — Bravo Quinté"/>\n'
            f'<meta property="og:description" content="Les analyses vidéo du Quinté, jour après jour."/>\n'
            f'<meta property="og:url" content="{BASE}videos.html"/>\n'
            f'<meta property="og:image" content="{pages[0]["thumb_url"] if pages else BASE + "images/logo.png"}"/>\n'
            f'<meta property="og:locale" content="fr_FR"/>\n'
            f'<script type="application/ld+json">\n{{"@context":"https://schema.org","@type":"CollectionPage",'
            f'"name":"Vidéos Bravoturf","alternateName":["Vidéos Quinté"],"description":"Analyses vidéo du Quinté du jour par la chaîne Bravoturf, avec pronostic et chapitres ; Bravo Quinté en est la version écrite.",'
            f'"url":"{BASE}videos.html","inLanguage":"fr-FR"}}\n</script>\n{CSS}</head>\n<body>\n<div class="container">\n'
            f'<h1>Les vidéos Bravoturf d\'analyse du Quinté</h1>\n'
            f'<p class="meta">{len(pages)} analyses vidéo &middot; la chaîne YouTube Bravoturf, dont Bravo Quinté est la version écrite. '
            f'Chaque page est consacrée à une seule vidéo, avec le pronostic annoncé avant le départ, les chapitres et l\'arrivée réelle quand elle est connue.</p>\n'
            f'{cartes}\n'
            f'<p style="margin-top:2rem"><a class="btn" href="index.html">Retour à l\'accueil</a></p>\n'
            f'<footer style="text-align:center;padding:2rem;color:var(--gray);font-size:.85rem;border-top:1px solid var(--border);'
            f'margin-top:2rem"><p><strong>Bravo Quinté</strong> &#8212; Pronostics gratuits</p><p>'
            f'<a href="methodologie.html">Méthodologie</a> &#183; <a href="presse.html">Presse</a> &#183; '
            f'<a href="track-record.html">Track Record</a> &#183; <a href="feed.xml">RSS</a></p>'
            f'<p>Jeu responsable : 09 74 75 13 13</p></footer>\n</div>\n</body></html>\n')


def video_sitemap(pages):
    L = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
         '        xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">']
    for p in pages:
        esc = lambda s: html.escape(str(s), quote=False)
        L.append('  <url>')
        L.append(f'    <loc>{BASE}videos/{p["slug"]}.html</loc>')
        L.append(f'    <lastmod>{p["upload"][:10]}</lastmod>')
        L.append('    <video:video>')
        L.append(f'      <video:thumbnail_loc>{p["thumb_url"]}</video:thumbnail_loc>')
        L.append(f'      <video:title>{esc(p["yt_title"])}</video:title>')
        L.append(f'      <video:description>{esc(p["resume"])}</video:description>')
        L.append(f'      <video:player_loc>https://www.youtube.com/embed/{p["vid"]}</video:player_loc>')
        L.append(f'      <video:duration>{p["dur"]}</video:duration>')
        L.append(f'      <video:publication_date>{p["upload"]}</video:publication_date>')
        L.append(f'      <video:uploader info="{CANAL}">{esc(p["author"])}</video:uploader>')
        L.append('      <video:live>no</video:live>')
        for tag in p['tags']:
            L.append(f'      <video:tag>{esc(tag)}</video:tag>')
        L.append('    </video:video>')
        L.append('  </url>')
    L.append('</urlset>')
    L.append('')
    return '\n'.join(L)


def backlink(page, slug, titre):
    """Insere (ou remplace) le lien vers la watch page dans l'article source."""
    path = os.path.join(REPO, page)
    c = io.open(path, encoding='utf-8').read()
    bloc = (f'<!-- BEGIN:watch-page -->\n<div class="card" style="background:#f0fdf4;border-color:#86efac;">'
            f'<p style="margin:0"><strong>Regarder en pleine page :</strong> '
            f'<a href="videos/{slug}.html">{html.escape(titre)}</a> '
            f'(vidéo + chapitres + arrivée réelle)</p></div>\n<!-- END:watch-page -->')
    if '<!-- BEGIN:watch-page -->' in c:
        c = re.sub(r'<!-- BEGIN:watch-page -->.*?<!-- END:watch-page -->', bloc, c, flags=re.S)
    else:
        m = (re.search(r'(<h2[^>]*>.*?Vid[ée]o.*?</h2>)(\s*<(?:div|p)[^>]*class="(?:video-container|card)")', c, re.S)
             or re.search(r'(<h2[^>]*>[^<]*Vid[ée]o[^<]*</h2>)(\s*<p)', c))
        if m:
            c = c[:m.end(1)] + '\n' + bloc + c[m.end(1):]
        else:
            i = c.rfind('</div>\n</body>')
            if i < 0:
                i = c.rfind('<footer')
            if i < 0:
                return c, 'ancre introuvable'
            c = c[:i] + bloc + '\n' + c[i:]
    io.open(path, 'w', encoding='utf-8', newline='').write(c)
    return c, 'ok'


def collect(refresh=False):
    ids_all, cand = [], []
    for page in sorted(glob.glob(os.path.join(REPO, '*.html'))):
        name = os.path.basename(page)
        if name in NON_ARTICLES:
            continue
        c = io.open(page, encoding='utf-8').read()
        ids = sorted(set(re.findall(r'youtube\.com/(?:embed/|watch\?v=)([A-Za-z0-9_-]{11})', c)))
        if len(ids) != 1:
            continue
        v = ids[0]
        sel, base = pronostic(c)
        course, hippo, j, mo = parse_h1(c)
        f = fiche(c)
        y = (re.search(r'"datePublished":"(\d{4})', c) or [None, str(date.today().year)])[1]
        iso = iso_of(name, y) if mo is None else f'{y}-{mo:02d}-{j:02d}'
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', iso or ''):
            iso = y + '-01-01'
        h1 = re.sub('<[^>]+>', '', (re.search(r'<h1[^>]*>(.*?)</h1>', c, re.S) or [None, ''])[1]).strip()
        intro = ''
        for par in re.findall(r'<p[^>]*>(.*?)</p>', c, re.S):
            t = html.unescape(re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', par)))
            t = re.sub(r'\s+([.,])', r'\1', t)   # pas d'espace avant . et ,
            t = re.sub(r'\s*([:;!?])', r' \1', t).strip()   # espace fine avant : ; ! ?
            if len(t) >= 120 and 'Publié le' not in t and 'Ce Quinté+ réunit' not in t:
                # coupe sur une fin de phrase, jamais en plein milieu
                intro = t[:320]
                if len(t) > 320:
                    cut = intro.rfind('. ')
                    intro = intro[:cut + 1] if cut > 120 else re.sub(r'\s+\S*$', '', intro)
                break
        sections = [re.sub('<[^>]+>', '', x).strip() for x in re.findall(r'<h2[^>]*>(.*?)</h2>', c, re.S)]
        sections = [s for s in sections if s and not s.lower().startswith(('vidéo', 'gestion', 'formules', 'la fiche'))]
        cand.append(dict(page=name, slug=slug_of(name), vid=v, words=words(c), sel=sel, base=base,
                         h1=h1, course=course, hippo=hippo or f['hippo'], date=iso,
                         fiche=f, rows=len(re.findall(r'<td>\d+</td>', c)),
                         intro=intro[:260], sections=sections, size=len(c)))
        ids_all.append(v)
    meta = yt_meta(ids_all, refresh)
    res = results_by_date()
    retenues, refusees = [], []
    for x in cand:
        m = meta.get(x['vid'], {})
        motifs = []
        if x['words'] < 900:
            motifs.append(f"{x['words']} mots")
        if not x['sel']:
            motifs.append('pas de pronostic chiffré')
        if x['rows'] < 8 and len(x['sections']) < 5:
            motifs.append(f"peu de données ({x['rows']} lignes de partants, {len(x['sections'])} sections)")
        if not m.get('ok') or not m.get('duration') or not m.get('upload'):
            motifs.append('métadonnées YouTube indisponibles')
        if motifs:
            refusees.append((x['page'], motifs))
            continue
        x['meta'] = m
        retenues.append(x)
    # une video = une page : on garde l'article le plus fourni
    meilleur = {}
    for x in retenues:
        if x['vid'] not in meilleur or x['words'] > meilleur[x['vid']]['words']:
            meilleur[x['vid']] = x
    pages = sorted(meilleur.values(), key=lambda x: x['date'], reverse=True)
    for p in pages:
        p['yt_title'] = p['meta']['title']
        p['dur'] = p['meta']['duration']
        p['upload'] = p['meta']['upload']
        p['author'] = p['meta'].get('author') or 'Bravo Turf'
        src = txt(p['page'])
        tm = re.search(r'src="(images/quinte-[^"]+\.webp)"', src)
        if tm and os.path.exists(os.path.join(REPO, tm.group(1))):
            p['thumb_url'] = BASE + tm.group(1)
        else:
            p['thumb_url'] = f'https://i.ytimg.com/vi/{p["vid"]}/maxresdefault.jpg'
        iso = p['date']
        p['disp'] = (f"{int(iso[8:])} {MOIS_FR[int(iso[5:7]) - 1]} {iso[:4]}" if re.match(r'^\d{4}-\d{2}-(0[1-9]|[12]\d|3[01])$', iso) else '')
        p['resultat'] = res.get(iso)
        p['tags'] = [t for t in [('Quinté'), (p['hippo'] or ''), (p['course'] or ''), iso[5:7] and MOIS_FR[int(iso[5:7]) - 1]] if t][:4]
    return pages, refusees


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--refresh', action='store_true', help='re-interroger YouTube')
    ap.add_argument('--dry', action='store_true', help='rapport sans ecrire de fichier')
    args = ap.parse_args()

    pages, refusees = collect(args.refresh)
    print(f'videos eligibles : {len(pages)} | refusees : {len(refusees)}')
    for p_, m in refusees:
        print('  refus', p_, '->', ', '.join(m))
    if args.dry:
        return 0

    os.makedirs(os.path.join(REPO, 'videos'), exist_ok=True)
    ecrits, alt = [], 0
    for i, p in enumerate(pages):
        voisins = [dict(slug=q['slug'], yt_title=q['yt_title'], disp=q['disp'], dur=q['dur'],
                        thumb_url=q['thumb_url'], page=q['page'])
                   for q in pages[i + 1:i + 4]]
        h, resume, chap = build(p, {p['vid']: p['meta']}, voisins)
        p['resume'] = resume
        p['nb_chapitres'] = len(chap)
        nom = os.path.join(REPO, 'videos', p['slug'] + '.html')
        io.open(nom, 'w', encoding='utf-8', newline='').write(h)
        _, etat = backlink(p['page'], p['slug'], p['yt_title'])
        ecrits.append(p)
        alt += 0 if etat == 'ok' else 1
    io.open(os.path.join(REPO, 'videos.html'), 'w', encoding='utf-8', newline='').write(index_html(pages))
    io.open(os.path.join(REPO, 'sitemap-video.xml'), 'w', encoding='utf-8', newline='\n').write(video_sitemap(pages))
    print(f'watch pages ecrites : {len(ecrits)} | videos.html + sitemap-video.xml OK | '
          f'back-links en anomalie : {alt}')
    print('avec chapitres :', sum(1 for p in pages if p['nb_chapitres']),
          '| avec arrivee connue :', sum(1 for p in pages if p['resultat']))
    # les watch pages sont reecrites en entier : on remet le bouton « retour a l'accueil »
    subprocess.run([sys.executable, os.path.join(REPO, 'add-home-buttons.py')], check=False)
    # complete aussi le JSON-LD des pages touchees
    subprocess.run([sys.executable, os.path.join(REPO, 'add-schema-fixes.py')], check=False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
