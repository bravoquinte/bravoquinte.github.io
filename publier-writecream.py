# publier-writecream.py — publie un export Writecream (JSON title/content/format)
# en article completemnt habille du site : images telechargees en local (webp),
# backlinks conserves tels quels, balise SEO, entree BLOG_POSTS, regens, archive.
# Usage : py -3.13 publier-writecream.py export.json --slug mon-slug [--date 2026-12-03] [--no-regen]
import argparse, datetime, io, json, os, re, sys, html as ihtml, subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(BASE, 'images')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


LIENS = ('<div style="max-width:800px;margin:1.5rem auto;padding:0 1rem;box-sizing:border-box">'
         '<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:1.25rem">'
         '<h2 style="font-size:1.3rem;margin:.2rem 0 .8rem;border-bottom:2px solid #16a34a;padding-bottom:.4rem">Liens utiles</h2>'
         '<ul style="margin:0;padding-left:1.15rem;line-height:1.9">'
         '<li><a href="https://www.pmu.fr/turf/" target="_blank" rel="noopener">PMU — programme, partants et cotes officiels</a></li>'
         '<li><a href="https://www.equidia.fr/" target="_blank" rel="noopener">Équidia — courses en direct et analyses</a></li>'
         '<li><a href="https://www.letrot.com/" target="_blank" rel="noopener">Letrot — calendrier et réglementation du trot</a></li>'
         '<li><a href="https://www.geny.com/" target="_blank" rel="noopener">Geny — résultats et statistiques des courses</a></li>'
         '<li><a href="pronostic-quinte-du-jour-analyse-bases-outsiders.html">Analyser le Quinté du jour : bases et outsiders</a></li>'
         '<li><a href="guide-lire-pronostic-quinte.html">Comment lire un pronostic de quinté</a></li>'
         '<li><a href="jouer-quinte-regles-mises-tickets.html">Règles et types de mises du Quinté+</a></li>'
         '<li><a href="track-record.html">Notre track record public</a></li>'
         '</ul></div></div>')


def indexnow(urls):
    """Soumet les URL publiees a IndexNow (Bing et autres) - echec non bloquant."""
    try:
        key = io.open(os.path.join(BASE, 'key.txt'), encoding='utf-8').read().strip()
        payload = json.dumps({'host': 'bravoquinte.github.io', 'key': key,
                              'keyLocation': 'https://bravoquinte.github.io/key.txt',
                              'urlList': list(urls)}).encode('utf-8')
        from urllib.request import Request, urlopen
        r = urlopen(Request('https://api.indexnow.org/indexnow', data=payload,
                            headers={'Content-Type': 'application/json; charset=utf-8'}), timeout=25)
        return 'HTTP %d' % r.status
    except Exception as ex:
        return 'echec : ' + str(ex)[:70]


def strip_tags(s):
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', ihtml.unescape(s)).strip()


