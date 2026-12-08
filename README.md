# Erika Fashion: hreflang a vlajky CZ, SK, PL

Spáruje stránky tří samostatných Shoptet instancí (erikafashion.cz, .sk, .pl) a každý den vygeneruje:

- `sitemaps/hreflang-cz.xml`, `hreflang-sk.xml`, `hreflang-pl.xml`: sitemapy s `xhtml:link` alternates. Každý web na svou sitemapu odkazuje v robots.txt (`Sitemap: https://patrikpilous-dev.github.io/erikafashion-hreflang/sitemaps/hreflang-cz.xml`), tím ji Google přijme i z jiné domény.
- `m/<web>/<shard>.json`: mapa pro `flags.js`. Vlajky v patičce vedou na stejnou stránku v jiné jazykové verzi, když není, na homepage.

## Párování (CZ je pivot)
| Typ | Jak |
|---|---|
| Homepage a přehled blogu /blog/ | napevno |
| Kategorie | `staticke/kategorie.json` (CZ a PL přes GUID z API, CZ a SK z párování Brani) a doplnění hlasováním produktů |
| Produkty | Heureka feedy, kód produktu |
| Parametrické CZ a PL | ID hodnot filtrů (PL je klon CZ), cache `data/param_cz_pl.json`, denně nové |
| Články CZ a PL | `staticke/clanky.json`, doplní se při každé dávce překladu |

Každá URL musí být v sitemapě svého webu. SK parametrické stránky a SK články zatím párované nejsou (SK má jiná ID filtrů a vlastní články).

## Běh
GitHub Actions denně 05:15 UTC (`.github/workflows/denne.yml`), plánovač GitHubu ale startuje až o hodiny později. Ručně Actions, Denni hreflang, Run workflow. Lokálně `python pipeline/build.py --limit 20000`.

## Vložení do Shoptetu (jednou, na každém webu)
Patička, HTML kód: `<script src="https://patrikpilous-dev.github.io/erikafashion-hreflang/flags.js" defer></script>`
