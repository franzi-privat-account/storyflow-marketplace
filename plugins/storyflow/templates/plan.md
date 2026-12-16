# Plan <KEY>

## Ansatz
<2–4 Sätze, genutzte Patterns.>

## Tasks
| # | Task | AC-IDs | Dateien | Aufwand |
|---|---|---|---|---|
| 1 | … | AC-…-01 | … | < 2 h |

## Testplan
| AC-ID | Testname | Art (unit / integration / feature / eval) |
|---|---|---|
| AC-…-01 | test_ac_…_01_… | unit |

### Pflicht-Testarten dieser Story
- [x] Unit-Tests pro AC-ID
- [ ] Integrationstest (Pflicht, wenn mehrere Module oder externe Schnittstellen betroffen sind)
- [ ] Standard-Feature-Test des Projekts bleibt grün (`feature_test_command`; nur ankreuzen, wenn konfiguriert, sonst "nicht konfiguriert" vermerken)
- [ ] Feature-Test erweitert (Pflicht, wenn sich der Hauptablauf für Nutzer ändert)
- [ ] Eval gegen Golden Set (Pflicht bei Änderungen an Prompts, Modell oder Pipeline)

## Risiken und Annahmen
- …

## Plan-Review (nur Standard)
- …

## Analyse (nur Standard)
Befunde stehen in `analysis.json` (`analysis.py show <KEY>`).
