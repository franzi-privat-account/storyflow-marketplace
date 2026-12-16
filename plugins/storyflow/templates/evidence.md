# Nachweis <KEY>

## Gate (evidence.json, Commit <sha>)
| Prüfung | Pflicht/optional | Status (PASS / FAIL / NOT_CONFIGURED) | Zusammenfassung |
|---|---|---|---|
| tests (komplette Unit-Suite) | Pflicht | | z. B. 354 passed, 1 xfailed |
| lint | | | |
| feature-test | | | |
| integration | | | |
| spec-format | Pflicht | | |
| freigaben-analyse | Pflicht | | |
| ac-id-traceability | Pflicht | | |
| secret-scan | Pflicht | | |
| reviews (Test- und Code-Review) | Pflicht | | |

## AC-Abdeckung
| AC-ID | Test | Rot gesehen | Grün |
|---|---|---|---|

## Freigaben
- Gemeinsame Freigabe (Spec, Analyse, Plan): <Name, Datum>
- Refactoring: <Name, Datum> oder "kein Refactoring"
- Unlocks und erneute Freigaben: <falls vorgekommen>

## Review-Befunde (`reviews.json`)
| ID | Review | Schwere | Kategorie | Befund | Status (behoben / akzeptiert / offen) |
|---|---|---|---|---|---|

### Akzeptierte hohe Befunde
| ID | Akzeptiert von | Begründung |
|---|---|---|

## Fix-Versuche
| Ursache | Versuche | Ergebnis |
|---|---|---|

## Restrisiken
- …

## Abnahme durch Intent Owner
<Name, Datum oder "offen">

## Offene Punkte für den PR-Review
- …