def download(url, destnoext):
    from urllib.request import Request, urlopen
    hdr = {'User-Agent': UA}
    if 'pixabay.com' in url:
        hdr['Referer'] = 'https://pixabay.com/'
    data = urlopen(Request(url, headers=hdr), timeout=45).read()
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        if max(im.size) > 1280:
            im.thumbnail((1280, 1280))
        out = destnoext + '.webp'
        im.save(out, 'WEBP', quality=82)
        return os.path.basename(out)
    except Exception:
        ext = '.png' if b'PNG' in data[:8] else '.jpg'
        out = destnoext + ext
        open(out, 'wb').write(data)
        return os.path.basename(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('fichier')
    ap.add_argument('--slug', required=True)
    ap.add_argument('--date', default=None, help='AAAA-MM-JJ (defaut : aujourd hui)')
    ap.add_argument('--no-regen', action='store_true')
    ap.add_argument('--faq', default=None, help='fichier JSON FAQPage : JSON-LD + section visible')
    a = ap.parse_args()

    raw = io.open(a.fichier, encoding='utf-8').read().strip()
    if raw[0] == '{':
        d = json.loads(raw)
        title, content = str(d.get('title', '')).strip(), str(d.get('content', ''))
    else:                                    # export texte brut (ancien format)
        ls = [l.strip() for l in raw.splitlines() if l.strip()]
        title = ls[0]
        content = ''.join('<p>' + l + '</p>' for l in ls[1:])
    if not title or not content:
        sys.exit('export invalide (title/content manquant)')

    date = a.date or datetime.date.today().isoformat()
    slug = a.slug
    # le template du site fournit deja le H1 du titre
    content = re.sub(r'<h1[^>]*>.*?</h1>', '', content, count=1, flags=re.S)

    # --- images : telechargees en local (SEO + pas de lien mort si le CDN change)
    os.makedirs(IMAGES, exist_ok=True)
    urls = re.findall(r'<img[^>]+src="([^"]+)"', content)
    n_ok = n_ko = 0
    for i, rawu in enumerate(urls, 1):
        u = ihtml.unescape(rawu)
        if u.startswith('http'):
            try:
                name = download(u, os.path.join(IMAGES, slug + '-' + str(i)))
                content = content.replace('src="' + rawu + '"', 'src="images/' + name + '"')
                n_ok += 1
            except Exception as ex:
                n_ko += 1
                print('image KO (lien conserve):', u[:60], '->', str(ex)[:80])
    first_img = slug + '-1.webp'
    og_img = 'images/' + first_img if os.path.exists(os.path.join(IMAGES, first_img)) else 'images/video-hero.webp'

    # --- habillage SEO standard
    # un bloc <style> eventuel dans l'export n'est pas du texte : on l'exclut du resume SEO
    bodytext = strip_tags(re.sub(r'<style.*?</style>', '', content, flags=re.S | re.I))
    desc = bodytext[:150] + '...'
    esc = lambda s: s.replace('"', '&quot;')
    ld_bc = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Accueil", "item": "https://bravoquinte.github.io/"},
        {"@type": "ListItem", "position": 2, "name": "Blog", "item": "https://bravoquinte.github.io/blog.html"},
        {"@type": "ListItem", "position": 3, "name": title, "item": "https://bravoquinte.github.io/" + slug + ".html"}]}, ensure_ascii=False)
    ld_post = json.dumps({"@context": "https://schema.org", "@type": "BlogPosting", "headline": title,
        "description": desc, "datePublished": date + "T09:00:00+00:00",
        "author": {"@type": "Person", "name": "Pierre Melin, analyste turfiste"},
        "publisher": {"@type": "Organization", "name": "Bravo Quinte", "logo": {"@type": "ImageObject", "url": "https://bravoquinte.github.io/images/logo.png"}},
        "image": "https://bravoquinte.github.io/" + og_img,
        "mainEntityOfPage": {"@type": "WebPage", "@id": "https://bravoquinte.github.io/" + slug + ".html"}}, ensure_ascii=False)

    # --- FAQ optionnelle : JSON-LD + section visible (Google refuse le balisage sans contenu)
    ld_faq, faq_html = '', ''
    if a.faq:
        fq = json.loads(io.open(a.faq, encoding='utf-8').read())
        if fq.get('@type') != 'FAQPage':
            sys.exit('--faq : @type doit etre FAQPage')
        ld_faq = '<script type="application/ld+json">' + json.dumps(fq, ensure_ascii=False) + '</script>'
        items = ['<h2>Questions fréquentes</h2>']
        for q in fq.get('mainEntity', []):
            items.append('<h3>' + ihtml.escape(q['name']) + '</h3><p>' +
                         ihtml.escape(q['acceptedAnswer']['text']) + '</p>')
        faq_html = ''.join(items)

    # --- liens externes : proteges (aucun PageRank sortant vers un site tiers inconnu)
    content = re.sub(r'<a\s+(?![^>]*rel=)([^>]*href="https?://(?!bravoquinte)[^"]+"[^>]*)>',
                     r'<a rel="sponsored nofollow" \1>', content)

    css = ('*{box-sizing:border-box}body{font-family:Inter,system-ui,sans-serif;margin:0;color:#0f172a;background:#fff;line-height:1.6}'
           '.c{max-width:800px;margin:0 auto;padding:1rem}h1{font-size:2rem;margin:1rem 0}'
           'h2{font-size:1.45rem;margin:2rem 0 1rem;border-bottom:2px solid #16a34a;padding-bottom:.5rem}'
           '.meta{color:#64748b;font-size:.9rem;margin-bottom:1.5rem}'
           '.badge{display:inline-block;background:#dcfce7;color:#15803d;font-size:.75rem;font-weight:700;padding:.25rem .5rem;border-radius:9999px;margin-right:.5rem}'
           '.card{background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:1.5rem;margin:1rem 0}'
           'a{color:#16a34a}.w{background:#fef3c7;border-left:4px solid #f59e0b;padding:1rem;margin:1.5rem 0;border-radius:8px}'
           '.btn{display:inline-block;background:#16a34a;color:#fff!important;padding:.75rem 1.5rem;border-radius:8px;text-decoration:none;font-weight:600}'
           'img.content-designer-image{display:block;margin:1.5rem auto;max-width:100%;height:auto;border-radius:12px;border:1px solid #e2e8f0}')

    page = ('<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1.0">'
            '<script async src="https://www.googletagmanager.com/gtag/js?id=G-XQPLYLFL4D"></script>'
            '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}'
            'gtag("js",new Date());gtag("config","G-XQPLYLFL4D");</script>'
            '<title>' + ihtml.escape(title) + '</title>'
            '<meta name="description" content="' + esc(desc) + '">'
            '<link rel="canonical" href="https://bravoquinte.github.io/' + slug + '.html">'
            '<meta property="og:type" content="article"/>'
            '<meta property="og:title" content="' + esc(ihtml.escape(title)) + '"/>'
            '<meta property="og:description" content="' + esc(desc) + '"/>'
            '<meta property="og:url" content="https://bravoquinte.github.io/' + slug + '.html"/>'
            '<meta property="og:image" content="https://bravoquinte.github.io/' + og_img + '"/>'
            '<meta property="og:locale" content="fr_FR"/>'
            '<meta name="twitter:card" content="summary_large_image"/>'
            '<script type="application/ld+json">' + ld_bc + '</script>'
            '<script type="application/ld+json">' + ld_post + '</script>' + ld_faq +
            '<style>' + css + '</style></head><body><div class="c">'
            '<a href="https://bravoquinte.github.io/" style="display:inline-block;margin-bottom:1rem;font-weight:600">&#8592; Retour &agrave; l’accueil</a>'
            '<h1>' + ihtml.escape(title) + '</h1>'
            '<p class="meta"><span class="badge">Analyse</span><span class="badge">Writecream</span>Publié le ' + date + '</p>'
            '<div class="warningslot">' + content + '</div>' +
            faq_html +
            '<div class="card"><h2>Pour aller plus loin</h2><p><a href="blog.html">Tous nos articles</a> · '
            '<a href="guide-lire-pronostic-quinte.html">Lire un pronostic de quinté</a> · '
            '<a href="track-record.html">Track record public</a></p></div>'
            '<div class="w"><p><strong>Jouez avec modération</strong></p><p>Ces analyses sont une aide à la décision, jamais une garantie de gain. '
            'En cas de difficulté : <a href="https://www.joueurs-info-service.fr">Joueurs Info Service</a> — 09 74 75 13 13.</p></div>'
            '<p style="text-align:center;margin-top:2rem;"><a class="btn" href="https://bravoquinte.github.io/">Retour à l’accueil</a></p>'
            '</div>' + LIENS + '</body></html>')

    fic = os.path.join(BASE, slug + '.html')
    io.open(fic, 'w', encoding='utf-8', newline='').write(page)

    # --- entree BLOG_POSTS idempotente dans index.html
    idxp = os.path.join(BASE, 'index.html')
    c = io.open(idxp, encoding='utf-8').read()
    entry = ('{title:"' + title.replace('"', "'") + '",date:"' + date + '",slug:"' + slug +
             '",excerpt:"' + desc.replace('"', "'")[:150] + '",img:"' + og_img + '"},')
    pat = re.compile(r'\{title:"[^"]*",date:"[^"]*",slug:"' + re.escape(slug) + r'"[^}]*\},?')
    if pat.search(c):
        c = pat.sub(entry, c, count=1)
        ent = 'remplacee'
    else:
        c = c.replace('var BLOG_POSTS=[', 'var BLOG_POSTS=[' + entry + chr(10), 1)
        ent = 'inseree'
    io.open(idxp, 'w', encoding='utf-8', newline='').write(c)

    print('article ecrit :', slug + '.html')
    print('images :', str(n_ok) + ' locale(s), ' + str(n_ko) + ' lien(s) externe(s) conserve(s)')
    print('liens externes conserves :', len(re.findall(r'href="https?://(?!bravoquinte)', content)))
    print('entree blog :', ent)

    if not a.no_regen:
        for s in ('regen-all.py', 'gen-sitemap.py'):
            r = subprocess.run([sys.executable, os.path.join(BASE, s)], capture_output=True, text=True)
            print(s + ' :', (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else 'ok')
        print('indexnow :', indexnow(['https://bravoquinte.github.io/' + slug + '.html']))


if __name__ == '__main__':
    main()
