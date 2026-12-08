# -*- coding: utf-8 -*-
"""Erika Fashion hreflang CZ, SK, PL. Jen verejna data, bez tokenu.

Paruje stranky tri samostatnych Shoptet instanci a vyrobi:
  sitemaps/hreflang-{cz,sk,pl}.xml   sitemapy s xhtml:link alternates (odkazuje na ne robots.txt webu)
  m/{cz,sk,pl}/<shard>.json            mapa cesta -> protejsky pro skript vlajek v paticce
  index.json                           statistika behu

Parovani (CZ je pivot):
  homepage        napevno, stejne i prehled blogu /blog/
  kategorie       staticke/kategorie.json (CZ a PL pres GUID z API, CZ a SK z parovani Brani)
                  + doplneni hlasovanim produktu (vychozi kategorie produktu je 1. segment URL)
  produkty        Heureka feedy, kod varianty (ITEM_ID), ITEMGROUP_ID je na kazdem webu jine
  parametricke    CZ a PL pres ID hodnot filtru: CZ stranka nese zaskrtnute filtry, na PL se
                  sestavi filtrova URL rodicovske kategorie a Shoptet presmeruje na PL stranku.
                  Cache data/param_cz_pl.json, kazdy beh doplni nejvys LIMIT novych.
  clanky          staticke/clanky.json (doplnuje se pri kazde davce prekladu)
Kazda URL musi byt v sitemape sveho webu (indexovatelna), jinak se z paru vyradi.

  python pipeline/build.py [--limit 3000]
"""
import json, os, re, sys, time, http.client, urllib.request, concurrent.futures as cf
from collections import Counter, defaultdict
from urllib.parse import urlparse, unquote
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = {"cz": "www.erikafashion.cz", "sk": "www.erikafashion.sk", "pl": "www.erikafashion.pl"}
LANG = {"cz": "cs", "sk": "sk", "pl": "pl"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; erikafashion-hreflang/1.0)"}
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 3000
NSHARD = 64
RETRY = "--retry" in sys.argv


def fetch(url, tries=4):
    for t in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                return r.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code < 500 or t == tries - 1:
                raise
        except Exception:
            if t == tries - 1:
                raise
        time.sleep(3 * (t + 1))


def noredir(host, path):
    for t in range(3):
        try:
            c = http.client.HTTPSConnection(host, timeout=40)
            c.request("GET", path, headers=UA)
            r = c.getresponse()
            return r.status, r.getheader("Location")
        except Exception:
            time.sleep(2)
    return 0, None


def path_of(u):
    p = unquote(urlparse(u).path)
    return p if p.endswith("/") else p + "/"


def shard(path):
    h = 5381
    for ch in path.encode("utf-8"):
        h = ((h * 33) ^ ch) & 0xFFFFFFFF
    return "%02x" % (h % NSHARD)


def load(name, default):
    f = os.path.join(ROOT, name)
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else default


