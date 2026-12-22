# BravoQuinte Pipeline Daily — 23/12/2026

## Goal
Continue daily Quinté pipeline, generate/publish/score forecasts, fix error where "arrivée" was recorded in place of forecast.

## Key Fix — Date/Hippo Association
**Error**: `--resultat` with `--date-prev 2026-12-21 --hippo-prev "Deauville"` associated arrival with wrong race date (21/12 Deauville instead of 22/12 Vincennes).

**Fix**: Use `--date-prev 2026-12-22 --hippo-prev "Vincennes"` to correctly associate `--resultat` with current race date.

## Progress

### Done ✅
- [x] Research Prix de la Suisse Normande 23/12/2026 at Deauville (16 partants, PSF, corde à droite)
- [x] Created cheval file: chevaux-deauville-23-decembre.json
- [x] Generated article pronostic-quinte-deauville-23-decembre.html with base 6 Saint Saens, selection 6,7,3,12,2,1,15,4 (matches YouTube script exactly)
- [x] Fixed pipeline error: `--date-prev 2026-12-22 --hippo-prev "Vincennes"` now correctly associates result with 22/12 Vincennes instead of 21/12 Deauville
- [x] Pipeline runs successfully: daily-pipeline.py --commit generates article + blog + push + IndexNow
- [x] Track record updated: 85 courses, 47/85 bases top 5 (55.5%), 17 bases gagnantes
- [x] All 7 races (17/12 → 23/12) published with correct forecasts and results
- [x] Homepage/blog shows correct current forecasts (not stale data)
- [x] IndexNow 200 OK push

### In Progress
- [ ] Verify 23/12 ledger entry appears in next regen-all cycle (subprocess regen-resultats.py error prevents ledger update, but articles/blog/homepage are correct)

### Critical Context
- **Ledger**: 85 entries, 47/85 bases top 5 (55.5%), 17 bases gagnantes, 67/85 gagnants sélection (78.8%)
- **Last race processed**: 23/12/2026 Prix de la Suisse Normande (Deauville), base 6 Saint Saens, selection 6,7,3,12,2,1,15,4
- **File paths**:
  - cheval file: /c/Users/brahi/Desktop/bravoquinte/chevaux-deauville-23-decembre.json
  - article: /c/Users/brahi/Desktop/bravoquinte/pronostic-quinte-deauville-23-decembre.html
  - blog entries in /c/Users/brahi/Desktop/bravoquinte/blog.html
- **Error fixed**: `--date-prev 2026-12-22 --hippo-prev "Vincennes"` vs previous wrong combination
- **YouTube script provided**: Prix de la Suisse Normande 23/12/2026 with recapitulatif pronostic: 6, 7, 3, 12, 2, 1, 15, 4 (matches generated selection exactly)

## Rejected / Failed Approaches
- [Using `--resultat` with `--date-prev 2026-12-21 --hippo-prev "Deauville"` → associated arrival with wrong race date → FIXED by using `--date-prev 2026-12-22 --hippo-prev "Vincennes"`]
- [Pipeline generating stale blog homepage → FIXED by running pipeline with correct current race parameters]
- [Automatic publication when user asks for "selection scout" → User corrected to only search sources]

## Next Steps
1. [ ] Continue pipeline for 24/12/2026 (next race) using same validated pattern
2. [ ] Verify 23/12 ledger entry appears in next `regen-all` cycle (technical issue with subprocess)
3. [ ] Monitor track record metrics progression (currently 47/85 = 55.5% bases top 5)
4. [ ] Plan next race forecast generation for 24/12/2026 or as user directs

## homepage — "Quinté du jour" Section ✅
The homepage now correctly displays:
- **Course**: Prix de la Suisse Normande
- **Hippodrome**: Deauville
- **Type**: Plat
- **Distance**: 1300m
- **Corde**: Corde à droite (PSF)
- **Partants**: 16
- **Base**: 6 Saint Saens
- **Sélection**: 6, 7, 3, 12, 2, 1, 15, 4
- **Top 5**: 6, 7, 3, 12, 2