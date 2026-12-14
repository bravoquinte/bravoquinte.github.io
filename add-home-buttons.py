#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Normalise le bouton « Retour à l'accueil » en HAUT et en BAS de toutes les pages.

Le site avait trois traitements différents selon les générateurs : lien texte simple
en haut (regen-all.py), bouton centré en bas (daily-pipeline.py), rien du tout sur
les articles les plus anciens et les watch pages. Ce script rend tout homogène et
s'exécute à la fin de chaque génération (idempotent : on peut le relancer).

Usage : py -3.13 add-home-buttons.py [--repo DIR] [--check]
"""
import argparse, glob, io, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')

# entites HTML : rend correctement quel que soit l'encodage du fichier source
LABEL = 'Retour &agrave; l&rsquo;accueil'
STYLE = ('display:inline-block;padding:.65rem 1.35rem;background:#16a34a;color:#fff;'
         'border-radius:9999px;text-decoration:none;font-weight:600;font-size:.95rem;'
         'box-shadow:0 1px 2px rgba(0,0,0,.12)')


def bloc(href, sens):
    arrow = '&#8592;' if sens == 'top' else '&#8593;'
    marg = '0 0 1.6rem' if sens == 'top' else '2.2rem 0 1.2rem'
    return (f'<p class="home-btn home-btn-{sens}" style="text-align:center;margin:{marg};">'
            f'<a href="{href}" style="{STYLE}">{arrow}&nbsp; {LABEL}</a></p>')


# ancre « retour accueil » existante (lien texte ou bouton), seule dans son <p> ou isolée
OLD_P = re.compile(r'<p[^>]*>\s*<a[^>]*href="[^"]*?"[^>]*>\s*(?:&#8592;|&larr;|←)?\s*Retour[^<]*accueil\s*</a>\s*</p>\s*', re.I | re.S)
OLD_A = re.compile(r'\s*<a[^>]*href="[^"]*?"[^>]*>\s*(?:&#8592;|&larr;|&#8593;|←)?\s*Retour[^<]*accueil\s*</a>\s*', re.I | re.S)
# nos propres blocs (pour la re-naissance)
MINE = re.compile(r'<p class="home-btn home-btn-(?:top|bottom)".*?</p>\s*', re.S)
OPEN = re.compile(r"(<div class=[\"'](?:container|c|wrap|box)[\"'][^>]*>)", re.I)
FOOT = re.compile(r'<footer\b', re.I)
CLOSE = re.compile(r'</div>\s*</body>|</body>', re.I)


def process(path, root_dir, check=False):
    rel = os.path.relpath(path, root_dir).replace('\\', '/')
    name = os.path.basename(path)
    if name in ('index.html',):          # la page d'accueil n'a pas besoin du bouton
        return 'ignore'
    # sous-repertoire (videos/) -> href relatif
    href = '../index.html' if '/' in rel else 'https://bravoquinte.github.io/'
    c = io.open(path, encoding='utf-8').read()
    orig = c

    # 1. retire deja nos blocs et les anciens liens/boutons « retour accueil »
    c = MINE.sub('', c)
    n_old = len(OLD_P.findall(c))
    c = OLD_P.sub('', c)
    c = OLD_A.sub(' ', c)          # ancre isolee dans un <p> partage (watch pages)

    # 2. bouton du haut : apres le conteneur ouvrant, sinon apres <body>
    top = bloc(href, 'top')
    m = OPEN.search(c)
    if m:
        c = c[:m.end()] + '\n' + top + c[m.end():]
    else:
        mb = re.search(r'<body[^>]*>', c, re.I)
        if not mb:
            return 'sans body'
        c = c[:mb.end()] + '\n' + top + c[mb.end():]

    # 3. bouton du bas : avant le pied de page, sinon avant la fermeture du conteneur
    bot = bloc(href, 'bottom')
    mf = list(FOOT.finditer(c))
    if mf:
        i = mf[-1].start()
    else:
        mc = list(CLOSE.finditer(c))
        i = mc[-1].start() if mc else len(c)
    c = c[:i] + bot + '\n' + c[i:]

    if c != orig and not check:
        io.open(path, 'w', encoding='utf-8', newline='').write(c)
    return 'maj' if c != orig else 'deja ok'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo', default=os.path.dirname(os.path.abspath(__file__)))
    p.add_argument('--check', action='store_true', help='ne rien ecrire, juste compter')
    a = p.parse_args()
    files = sorted(glob.glob(os.path.join(a.repo, '*.html'))) + sorted(glob.glob(os.path.join(a.repo, 'videos', '*.html')))
    etats = {}
    for f in files:
        try:
            r = process(f, a.repo, a.check)
        except Exception as e:                      # une page abimee ne doit pas bloquer la serie
            r = f'erreur {type(e).__name__}: {e}'
        etats[r] = etats.get(r, 0) + 1
    for k, v in sorted(etats.items(), key=lambda x: -x[1]):
        print(f'  {v:4d}  {k}')
    print(f'add-home-buttons: {len(files)} pages examinees{" (apercu, rien ecrit)" if a.check else ""}')
    return etats


if __name__ == '__main__':
    main()