def main():
    t0 = time.time()
    sm = {}
    for k, h in HOST.items():
        x = fetch(f"https://{h}/sitemap.xml")
        sm[k] = {path_of(u) for u in re.findall(r"<loc>([^<]*)</loc>", x)}
    print("sitemapy", {k: len(v) for k, v in sm.items()})

    # produkty z feedu
    prod = {}
    for k, h in HOST.items():
        x = fetch(f"https://{h}/heureka/export/products.xml")
        d = {}
        for it in re.findall(r"<SHOPITEM>(.*?)</SHOPITEM>", x, re.S):
            u = re.search(r"<URL>([^<]*)</URL>", it)
            g = re.search(r"<ITEM_ID>([^<]*)</ITEM_ID>", it)  # kod varianty, shodny na CZ, SK i PL
            if u and g:
                d.setdefault(g.group(1).strip(), path_of(u.group(1)))
        prod[k] = d
    print("kody variant ve feedu", {k: len(v) for k, v in prod.items()})

    groups = [{"cz": "/", "sk": "/", "pl": "/"}, {"cz": "/blog/", "sk": "/blog/", "pl": "/blog/"}]
    pg = {}
    for code, czp in prod["cz"].items():
        g = pg.setdefault(czp, {"cz": czp})
        for k in ("sk", "pl"):
            if code in prod[k] and k not in g:
                g[k] = prod[k][code]
    groups += list(pg.values())

    # kategorie: staticke + hlasovani produktu
    cats = load("staticke/kategorie.json", [])
    vote = {k: defaultdict(Counter) for k in ("sk", "pl")}
    for g in groups[2:]:
        c1 = "/" + g["cz"].strip("/").split("/")[0] + "/"
        for k in ("sk", "pl"):
            if k in g and g[k].count("/") == 3:
                vote[k][c1]["/" + g[k].strip("/").split("/")[0] + "/"] += 1
    known = {c["cz"] for c in cats}
    doplneno = Counter()
    for c in cats:
        for k in ("sk", "pl"):
            if k not in c and c["cz"] in vote[k]:
                best, n = vote[k][c["cz"]].most_common(1)[0]
                if n >= 3 and n / sum(vote[k][c["cz"]].values()) >= 0.6:
                    c[k] = best
                    doplneno[k] += 1
    for czp in set(vote["pl"]) | set(vote["sk"]):
        if czp not in known and czp in sm["cz"]:
            c = {"cz": czp}
            for k in ("sk", "pl"):
                if czp in vote[k]:
                    best, n = vote[k][czp].most_common(1)[0]
                    if n >= 3 and n / sum(vote[k][czp].values()) >= 0.6:
                        c[k] = best
            if len(c) > 1:
                cats.append(c)
                doplneno["nove"] += 1
    groups += cats
    print("kategorie", len(cats), "doplneno hlasovanim", dict(doplneno))

    # parametricke stranky CZ -> PL
    cache = load("data/param_cz_pl.json", {})
    catpl = {c["cz"]: c.get("pl") for c in cats}
    catpaths = set(catpl)
    kandidati = sorted(p for p in sm["cz"] if p.count("/") == 2 and p != "/" and p not in catpaths
                       and not p.startswith("/blog/") and (p not in cache or (RETRY and not cache[p])))
    zpracovat = kandidati[:LIMIT]

    def resolve(p):
        try:
            h = fetch(f"https://{HOST['cz']}{p}")
        except Exception:
            return p, None
        if "parametricCategory" not in h:
            return p, ""
        # rodic = posledni polozka drobeckove navigace
        bc = re.findall(r'href="([^"]*)" itemprop="item"', h)
        parent = path_of(bc[-1]) if bc else None
        # aktivni filtry: data-url filtru "stock" nese vsechny aktivni filtry v query
        m = re.search(r'data-url="[^"?]*\?([^"]*)" data-filter-id="\d+" data-filter-code="stock"', h)
        q = ""
        if m:
            q = "&".join(x for x in m.group(1).replace("&amp;", "&").split("&") if x and not x.startswith("stock="))
        if not q:
            ch = re.findall(r'<input data-url="[^"]*" data-filter-id="(\d+)" data-filter-code="(\w+)"[^>]*id="\w+\[\](\d+)"[^>]*checked', h)
            q = "&".join(f"{code}{fid}={vid}" for fid, code, vid in ch)
        plp = catpl.get(parent) if parent else None
        if not plp or not q:
            return p, ""
        st, loc = noredir(HOST["pl"], f"{plp}?{q}")
        if st in (301, 302) and loc:
            return p, path_of(loc)
        return p, ""

    with cf.ThreadPoolExecutor(8) as ex:
        for p, r in ex.map(resolve, zpracovat):
            if r is not None:
                cache[p] = r
    json.dump(dict(sorted(cache.items())), open(os.path.join(ROOT, "data/param_cz_pl.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    for czp, plp in cache.items():
        if plp:
            groups.append({"cz": czp, "pl": plp})
    print("parametricke: cache", len(cache), "nove zpracovano", len(zpracovat), "zbyva", len(kandidati) - len(zpracovat))

    groups += load("staticke/clanky.json", [])

    # validace proti sitemapam, deduplikace (jedna URL jen v jedne skupine)
    used = {k: set() for k in HOST}
    final = []
    for g in groups:
        g2 = {k: v for k, v in g.items() if v in sm[k] and v not in used[k]}
        if len(g2) >= 2:
            for k, v in g2.items():
                used[k].add(v)
            final.append(g2)
    print("skupiny", len(final), Counter(tuple(sorted(g)) for g in final))

    # vystupy
    for k in HOST:
        sh = defaultdict(dict)
        rows = []
        for g in final:
            if k not in g:
                continue
            sh[shard(g[k])][g[k]] = {o: v for o, v in g.items() if o != k}
            alt = "".join(f'<xhtml:link rel="alternate" hreflang="{LANG[o]}" href="{escape("https://" + HOST[o] + v)}"/>'
                          for o, v in sorted(g.items()))
            rows.append(f"<url><loc>{escape('https://' + HOST[k] + g[k])}</loc>{alt}</url>")
        d = os.path.join(ROOT, "m", k)
        os.makedirs(d, exist_ok=True)
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        for s, m in sh.items():
            json.dump(m, open(os.path.join(d, s + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        open(os.path.join(ROOT, "sitemaps", f"hreflang-{k}.xml"), "w", encoding="utf-8").write(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(rows) + "\n</urlset>\n")
    stat = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "groups": len(final),
            "by_domain": {k: sum(1 for g in final if k in g) for k in HOST},
            "param_cache": len(cache), "param_pending": len(kandidati) - len(zpracovat),
            "seconds": int(time.time() - t0)}
    json.dump(stat, open(os.path.join(ROOT, "index.json"), "w"), indent=1)
    print(stat)


if __name__ == "__main__":
    main()
