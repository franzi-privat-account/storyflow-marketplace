# Plan <KEY>

Kompakt halten: nur was für Freigabe, Build und Review nötig ist. Details nur bei Bedarf.

## Ansatz
<2–4 Sätze. Betroffene Komponenten, genutzte Patterns, was wiederverwendet wird.>

## Tasks
| # | Task (Tests zuerst) | AC-IDs | Dateien | Abhängig von | Aufwand |
|---|---|---|---|---|---|
| 1 | … | AC-…-01 | … | – | < 2 h |

## Testplan
| AC-ID | Testname | Art (unit / integration / feature / eval) | Task |
|---|---|---|---|
| AC-…-01 | test_ac_…_01_… | unit | 1 |

Immer: komplette Unit-Testsuite nach der letzten Änderung. Zusätzlich betroffene
Integrations-/Feature-Tests: <welche, oder "keine">. Unklare Auswirkungen → volle Regression.

## Refactoring
keins
<!-- Sonst je Punkt: was, warum es für die Story nötig ist, betroffene ältere AC-IDs/Tests.
     Braucht eine eigene, ausdrückliche Zustimmung (state.py approve <KEY> refactoring). -->

## Risiken und Annahmen
- …

## Plan-Review (nur Standard)
| Befund | Schwere | Umsetzung im Plan |
|---|---|---|

## Analyse
Befunde in `analysis.json` (`analysis.py show <KEY>`). Hohe Befunde: Umsetzung hier in einem Satz.
