#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Complete et repare le schema markup (JSON-LD) du site.

Le site balise deja 162 pages sur 166, mais les blocs BlogPosting sont incomplets :
dateModified absent partout, image absente sur 6 pages, datePublished sur 1 page,
et 3 pages de listing (archives, blog, track-record) n'ont aucun JSON-LD.

Le script ne fait que COMPLETER ce qui manque : il n'ecrase jamais une valeur deja
presente, donc il est sur a relancer. Les dates viennent de git (reel historique du
fichier), pas de la date d'execution.

Usage :
  py -3.13 add-schema-fixes.py                 # complete toutes les pages
  py -3.13 add-schema-fixes.py --bump F1 F2    # force dateModified = aujourd'hui (article du jour)
  py -3.13 add-schema-fixes.py --check         # rapport sans ecrire
"""
import argparse, datetime, glob, io, json, os, re, subprocess, sys

sys.stdout.reconfigure(encoding='utf-8')

BASE = 'https://bravoquinte.github.io/'
LOGO = BASE + 'images/logo.png'
REPO = os.path.dirname(os.path.abspath(__file__))
LD = re.compile(r'(<script[^>]*application/ld\+json[^>]*>)(.*?)(</script>)', re.S | re.I)
SITE = BASE.rstrip('/')
AUTHOR_DEFAULT = {'@type': 'Person', 'name': 'Bravo Quinté'}

# pages sans og:image ni <img> : image choisie a la main, en fonction du sujet
FALLBACK_IMAGE = {
    'quinte-plus-ordre-desordre-bonus.html': BASE + 'images/guide-jouer-quinte.webp',
}


def git(*args):
    try:
        r = subprocess.run(['git', '-C', REPO] + list(args), capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or None
    except Exception:
        return None


def iso(date_str):
    """Date git (RFC3339) -> date-heure normalisee +00:00, format attendu par Google."""
    if not date_str:
        return None
    try:
        d = datetime.datetime.fromisoformat(date_str)
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone(datetime.timezone.utc).replace(microsecond=0).isoformat()
    except ValueError:
        return date_str[:10] + 'T08:00:00+00:00'


def first_date(path):
    """Date du premier commit du fichier (= date de publication reelle)."""
    out = git('log', '--format=%cI', '--reverse', '--', path)
    return iso(out.splitlines()[0]) if out else None


def last_date(path):
    return iso(git('log', '-1', '--format=%cI', '--', path))


def meta(c, prop):
    m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']+)' % re.escape(prop), c, re.I)
    return m.group(1) if m else None


def abs_url(u, rel=''):
    """URL locale -> URL absolue (le schema exige de l'absolu)."""
    if not u:
        return None
    u = u.strip()
    if u.startswith('http'):
        return u
    if u.startswith('//'):
        return 'https:' + u
    if u.startswith('/'):
        return SITE + u
    return BASE + rel + u.lstrip('./')


def find_image(c, name):
    og = meta(c, 'og:image')
    if og:
        return abs_url(og, '' if name == 'index.html' else ('../' if '/' in name else ''))
    for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', c, re.I):
        src = m.group(1)
        if src.startswith('data:'):
            continue
        local = src.replace('../', '').replace('./', '')
        if os.path.exists(os.path.join(REPO, local)):
            return abs_url(src, '../' if '/' in name else '')
    return FALLBACK_IMAGE.get(name)


def dumps(node):
    return json.dumps(node, ensure_ascii=True, separators=(',', ':'))


def patch_blogposting(node, c, name, bump):
    """Renvoie (node_modifie, liste_des_champs_ajoutes)."""
    added = []
    if not node.get('image'):
        img = find_image(c, name)
        if img:
            node['image'] = img
            added.append('image')
    if not node.get('datePublished'):
        dp = iso(meta(c, 'article:published_time')) or first_date(name) or iso(meta(c, 'article:modified_time'))
        if dp:
            node['datePublished'] = dp
            added.append('datePublished')
    if bump:
        node['dateModified'] = max(bump, node.get('datePublished', ''))
        added.append('dateModified(bump)')
    elif not node.get('dateModified'):
        dm = iso(meta(c, 'article:modified_time')) or last_date(name) or node.get('datePublished')
        if dm:
            node['dateModified'] = max(dm, node.get('datePublished', ''))
            added.append('dateModified')
    elif node.get('datePublished') and node['dateModified'] < node['datePublished']:
        # un article ne peut pas avoir ete modifie avant d'etre publie
        node['dateModified'] = node['datePublished']
        added.append('dateModified<datePublished corrige')
    if not node.get('author'):
        node['author'] = AUTHOR_DEFAULT
        added.append('author')
    pub = node.get('publisher')
    if not isinstance(pub, dict) or not pub:
        node['publisher'] = {'@type': 'Organization', 'name': 'Bravo Quinté', 'url': SITE + '/'}
        added.append('publisher')
    elif not pub.get('logo'):
        pub['logo'] = {'@type': 'ImageObject', 'url': LOGO}
        added.append('publisher.logo')
    if not node.get('mainEntityOfPage'):
        node['mainEntityOfPage'] = {'@type': 'WebPage', '@id': BASE + name}
        added.append('mainEntityOfPage')
    node.setdefault('@context', 'https://schema.org')
    return node, added


def listing_blocks(name, c, href_prefix=''):
    """BreadcrumbList + CollectionPage pour les pages de listing sans JSON-LD."""
    title = re.search(r'<title[^>]*>(.*?)</title>', c, re.S | re.I)
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', c, re.S | re.I)
    clean = lambda s: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s or '')).strip().replace(' | Bravo Quinté', '')
    url = BASE + href_prefix + name
    crumb = {'@context': 'https://schema.org', '@type': 'BreadcrumbList',
             'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': 'Accueil', 'item': SITE + '/'},
                                {'@type': 'ListItem', 'position': 2, 'name': clean(title.group(1) if title else name), 'item': url}]}
    # liens internes de la page -> ItemList (tous comptes, 12 declares)
    urls, items, vus = [], [], set()
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+\.html)["\'][^>]*>(.*?)</a>', c, re.S | re.I):
        href, label = m.group(1), clean(m.group(2))
        if href.startswith('#'):
            continue
        full = abs_url(href, href_prefix)
        if not full.startswith(BASE.rstrip('/') + '/') or full == url:
            continue                      # uniquement les pages du site, pas la sienne propre
        if full not in vus:
            vus.add(full)
            urls.append(full)
        if len(label) >= 12 and full not in [x['url'] for x in items]:
            items.append({'@type': 'ListItem', 'position': len(items) + 1, 'url': full, 'name': label[:120]})
    total = len(urls)
    cp = {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': clean(title.group(1) if title else name),
          'description': meta(c, 'description') or clean(h1.group(1) if h1 else '')[:200] or 'Index des pages Bravo Quinté',
          'url': url, 'inLanguage': 'fr-FR',
          'isPartOf': {'@type': 'WebSite', 'name': 'Bravo Quinté', 'url': SITE + '/'},
          'breadcrumb': {'@id': url + '#breadcrumb'}}
    if items:
        cp['mainEntity'] = {'@type': 'ItemList', 'name': 'Contenu de la page', 'numberOfItems': total,
                            'itemListElement': items[:12]}
    crumb['@id'] = url + '#breadcrumb'
    return [crumb, cp], total


def process(path, bump=None, check=False):
    name = os.path.relpath(path, REPO).replace('\\', '/')
    c = io.open(path, encoding='utf-8').read()
    orig = c
    report = []

    def repl(m):
        body = m.group(2)
        try:
            data = json.loads(body)
        except Exception:
            report.append('bloc invalide, laisse tel quel')
            return m.group(0)
        nodes = data if isinstance(data, list) else [data]
        changed = False
        for i, n in enumerate(nodes):
            if isinstance(n, dict) and n.get('@type') == 'BlogPosting':
                new, added = patch_blogposting(n, c, name, bump)
                if added:
                    nodes[i] = new
                    changed = True
                    report.append('BlogPosting: +' + ','.join(added))
        if not changed:
            return m.group(0)
        out = dumps(nodes[0]) if len(nodes) == 1 else '[' + ','.join(dumps(x) for x in nodes) + ']'
        return m.group(1) + '\n' + out + '\n' + m.group(3)

    c = LD.sub(repl, c)

    if not LD.search(c) and name not in ('404.html', 'index.html'):
        blocks, total = listing_blocks(name, c)
        inject = '\n'.join('<script type="application/ld+json">\n%s\n</script>' % dumps(b) for b in blocks)
        mh = re.search(r'</head>', c, re.I)
        if mh:
            c = c[:mh.start()] + inject + '\n' + c[mh.start():]
            report.append('CollectionPage+BreadcrumbList: %d liens' % total)

    if c != orig and not check:
        io.open(path, 'w', encoding='utf-8', newline='').write(c)
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo', default=REPO)
    p.add_argument('--check', action='store_true')
    p.add_argument('--bump', nargs='*', default=[], help='fichiers dont on force dateModified = jour courant')
    a = p.parse_args()
    today = datetime.date.today().isoformat() + 'T08:00:00+00:00'
    files = sorted(glob.glob(os.path.join(a.repo, '*.html'))) + sorted(glob.glob(os.path.join(a.repo, 'videos', '*.html')))
    touches = 0
    for f in files:
        rel = os.path.relpath(f, a.repo).replace('\\', '/')
        rep = process(f, today if rel in a.bump or os.path.basename(f) in a.bump else None, a.check)
        if rep:
            touches += 1
            print('  %-58s %s' % (rel, ' | '.join(rep)))
    print('add-schema-fixes: %d pages modifiees sur %d examinees%s'
          % (touches, len(files), ' (apercu, rien ecrit)' if a.check else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
